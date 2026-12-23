"""Memory-conscious sliding-window grouping for timestamped observations."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from math import isfinite
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class TemporalWindow(Generic[T]):
    """A half-open time interval [start_seconds, end_seconds)."""

    index: int
    start_seconds: float
    end_seconds: float
    observations: tuple[T, ...]


def _timestamp(observation: object) -> float:
    if isinstance(observation, Mapping):
        value = observation["timestamp_seconds"]
    else:
        value = getattr(observation, "timestamp_seconds")
    result = float(value)
    if not isfinite(result) or result < 0:
        raise ValueError("Observation timestamps must be finite and non-negative.")
    return result


def iter_sliding_windows(
    observations: Iterable[T],
    window_seconds: float = 5.0,
    overlap_seconds: float = 2.0,
    timestamp_getter: Callable[[T], float] | None = None,
) -> Iterator[TemporalWindow[T]]:
    """Yield overlapping windows from timestamp-ordered observations.

    Input is consumed incrementally. Empty windows are skipped and a final
    partial window is emitted when it contains observations. Intervals are
    half-open, so an observation on a boundary belongs to the later window.
    """
    duration = float(window_seconds)
    overlap = float(overlap_seconds)
    if not isfinite(duration) or duration <= 0:
        raise ValueError("window_seconds must be a finite number greater than zero.")
    if not isfinite(overlap) or overlap < 0 or overlap >= duration:
        raise ValueError("overlap_seconds must be in [0, window_seconds).")

    get_time = timestamp_getter or _timestamp
    iterator = iter(observations)
    try:
        first = next(iterator)
    except StopIteration:
        return

    first_time = float(get_time(first))
    if not isfinite(first_time) or first_time < 0:
        raise ValueError("Observation timestamps must be finite and non-negative.")

    step = duration - overlap
    start = first_time
    end = start + duration
    index = 0
    pending: deque[tuple[float, T]] = deque([(first_time, first)])
    previous = first_time

    for observation in iterator:
        current = float(get_time(observation))
        if not isfinite(current) or current < 0:
            raise ValueError("Observation timestamps must be finite and non-negative.")
        if current < previous:
            raise ValueError("Observations must be sorted by timestamp_seconds.")
        previous = current
        pending.append((current, observation))

        while current >= end:
            selected = tuple(item for time, item in pending if start <= time < end)
            if selected:
                yield TemporalWindow(index, start, end, selected)
            index += 1
            start += step
            end = start + duration
            while pending and pending[0][0] < start:
                pending.popleft()

    selected = tuple(item for time, item in pending if start <= time < end)
    if selected:
        yield TemporalWindow(index, start, end, selected)
