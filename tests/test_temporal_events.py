from dataclasses import dataclass

import pytest

from cctv_search.temporal.events import RegionEvent, detect_region_events
from cctv_search.temporal.regions import Camera, Region
from cctv_search.temporal.trajectory import Trajectory


@dataclass(frozen=True)
class Observation:
    timestamp_seconds: float
    bbox: tuple[float, float, float, float]
    track_id: int = 7
    class_name: str = "person"


def make_camera(**overrides):
    values = dict(camera_id="cam-1", name="Front entrance",
                  frame_width=100, frame_height=100)
    values.update(overrides)
    return Camera(**values)


def make_region(**overrides):
    values = dict(
        region_id="door-1", camera_id="cam-1", name="Main door",
        region_type="door",
        polygon=((0.4, 0.2), (0.6, 0.2), (0.6, 0.8), (0.4, 0.8)),
    )
    values.update(overrides)
    return Region(**values)


def make_trajectory(centres, timestamps=None, camera_id="cam-1"):
    if timestamps is None:
        timestamps = list(range(len(centres)))
    observations = tuple(
        Observation(t, (x - 2, y - 2, x + 2, y + 2))
        for (x, y), t in zip(centres, timestamps)
    )
    return Trajectory(camera_id, 7, "person", observations)


def test_detects_entry_at_first_inside_observation():
    track = make_trajectory([(20, 50), (35, 50), (45, 50)], [0.0, 1.0, 2.0])
    events = detect_region_events(track, make_camera(), [make_region()])
    assert len(events) == 1
    event = events[0]
    assert isinstance(event, RegionEvent)
    assert event.event_type == "entered"
    assert event.timestamp_seconds == 2.0
    assert event.track_id == 7
    assert event.class_name == "person"
    assert event.region_name == "Main door"


def test_detects_exit_at_first_outside_observation():
    track = make_trajectory([(50, 50), (65, 50)], [4.0, 5.0])
    events = detect_region_events(track, make_camera(), [make_region()])
    assert [(event.event_type, event.timestamp_seconds) for event in events] == [
        ("exited", 5.0)
    ]


def test_detects_approach_without_entering_region():
    track = make_trajectory([(10, 50), (20, 50), (30, 50)], [0.0, 1.0, 2.0])
    events = detect_region_events(
        track, make_camera(), [make_region()],
        min_approach_distance_pixels=15.0,
    )
    assert len(events) == 1
    event = events[0]
    assert event.event_type == "approaching"
    assert event.timestamp_seconds == 2.0
    assert event.distance_before_pixels == pytest.approx(30.0)
    assert event.distance_after_pixels == pytest.approx(10.0)


def test_does_not_call_moving_away_an_approach():
    track = make_trajectory([(30, 50), (20, 50), (10, 50)], [0.0, 1.0, 2.0])
    assert detect_region_events(track, make_camera(), [make_region()]) == ()


def test_entry_does_not_also_emit_approaching():
    track = make_trajectory([(10, 50), (30, 50), (45, 50)], [0.0, 1.0, 2.0])
    events = detect_region_events(
        track, make_camera(), [make_region()],
        min_approach_distance_pixels=10.0,
    )
    assert [event.event_type for event in events] == ["entered"]


def test_polygon_boundary_is_inside():
    track = make_trajectory([(30, 50), (40, 50)], [0.0, 1.0])
    events = detect_region_events(track, make_camera(), [make_region()])
    assert [event.event_type for event in events] == ["entered"]


def test_multiple_regions_are_evaluated_and_events_sorted():
    door = make_region(region_id="door-a", name="Door A")
    restricted = make_region(
        region_id="restricted-a", name="Restricted area",
        region_type="restricted",
        polygon=((0.7, 0.2), (0.9, 0.2), (0.9, 0.8), (0.7, 0.8)),
    )
    track = make_trajectory([(20, 50), (45, 50), (75, 50)], [0.0, 1.0, 2.0])
    events = detect_region_events(track, make_camera(), [restricted, door])
    assert [
        (event.region_id, event.event_type, event.timestamp_seconds)
        for event in events
    ] == [
        ("door-a", "entered", 1.0),
        ("door-a", "exited", 2.0),
        ("restricted-a", "entered", 2.0),
    ]


def test_starting_inside_does_not_create_false_entry():
    track = make_trajectory([(50, 50), (55, 50)], [0.0, 1.0])
    assert detect_region_events(track, make_camera(), [make_region()]) == ()


def test_rejects_camera_mismatch():
    with pytest.raises(ValueError, match="camera_id"):
        detect_region_events(
            make_trajectory([(20, 50)], camera_id="other"),
            make_camera(), [make_region()],
        )


def test_rejects_region_from_another_camera():
    with pytest.raises(ValueError, match="belongs to camera"):
        detect_region_events(
            make_trajectory([(20, 50)]), make_camera(),
            [make_region(camera_id="other")],
        )


@pytest.mark.parametrize("threshold", [-1, float("nan"), float("inf"), True, "2"])
def test_rejects_invalid_approach_threshold(threshold):
    with pytest.raises(ValueError, match="min_approach_distance_pixels"):
        detect_region_events(
            make_trajectory([(10, 50), (20, 50)]),
            make_camera(), [make_region()],
            min_approach_distance_pixels=threshold,
        )


def test_rejects_non_region_items():
    with pytest.raises(ValueError, match="Region instance"):
        detect_region_events(make_trajectory([(10, 50)]), make_camera(), [object()])


def test_single_observation_has_no_transition_or_approach():
    assert detect_region_events(
        make_trajectory([(10, 50)]), make_camera(), [make_region()]
    ) == ()



def test_detects_complete_crossing_between_two_outside_samples():
    # A fast-moving object can cross a narrow region entirely between samples.
    track = make_trajectory([(20, 50), (80, 50)], [0.0, 2.0])
    events = detect_region_events(track, make_camera(), [make_region()])
    assert [event.event_type for event in events] == ["entered", "exited"]
    assert events[0].timestamp_seconds == pytest.approx(2.0 / 3.0)
    assert events[1].timestamp_seconds == pytest.approx(4.0 / 3.0)


def test_does_not_report_crossing_when_path_only_touches_polygon_corner():
    track = make_trajectory([(20, 40), (60, 0)], [0.0, 1.0])
    assert detect_region_events(track, make_camera(), [make_region()]) == ()


@pytest.mark.parametrize("end", [(80, 50), (50, 50), (35, 50)])
def test_no_inferred_region_events_across_long_tracking_gaps(end):
    track = make_trajectory([(5, 50), end], [0, 60])
    assert detect_region_events(track, make_camera(), [make_region()]) == ()


def test_crossings_between_samples_are_marked_as_estimates():
    events = detect_region_events(make_trajectory([(20, 50), (80, 50)]),
                                  make_camera(), [make_region()])
    assert [event.estimated for event in events] == [True, True]
