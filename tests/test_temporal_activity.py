from dataclasses import dataclass

from cctv_search.temporal.activity import build_activity_intervals, observation_id
from cctv_search.temporal.trajectory import Trajectory


@dataclass(frozen=True)
class Observation:
    frame_index: int
    timestamp_seconds: float
    track_id: int = 4
    class_name: str = "person"
    confidence: float = 0.9
    bbox: tuple[float, float, float, float] = (0, 0, 10, 10)


def make_track(items):
    return Trajectory("cam-1", 4, "person", tuple(items))


def test_builds_appearance_movement_and_last_observed_evidence():
    track = make_track([
        Observation(0, 0.0, bbox=(0, 0, 10, 10)),
        Observation(1, 1.0, bbox=(10, 0, 20, 10)),
        Observation(2, 2.0, bbox=(20, 0, 30, 10)),
    ])
    activities = build_activity_intervals([track])
    assert [item.activity_type for item in activities] == [
        "appeared", "moving", "last_observed"
    ]
    movement = next(item for item in activities if item.activity_type == "moving")
    assert movement.start_seconds == 0.0
    assert movement.end_seconds == 2.0
    assert movement.direction == "right"
    assert movement.evidence_level == "derived"
    assert len(movement.evidence_refs) == 3


def test_small_position_changes_are_stationary_not_moving():
    track = make_track([
        Observation(0, 0.0),
        Observation(1, 1.0, bbox=(1, 0, 11, 10)),
        Observation(2, 2.0, bbox=(2, 0, 12, 10)),
    ])
    activities = build_activity_intervals([track])
    stationary = [item for item in activities if item.activity_type == "stationary"]
    assert len(stationary) == 1
    assert stationary[0].start_seconds == 0.0
    assert stationary[0].end_seconds == 2.0


def test_large_gaps_are_not_bridged():
    track = make_track([
        Observation(0, 0.0),
        Observation(1, 1.0, bbox=(20, 0, 30, 10)),
        Observation(10, 10.0, bbox=(40, 0, 50, 10)),
    ])
    activities = build_activity_intervals([track], max_gap_seconds=2.0)
    assert [item.activity_type for item in activities].count("moving") == 1
    assert not any(item.start_seconds == 1.0 and item.end_seconds == 10.0
                   for item in activities)


def test_single_observation_is_only_appearance_marker():
    activities = build_activity_intervals([make_track([Observation(0, 0.0)])])
    assert len(activities) == 1
    assert activities[0].activity_type == "appeared"
    assert activities[0].evidence_level == "observed"


def test_observation_ids_are_deterministic_and_include_source_identity():
    observation = Observation(12, 3.0)
    assert observation_id(observation) == "frame-12-track-4-person"
