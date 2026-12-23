from dataclasses import dataclass

import pytest

from cctv_search.temporal.motion import MotionSummary, analyse_trajectory
from cctv_search.temporal.trajectory import Trajectory


@dataclass(frozen=True)
class Observation:
    timestamp_seconds: float
    track_id: int = 1
    class_name: str = "person"
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 10.0, 10.0)


def make_trajectory(boxes, timestamps=None):
    if timestamps is None:
        timestamps = list(range(len(boxes)))
    observations = tuple(
        Observation(timestamp_seconds=t, bbox=box)
        for t, box in zip(timestamps, boxes)
    )
    return Trajectory("cam-1", 1, "person", observations)


def test_calculates_rightward_displacement_path_and_speed():
    trajectory = make_trajectory(
        [(0, 0, 10, 10), (10, 0, 20, 10), (20, 0, 30, 10)],
        [0.0, 1.0, 2.0],
    )
    result = analyse_trajectory(trajectory)
    assert isinstance(result, MotionSummary)
    assert result.start_center == (5.0, 5.0)
    assert result.end_center == (25.0, 5.0)
    assert result.dx == 20.0
    assert result.dy == 0.0
    assert result.net_displacement_pixels == 20.0
    assert result.path_length_pixels == 20.0
    assert result.duration_seconds == 2.0
    assert result.average_speed_pixels_per_second == 10.0
    assert result.net_speed_pixels_per_second == 10.0
    assert result.is_moving is True
    assert result.horizontal_direction == "right"
    assert result.vertical_direction is None
    assert result.direction == "right"


def test_calculates_diagonal_direction_in_image_coordinates():
    trajectory = make_trajectory(
        [(0, 0, 10, 10), (20, 30, 30, 40)], [1.0, 3.0]
    )
    result = analyse_trajectory(trajectory)
    assert result.direction == "down-right"
    assert result.horizontal_direction == "right"
    assert result.vertical_direction == "down"
    assert result.average_speed_pixels_per_second == pytest.approx(
        (20**2 + 30**2) ** 0.5 / 2
    )


def test_up_and_left_directions_follow_image_coordinate_convention():
    trajectory = make_trajectory(
        [(30, 30, 40, 40), (0, 0, 10, 10)], [0.0, 1.0]
    )
    assert analyse_trajectory(trajectory).direction == "up-left"


def test_path_length_detects_motion_even_when_net_displacement_is_zero():
    trajectory = make_trajectory(
        [(0, 0, 10, 10), (20, 0, 30, 10), (0, 0, 10, 10)],
        [0.0, 1.0, 2.0],
    )
    result = analyse_trajectory(trajectory)
    assert result.path_length_pixels == 40.0
    assert result.net_displacement_pixels == 0.0
    assert result.is_moving is True
    assert result.direction == "no_net_direction"


def test_small_tracking_jitter_is_classified_as_stationary():
    trajectory = make_trajectory(
        [(0, 0, 10, 10), (1, 0, 11, 10), (2, 0, 12, 10)],
        [0.0, 1.0, 2.0],
    )
    result = analyse_trajectory(trajectory, min_movement_pixels=5.0)
    assert result.path_length_pixels == 2.0
    assert result.is_moving is False
    assert result.direction == "stationary"
    assert result.horizontal_direction is None
    assert result.vertical_direction is None


def test_custom_threshold_controls_movement_classification():
    trajectory = make_trajectory(
        [(0, 0, 10, 10), (3, 0, 13, 10)], [0.0, 1.0]
    )
    assert analyse_trajectory(trajectory, min_movement_pixels=2.0).is_moving
    assert not analyse_trajectory(trajectory, min_movement_pixels=3.0).is_moving


def test_single_observation_has_zero_duration_and_speed():
    result = analyse_trajectory(make_trajectory([(0, 0, 10, 10)]))
    assert result.duration_seconds == 0.0
    assert result.average_speed_pixels_per_second == 0.0
    assert result.net_speed_pixels_per_second == 0.0
    assert result.direction == "stationary"


def test_zero_elapsed_time_does_not_divide_by_zero():
    trajectory = make_trajectory(
        [(0, 0, 10, 10), (20, 0, 30, 10)], [1.0, 1.0]
    )
    result = analyse_trajectory(trajectory)
    assert result.path_length_pixels == 20.0
    assert result.average_speed_pixels_per_second == 0.0
    assert result.net_speed_pixels_per_second == 0.0


@pytest.mark.parametrize("threshold", [-1, float("nan"), float("inf"), True, "5"])
def test_rejects_invalid_movement_threshold(threshold):
    with pytest.raises(ValueError, match="min_movement_pixels"):
        analyse_trajectory(
            make_trajectory([(0, 0, 10, 10)]),
            min_movement_pixels=threshold,
        )


def test_rejects_observation_without_bbox():
    @dataclass(frozen=True)
    class MissingBox:
        timestamp_seconds: float
        track_id: int = 1
        class_name: str = "person"

    trajectory = Trajectory("cam-1", 1, "person", (MissingBox(0.0),))
    with pytest.raises(ValueError, match="bbox"):
        analyse_trajectory(trajectory)


def test_rejects_invalid_bounding_box():
    trajectory = make_trajectory([(10, 0, 0, 10)])
    with pytest.raises(ValueError, match="Bounding-box"):
        analyse_trajectory(trajectory)
