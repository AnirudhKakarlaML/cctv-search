"""Trajectory models and grouping helpers for tracked video observations."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite
from typing import TypeVar


ObservationT = TypeVar("ObservationT")


@dataclass(frozen=True)
class Trajectory:
    """Chronologically ordered observations for one tracked object in one camera."""

    camera_id: str
    track_id: int
    class_name: str
    observations: tuple[object, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.camera_id, str) or not self.camera_id.strip():
            raise ValueError("camera_id must be a non-empty string.")
        if isinstance(self.track_id, bool) or not isinstance(self.track_id, int):
            raise ValueError("track_id must be an integer.")
        if not isinstance(self.class_name, str) or not self.class_name.strip():
            raise ValueError("class_name must be a non-empty string.")

        observations = tuple(self.observations)
        if not observations:
            raise ValueError("A trajectory must contain at least one observation.")

        previous_timestamp = -1.0
        for observation in observations:
            timestamp = _read_timestamp(observation)
            if timestamp < previous_timestamp:
                raise ValueError("Trajectory observations must be sorted by timestamp.")
            previous_timestamp = timestamp
            if _read_track_id(observation) != self.track_id:
                raise ValueError("All observations must have the trajectory's track_id.")
            if _read_class_name(observation) != self.class_name:
                raise ValueError("All observations must have the trajectory's class_name.")

        object.__setattr__(self, "observations", observations)

    @property
    def start_seconds(self) -> float:
        """Timestamp of the first observation."""
        return _read_timestamp(self.observations[0])

    @property
    def end_seconds(self) -> float:
        """Timestamp of the last observation."""
        return _read_timestamp(self.observations[-1])

    @property
    def duration_seconds(self) -> float:
        """Elapsed time between the first and last observations."""
        return self.end_seconds - self.start_seconds


def _read_timestamp(observation: object) -> float:
    try:
        timestamp = float(getattr(observation, "timestamp_seconds"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("Each observation must have a numeric timestamp_seconds.") from exc
    if not isfinite(timestamp) or timestamp < 0:
        raise ValueError("Observation timestamps must be finite and non-negative.")
    return timestamp


def _read_track_id(observation: object) -> int:
    try:
        track_id = getattr(observation, "track_id")
    except AttributeError as exc:
        raise ValueError("Each observation must have a track_id.") from exc
    if isinstance(track_id, bool) or not isinstance(track_id, int):
        raise ValueError("Observation track_id must be an integer.")
    return track_id


def _read_class_name(observation: object) -> str:
    try:
        class_name = getattr(observation, "class_name")
    except AttributeError as exc:
        raise ValueError("Each observation must have a class_name.") from exc
    if not isinstance(class_name, str) or not class_name.strip():
        raise ValueError("Observation class_name must be a non-empty string.")
    return class_name


def bbox_center(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
    """Return the centre (x, y) of an (x1, y1, x2, y2) bounding box."""
    if len(bbox) != 4:
        raise ValueError("bbox must contain exactly four coordinates.")
    try:
        x1, y1, x2, y2 = (float(value) for value in bbox)
    except (TypeError, ValueError) as exc:
        raise ValueError("Bounding-box coordinates must be numeric.") from exc
    if not all(isfinite(value) for value in (x1, y1, x2, y2)):
        raise ValueError("Bounding-box coordinates must be finite.")
    if x2 < x1 or y2 < y1:
        raise ValueError("Bounding-box maximum coordinates must not be below minimum coordinates.")
    return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


def build_trajectories(
    observations: Iterable[ObservationT],
    camera_id: str,
) -> tuple[Trajectory, ...]:
    """Group observations by track ID and split trajectories when the class changes.

    Observations may arrive interleaved across tracks. Each track's observations
    are sorted by timestamp, then divided into chronological class-consistent
    segments. A class change therefore starts a new trajectory rather than
    aborting video ingestion or combining non-contiguous segments. Camera
    identity is supplied by the caller because TrackObservation is camera-agnostic.
    """
    if not isinstance(camera_id, str) or not camera_id.strip():
        raise ValueError("camera_id must be a non-empty string.")

    grouped: dict[int, list[object]] = defaultdict(list)
    for observation in observations:
        track_id = _read_track_id(observation)
        _read_class_name(observation)
        _read_timestamp(observation)
        grouped[track_id].append(observation)

    trajectories = []
    for track_id in sorted(grouped):
        ordered = sorted(grouped[track_id], key=_read_timestamp)
        segments: list[list[object]] = []
        for observation in ordered:
            if not segments or _read_class_name(segments[-1][-1]) != _read_class_name(observation):
                segments.append([])
            segments[-1].append(observation)

        for segment in segments:
            trajectories.append(
                Trajectory(
                    camera_id=camera_id,
                    track_id=track_id,
                    class_name=_read_class_name(segment[0]),
                    observations=tuple(segment),
                )
            )
    return tuple(trajectories)
