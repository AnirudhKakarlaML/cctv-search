"""Human-readable activity intervals derived from tracker observations.

These are deliberately conservative: tracker IDs remain local source identifiers,
a final observation is not described as a confirmed disappearance, and movement
is derived from bounding-box centres rather than interpreted as intent.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from math import hypot
from statistics import median
from typing import Iterable

from .observations import TrackObservation
from .trajectory import Trajectory, bbox_center


@dataclass(frozen=True)
class ActivityInterval:
    """One evidence-linked activity interval for a tracker-associated segment."""

    activity_id: str
    activity_type: str
    track_id: int
    class_name: str
    start_seconds: float
    end_seconds: float
    evidence_level: str
    direction: str | None
    mean_detection_confidence: float
    evidence_refs: tuple[str, ...]

    def to_dict(self) -> dict:
        result = asdict(self)
        result["evidence_refs"] = list(self.evidence_refs)
        return result


def observation_id(observation: TrackObservation) -> str:
    """Return a deterministic ID for one sampled-frame tracker observation."""
    return f"frame-{observation.frame_index}-track-{observation.track_id}-{observation.class_name}"


def _direction(dx: float, dy: float, threshold: float) -> str:
    horizontal = "right" if dx > threshold else "left" if dx < -threshold else ""
    vertical = "down" if dy > threshold else "up" if dy < -threshold else ""
    if horizontal and vertical:
        return f"{vertical}-{horizontal}"
    return horizontal or vertical or "stationary"


def _max_gap(observations: tuple[object, ...]) -> float:
    gaps = [
        float(current.timestamp_seconds) - float(previous.timestamp_seconds)
        for previous, current in zip(observations, observations[1:])
        if float(current.timestamp_seconds) > float(previous.timestamp_seconds)
    ]
    return max(2.0, 3.0 * median(gaps)) if gaps else 2.0


def build_activity_intervals(
    trajectories: Iterable[Trajectory],
    *,
    min_movement_pixels: float = 5.0,
    max_gap_seconds: float | None = None,
) -> tuple[ActivityInterval, ...]:
    """Build appearance, last-observed, movement and stationary intervals.

    Large observation gaps are not bridged. A last-observed marker is not proof
    that an object left the scene. Movement is a derived image-space estimate.
    """
    if min_movement_pixels < 0:
        raise ValueError("min_movement_pixels must be non-negative.")
    if max_gap_seconds is not None and max_gap_seconds <= 0:
        raise ValueError("max_gap_seconds must be greater than zero.")

    output: list[ActivityInterval] = []
    for trajectory in trajectories:
        observations = tuple(trajectory.observations)
        if not observations:
            continue

        refs = tuple(observation_id(item) for item in observations)
        first, last = observations[0], observations[-1]
        prefix = f"track-{trajectory.track_id}-{trajectory.class_name}"
        output.append(ActivityInterval(
            activity_id=f"{prefix}-appeared-{first.frame_index}",
            activity_type="appeared",
            track_id=trajectory.track_id,
            class_name=trajectory.class_name,
            start_seconds=first.timestamp_seconds,
            end_seconds=first.timestamp_seconds,
            evidence_level="observed",
            direction=None,
            mean_detection_confidence=float(first.confidence),
            evidence_refs=(refs[0],),
        ))
        if last.frame_index != first.frame_index:
            output.append(ActivityInterval(
                activity_id=f"{prefix}-last-observed-{last.frame_index}",
                activity_type="last_observed",
                track_id=trajectory.track_id,
                class_name=trajectory.class_name,
                start_seconds=last.timestamp_seconds,
                end_seconds=last.timestamp_seconds,
                evidence_level="observed",
                direction=None,
                mean_detection_confidence=float(last.confidence),
                evidence_refs=(refs[-1],),
            ))

        gap_limit = max_gap_seconds if max_gap_seconds is not None else _max_gap(observations)
        active = None
        for index, (previous, current) in enumerate(zip(observations, observations[1:])):
            start = float(previous.timestamp_seconds)
            end = float(current.timestamp_seconds)
            if end <= start or end - start > gap_limit:
                if active:
                    output.append(active)
                    active = None
                continue

            x1, y1 = bbox_center(previous.bbox)
            x2, y2 = bbox_center(current.bbox)
            dx, dy = x2 - x1, y2 - y1
            distance = hypot(dx, dy)
            kind = "moving" if distance >= min_movement_pixels else "stationary"
            direction = _direction(dx, dy, min_movement_pixels) if kind == "moving" else None
            pair_refs = (refs[index], refs[index + 1])
            pair_confidence = (float(previous.confidence) + float(current.confidence)) / 2.0

            if (active and active.activity_type == kind and active.direction == direction
                    and abs(active.end_seconds - start) < 1e-9):
                active = ActivityInterval(
                    activity_id=active.activity_id,
                    activity_type=kind,
                    track_id=trajectory.track_id,
                    class_name=trajectory.class_name,
                    start_seconds=active.start_seconds,
                    end_seconds=end,
                    evidence_level="derived",
                    direction=direction,
                    mean_detection_confidence=(
                        active.mean_detection_confidence * len(active.evidence_refs)
                        + float(current.confidence)
                    ) / (len(active.evidence_refs) + 1),
                    evidence_refs=active.evidence_refs + (pair_refs[1],),
                )
            else:
                if active:
                    output.append(active)
                active = ActivityInterval(
                    activity_id=f"{prefix}-{kind}-{previous.frame_index}",
                    activity_type=kind,
                    track_id=trajectory.track_id,
                    class_name=trajectory.class_name,
                    start_seconds=start,
                    end_seconds=end,
                    evidence_level="derived",
                    direction=direction,
                    mean_detection_confidence=pair_confidence,
                    evidence_refs=pair_refs,
                )

        if active:
            output.append(active)

    return tuple(sorted(output, key=lambda item: (
        item.start_seconds, item.end_seconds, item.track_id, item.activity_type
    )))
