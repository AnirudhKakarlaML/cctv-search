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
    estimated: bool = False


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

    # Never bridge a gap longer than the largest supported sampling interval
    # (5 seconds, plus a small tolerance for frame-time rounding).
    gaps = [b-a for a, b in zip(timestamps, timestamps[1:])]
    events: list[RegionEvent] = []
    for region in region_list:
        polygon = tuple(
            (x * camera.frame_width, y * camera.frame_height)
            for x, y in region.polygon
        )
        inside = tuple(_point_in_polygon(point, polygon) for point in positions)
        distances = tuple(_distance_to_polygon(point, polygon) for point in positions)

        crossed_between_samples = False
        for index in range(1, len(positions)):
            if gaps[index - 1] > 5.1:
                continue
            if not inside[index - 1] and inside[index]:
                events.append(_event("entered", trajectory, region, timestamps[index]))
            elif inside[index - 1] and not inside[index]:
                events.append(_event("exited", trajectory, region, timestamps[index]))
            elif not inside[index - 1] and not inside[index]:
                # At low sampling rates an object can pass completely through a
                # narrow region between two sampled frames. Detect the geometric
                # path crossing instead of requiring a sampled centre inside it.
                intervals = _inside_segment_intervals(
                    positions[index - 1], positions[index], polygon
                )
                for start_fraction, end_fraction in intervals:
                    start_time = timestamps[index - 1] + (
                        timestamps[index] - timestamps[index - 1]
                    ) * start_fraction
                    end_time = timestamps[index - 1] + (
                        timestamps[index] - timestamps[index - 1]
                    ) * end_fraction
                    events.append(_event("entered", trajectory, region, start_time, estimated=True))
                    events.append(_event("exited", trajectory, region, end_time, estimated=True))
                    crossed_between_samples = True

        if gaps and max(gaps) <= 5.1 and not crossed_between_samples and not inside[0] and not inside[-1]:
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
    estimated: bool = False,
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
        estimated=estimated,
        distance_before_pixels=distance_before_pixels,
        distance_after_pixels=distance_after_pixels,
    )


def _inside_segment_intervals(
    start: tuple[float, float],
    end: tuple[float, float],
    polygon: tuple[tuple[float, float], ...],
) -> tuple[tuple[float, float], ...]:
    """Return portions of a sampled centre path that lie inside a polygon.

    Fractions are relative to the start/end observations. This recovers complete
    crossings that would otherwise be missed when both sampled endpoints are
    outside a narrow region.
    """
    dx, dy = end[0] - start[0], end[1] - start[1]
    if dx == 0.0 and dy == 0.0:
        return ()

    intersections: list[float] = []
    for edge_start, edge_end in zip(polygon, polygon[1:] + polygon[:1]):
        ex = edge_end[0] - edge_start[0]
        ey = edge_end[1] - edge_start[1]
        denominator = dx * ey - dy * ex
        if abs(denominator) <= 1e-12:
            continue
        qx, qy = edge_start[0] - start[0], edge_start[1] - start[1]
        fraction = (qx * ey - qy * ex) / denominator
        edge_fraction = (qx * dy - qy * dx) / denominator
        if -1e-10 <= fraction <= 1.0 + 1e-10 and -1e-10 <= edge_fraction <= 1.0 + 1e-10:
            intersections.append(min(1.0, max(0.0, fraction)))

    cuts = [0.0]
    for fraction in sorted(intersections):
        if fraction - cuts[-1] > 1e-8:
            cuts.append(fraction)
    if 1.0 - cuts[-1] > 1e-8:
        cuts.append(1.0)

    intervals = []
    for left, right in zip(cuts, cuts[1:]):
        midpoint = ((start[0] + dx * (left + right) / 2),
                    (start[1] + dy * (left + right) / 2))
        if right - left > 1e-8 and _point_in_polygon(midpoint, polygon):
            intervals.append((left, right))
    return tuple(intervals)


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
