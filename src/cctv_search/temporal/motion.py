"""Low-level motion summaries for tracked-object trajectories."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot, isfinite

from .trajectory import Trajectory, bbox_center


@dataclass(frozen=True)
class MotionSummary:
    """Pixel-space movement statistics for one tracked-object trajectory."""

    start_center: tuple[float, float]
    end_center: tuple[float, float]
    dx: float
    dy: float
    net_displacement_pixels: float
    path_length_pixels: float
    duration_seconds: float
    average_speed_pixels_per_second: float
    net_speed_pixels_per_second: float
    is_moving: bool
    horizontal_direction: str | None
    vertical_direction: str | None
    direction: str


def analyse_trajectory(
    trajectory: Trajectory,
    min_movement_pixels: float = 5.0,
) -> MotionSummary:
    """Calculate displacement, path length, speed, and direction.

    The threshold is applied to total path length for moving/stationary
    classification and to net axis displacement for direction labels.
    Image x increases rightwards and image y increases downwards.
    """
    if (
        isinstance(min_movement_pixels, bool)
        or not isinstance(min_movement_pixels, (int, float))
        or not isfinite(float(min_movement_pixels))
        or min_movement_pixels < 0
    ):
        raise ValueError("min_movement_pixels must be a finite, non-negative number.")

    centres: list[tuple[float, float]] = []
    timestamps: list[float] = []
    for observation in trajectory.observations:
        try:
            bbox = observation.bbox
        except AttributeError as exc:
            raise ValueError("Each trajectory observation must have a bbox.") from exc
        centres.append(bbox_center(bbox))
        try:
            timestamps.append(float(observation.timestamp_seconds))
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(
                "Each trajectory observation must have a numeric timestamp_seconds."
            ) from exc

    start_center, end_center = centres[0], centres[-1]
    dx = end_center[0] - start_center[0]
    dy = end_center[1] - start_center[1]
    net_displacement = hypot(dx, dy)
    path_length = sum(
        hypot(current[0] - previous[0], current[1] - previous[1])
        for previous, current in zip(centres, centres[1:])
    )
    duration = timestamps[-1] - timestamps[0]
    average_speed = path_length / duration if duration > 0 else 0.0
    net_speed = net_displacement / duration if duration > 0 else 0.0

    is_moving = path_length > float(min_movement_pixels)
    horizontal = (
        "right" if dx > min_movement_pixels
        else "left" if dx < -min_movement_pixels
        else None
    )
    vertical = (
        "down" if dy > min_movement_pixels
        else "up" if dy < -min_movement_pixels
        else None
    )

    if not is_moving:
        direction = "stationary"
        horizontal = None
        vertical = None
    elif horizontal and vertical:
        direction = f"{vertical}-{horizontal}"
    elif horizontal:
        direction = horizontal
    elif vertical:
        direction = vertical
    else:
        direction = "no_net_direction"

    return MotionSummary(
        start_center=start_center,
        end_center=end_center,
        dx=dx,
        dy=dy,
        net_displacement_pixels=net_displacement,
        path_length_pixels=path_length,
        duration_seconds=duration,
        average_speed_pixels_per_second=average_speed,
        net_speed_pixels_per_second=net_speed,
        is_moving=is_moving,
        horizontal_direction=horizontal,
        vertical_direction=vertical,
        direction=direction,
    )
