"""Region-relative event detection for tracked-object trajectories."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from math import hypot, isfinite

from .regions import Camera, Region
from .trajectory import Trajectory, bbox_center


@dataclass(frozen=True)
class RegionEvent:
    """An observed transition or approach relative to a camera region."""

    event_type: str
    camera_id: str
    track_id: int
    class_name: str
    region_id: str
    region_name: str
    region_type: str
    timestamp_seconds: float
    distance_before_pixels: float | None = None
    distance_after_pixels: float | None = None


def detect_region_events(
    trajectory: Trajectory,
    camera: Camera,
    regions: Iterable[Region],
    *,
    min_approach_distance_pixels: float = 20.0,
) -> tuple[RegionEvent, ...]:
    """Detect region entry, exit, and a net approach trend for one trajectory."""
    if not isinstance(camera, Camera):
        raise ValueError("camera must be a Camera instance.")
    if trajectory.camera_id != camera.camera_id:
        raise ValueError("Trajectory camera_id must match camera.camera_id.")
    if (
        isinstance(min_approach_distance_pixels, bool)
        or not isinstance(min_approach_distance_pixels, (int, float))
        or not isfinite(float(min_approach_distance_pixels))
        or min_approach_distance_pixels < 0
    ):
        raise ValueError("min_approach_distance_pixels must be finite and non-negative.")

    region_list = tuple(regions)
    for region in region_list:
        if not isinstance(region, Region):
            raise ValueError("Every item in regions must be a Region instance.")
        if region.camera_id != camera.camera_id:
            raise ValueError(
                f"Region {region.region_id!r} belongs to camera "
                f"{region.camera_id!r}, not {camera.camera_id!r}."
            )

    positions: list[tuple[float, float]] = []
    timestamps: list[float] = []
    for observation in trajectory.observations:
        try:
            positions.append(bbox_center(observation.bbox))
            timestamp = float(observation.timestamp_seconds)
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(
                "Each observation must provide a valid bbox and timestamp_seconds."
            ) from exc
        if not isfinite(timestamp) or timestamp < 0:
            raise ValueError("Observation timestamps must be finite and non-negative.")
        timestamps.append(timestamp)

    events: list[RegionEvent] = []
    for region in region_list:
        polygon = tuple(
            (x * camera.frame_width, y * camera.frame_height)
            for x, y in region.polygon
        )
        inside = tuple(_point_in_polygon(point, polygon) for point in positions)
        distances = tuple(_distance_to_polygon(point, polygon) for point in positions)

        for index in range(1, len(positions)):
            if not inside[index - 1] and inside[index]:
                events.append(_event("entered", trajectory, region, timestamps[index]))
            elif inside[index - 1] and not inside[index]:
                events.append(_event("exited", trajectory, region, timestamps[index]))

        if len(positions) >= 2 and not inside[0] and not inside[-1]:
            before, after = distances[0], distances[-1]
            if (
                before - after >= float(min_approach_distance_pixels)
                and after > 0.0
            ):
                events.append(
                    _event(
                        "approaching", trajectory, region, timestamps[-1],
                        distance_before_pixels=before,
                        distance_after_pixels=after,
                    )
                )

    events.sort(key=lambda item: (item.timestamp_seconds, item.region_id, item.event_type))
    return tuple(events)


def _event(
    event_type: str,
    trajectory: Trajectory,
    region: Region,
    timestamp: float,
    *,
    distance_before_pixels: float | None = None,
    distance_after_pixels: float | None = None,
) -> RegionEvent:
    return RegionEvent(
        event_type=event_type,
        camera_id=trajectory.camera_id,
        track_id=trajectory.track_id,
        class_name=trajectory.class_name,
        region_id=region.region_id,
        region_name=region.name,
        region_type=region.region_type,
        timestamp_seconds=timestamp,
        distance_before_pixels=distance_before_pixels,
        distance_after_pixels=distance_after_pixels,
    )


def _point_in_polygon(
    point: tuple[float, float],
    polygon: tuple[tuple[float, float], ...],
) -> bool:
    """Treat polygon boundaries as inside."""
    for start, end in zip(polygon, polygon[1:] + polygon[:1]):
        if _point_on_segment(point, start, end):
            return True

    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y1 > y) != (y2 > y):
            crossing_x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < crossing_x:
                inside = not inside
    return inside


def _distance_to_polygon(
    point: tuple[float, float],
    polygon: tuple[tuple[float, float], ...],
) -> float:
    return min(
        _point_to_segment_distance(point, start, end)
        for start, end in zip(polygon, polygon[1:] + polygon[:1])
    )


def _point_to_segment_distance(
    point: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return hypot(point[0] - start[0], point[1] - start[1])
    projection = (
        (point[0] - start[0]) * dx + (point[1] - start[1]) * dy
    ) / length_squared
    projection = min(1.0, max(0.0, projection))
    closest = (start[0] + projection * dx, start[1] + projection * dy)
    return hypot(point[0] - closest[0], point[1] - closest[1])


def _point_on_segment(
    point: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> bool:
    cross = (
        (point[0] - start[0]) * (end[1] - start[1])
        - (point[1] - start[1]) * (end[0] - start[0])
    )
    if abs(cross) > 1e-9:
        return False
    return (
        min(start[0], end[0]) - 1e-9 <= point[0] <= max(start[0], end[0]) + 1e-9
        and min(start[1], end[1]) - 1e-9 <= point[1] <= max(start[1], end[1]) + 1e-9
    )
