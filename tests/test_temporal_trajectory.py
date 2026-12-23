from dataclasses import dataclass

import pytest

from cctv_search.temporal.trajectory import (
    Trajectory,
    bbox_center,
    build_trajectories,
)


@dataclass(frozen=True)
class Observation:
    frame_index: int
    timestamp_seconds: float
    track_id: int
    class_name: str
    confidence: float = 0.9
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 10.0, 10.0)


def test_bbox_center_returns_midpoint():
    assert bbox_center((10, 20, 30, 60)) == (20.0, 40.0)


@pytest.mark.parametrize(
    "bbox",
    [
        (1, 2, 3),
        (1, 2, 3, 4, 5),
        (0, 0, float("nan"), 4),
        (0, 0, 3, float("inf")),
        (5, 0, 3, 4),
        (0, 5, 3, 4),
        ("bad", 0, 3, 4),
    ],
)
def test_bbox_center_rejects_invalid_boxes(bbox):
    with pytest.raises(ValueError):
        bbox_center(bbox)


def test_build_trajectories_groups_interleaved_observations_and_sorts_them():
    observations = [
        Observation(2, 2.0, 7, "person"),
        Observation(1, 1.0, 3, "car"),
        Observation(1, 1.0, 7, "person"),
        Observation(2, 2.0, 3, "car"),
    ]

    trajectories = build_trajectories(observations, camera_id="front-door")

    assert [trajectory.track_id for trajectory in trajectories] == [3, 7]
    assert [item.timestamp_seconds for item in trajectories[0].observations] == [1.0, 2.0]
    assert [item.timestamp_seconds for item in trajectories[1].observations] == [1.0, 2.0]
    assert trajectories[0].camera_id == "front-door"
    assert trajectories[0].class_name == "car"


def test_trajectory_exposes_time_bounds_and_duration():
    trajectory = Trajectory(
        camera_id="cam-1",
        track_id=4,
        class_name="person",
        observations=(
            Observation(10, 1.5, 4, "person"),
            Observation(20, 3.0, 4, "person"),
        ),
    )

    assert trajectory.start_seconds == 1.5
    assert trajectory.end_seconds == 3.0
    assert trajectory.duration_seconds == 1.5


def test_empty_input_returns_no_trajectories():
    assert build_trajectories([], camera_id="cam-1") == ()


@pytest.mark.parametrize("camera_id", ["", "   ", None])
def test_build_trajectories_rejects_invalid_camera_id(camera_id):
    with pytest.raises(ValueError):
        build_trajectories([], camera_id=camera_id)


def test_build_trajectories_splits_track_when_class_changes():
    observations = [
        Observation(1, 1.0, 5, "person"),
        Observation(2, 2.0, 5, "car"),
        Observation(3, 3.0, 5, "person"),
    ]

    trajectories = build_trajectories(observations, camera_id="cam-1")

    assert [item.track_id for item in trajectories] == [5, 5, 5]
    assert [item.class_name for item in trajectories] == ["person", "car", "person"]
    assert [item.start_seconds for item in trajectories] == [1.0, 2.0, 3.0]
    assert [item.end_seconds for item in trajectories] == [1.0, 2.0, 3.0]


def test_build_trajectories_keeps_same_class_observations_in_one_segment():
    observations = [
        Observation(1, 1.0, 5, "person"),
        Observation(3, 3.0, 5, "person"),
        Observation(2, 2.0, 5, "car"),
    ]

    trajectories = build_trajectories(observations, camera_id="cam-1")

    assert [(item.class_name, item.start_seconds, item.end_seconds) for item in trajectories] == [
        ("person", 1.0, 1.0),
        ("car", 2.0, 2.0),
        ("person", 3.0, 3.0),
    ]


@pytest.mark.parametrize("timestamp", [-1.0, float("nan"), float("inf")])
def test_build_trajectories_rejects_invalid_timestamps(timestamp):
    with pytest.raises(ValueError, match="timestamp"):
        build_trajectories(
            [Observation(1, timestamp, 1, "person")],
            camera_id="cam-1",
        )


def test_trajectory_rejects_observations_from_another_track():
    with pytest.raises(ValueError, match="track_id"):
        Trajectory(
            camera_id="cam-1",
            track_id=1,
            class_name="person",
            observations=(Observation(1, 1.0, 2, "person"),),
        )


def test_trajectory_rejects_out_of_order_observations():
    with pytest.raises(ValueError, match="sorted"):
        Trajectory(
            camera_id="cam-1",
            track_id=1,
            class_name="person",
            observations=(
                Observation(2, 2.0, 1, "person"),
                Observation(1, 1.0, 1, "person"),
            ),
        )


def test_build_trajectories_does_not_mutate_input():
    observations = [
        Observation(2, 2.0, 1, "person"),
        Observation(1, 1.0, 1, "person"),
    ]
    original = observations.copy()

    build_trajectories(observations, camera_id="cam-1")

    assert observations == original
