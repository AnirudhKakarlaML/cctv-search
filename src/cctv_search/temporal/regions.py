"""Camera metadata and validated spatial regions for CCTV scenes."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import ClassVar


@dataclass(frozen=True)
class Camera:
    """A physical camera and the reference dimensions of its video frame."""

    camera_id: str
    name: str
    frame_width: int
    frame_height: int

    def __post_init__(self) -> None:
        if not isinstance(self.camera_id, str) or not self.camera_id.strip():
            raise ValueError("camera_id must be a non-empty string.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string.")
        for field_name, value in (
            ("frame_width", self.frame_width),
            ("frame_height", self.frame_height),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{field_name} must be a positive integer.")


@dataclass(frozen=True)
class Region:
    """A named polygon in a camera's normalized frame coordinates.

    Polygon vertices are stored as (x, y) pairs in the inclusive range [0, 1].
    The polygon must be simple (non-self-intersecting) and have non-zero area.
    """

    REGION_TYPES: ClassVar[frozenset[str]] = frozenset(
        {"door", "entrance", "exit", "restricted", "custom"}
    )

    region_id: str
    camera_id: str
    name: str
    region_type: str
    polygon: tuple[tuple[float, float], ...]

    def __post_init__(self) -> None:
        for field_name in ("region_id", "camera_id", "name"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string.")

        if not isinstance(self.region_type, str) or self.region_type not in self.REGION_TYPES:
            allowed = ", ".join(sorted(self.REGION_TYPES))
            raise ValueError(f"region_type must be one of: {allowed}.")

        try:
            vertices = tuple(tuple(point) for point in self.polygon)
        except (TypeError, ValueError) as exc:
            raise ValueError("polygon must be an iterable of (x, y) coordinate pairs.") from exc

        if len(vertices) < 3:
            raise ValueError("polygon must contain at least three vertices.")

        normalized: list[tuple[float, float]] = []
        for point in vertices:
            if len(point) != 2:
                raise ValueError("Each polygon vertex must contain exactly two coordinates.")
            x, y = point
            if isinstance(x, bool) or isinstance(y, bool):
                raise ValueError("Polygon coordinates must be finite numbers between 0 and 1.")
            try:
                x_value, y_value = float(x), float(y)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    "Polygon coordinates must be finite numbers between 0 and 1."
                ) from exc
            if not (isfinite(x_value) and isfinite(y_value)):
                raise ValueError("Polygon coordinates must be finite numbers between 0 and 1.")
            if not (0.0 <= x_value <= 1.0 and 0.0 <= y_value <= 1.0):
                raise ValueError("Polygon coordinates must be between 0 and 1.")
            normalized.append((x_value, y_value))

        if len(set(normalized)) != len(normalized):
            raise ValueError("polygon vertices must be distinct; do not repeat the first vertex.")

        if abs(_signed_double_area(normalized)) <= 1e-12:
            raise ValueError("polygon must have non-zero area.")

        count = len(normalized)
        for first in range(count):
            a, b = normalized[first], normalized[(first + 1) % count]
            for second in range(first + 1, count):
                # Consecutive edges share an endpoint by design.
                if second == first or second == (first + 1) % count:
                    continue
                if first == 0 and second == count - 1:
                    continue
                c, d = normalized[second], normalized[(second + 1) % count]
                if _segments_intersect(a, b, c, d):
                    raise ValueError("polygon must not self-intersect.")

        object.__setattr__(self, "polygon", tuple(normalized))


def _signed_double_area(vertices: list[tuple[float, float]]) -> float:
    return sum(
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(vertices, vertices[1:] + vertices[:1])
    )


def _orientation(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(
    a: tuple[float, float],
    b: tuple[float, float],
    point: tuple[float, float],
) -> bool:
    return (
        min(a[0], b[0]) <= point[0] <= max(a[0], b[0])
        and min(a[1], b[1]) <= point[1] <= max(a[1], b[1])
    )


def _segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    """Return whether two closed line segments intersect, including touching."""
    epsilon = 1e-12
    o1, o2 = _orientation(a, b, c), _orientation(a, b, d)
    o3, o4 = _orientation(c, d, a), _orientation(c, d, b)

    if (
        ((o1 > epsilon and o2 < -epsilon) or (o1 < -epsilon and o2 > epsilon))
        and ((o3 > epsilon and o4 < -epsilon) or (o3 < -epsilon and o4 > epsilon))
    ):
        return True

    return (
        (abs(o1) <= epsilon and _on_segment(a, b, c))
        or (abs(o2) <= epsilon and _on_segment(a, b, d))
        or (abs(o3) <= epsilon and _on_segment(c, d, a))
        or (abs(o4) <= epsilon and _on_segment(c, d, b))
    )
