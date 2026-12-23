from dataclasses import dataclass

import pytest

from cctv_search.temporal import TemporalWindow, iter_sliding_windows


@dataclass
class Observation:
    timestamp_seconds: float
    value: str


def test_creates_overlapping_windows():
    items = [
        Observation(0, "a"), Observation(1, "b"),
        Observation(3, "c"), Observation(4, "d"),
        Observation(6, "e"), Observation(7, "f"),
    ]
    result = list(iter_sliding_windows(items, 5, 2))
    assert result == [
        TemporalWindow(0, 0, 5, tuple(items[:4])),
        TemporalWindow(1, 3, 8, tuple(items[2:])),
    ]


def test_boundary_observation_belongs_to_later_window():
    items = [Observation(0, "a"), Observation(5, "b")]
    result = list(iter_sliding_windows(items, 5, 0))
    assert [window.observations for window in result] == [(items[0],), (items[1],)]


def test_accepts_mapping_observations():
    items = [{"timestamp_seconds": 1.0}, {"timestamp_seconds": 2.0}]
    result = list(iter_sliding_windows(items))
    assert result[0].observations == tuple(items)


def test_supports_custom_timestamp_getter():
    items = [{"time": 1.0}, {"time": 2.0}]
    result = list(iter_sliding_windows(items, timestamp_getter=lambda item: item["time"]))
    assert result[0].start_seconds == 1.0


def test_empty_input_returns_no_windows():
    assert list(iter_sliding_windows([])) == []


@pytest.mark.parametrize(
    ("duration", "overlap"),
    [(0, 0), (-1, 0), (5, -1), (5, 5), (float("inf"), 0)],
)
def test_rejects_invalid_window_configuration(duration, overlap):
    with pytest.raises(ValueError):
        list(iter_sliding_windows([], duration, overlap))


def test_rejects_out_of_order_observations():
    items = [Observation(2, "later"), Observation(1, "earlier")]
    with pytest.raises(ValueError, match="sorted"):
        list(iter_sliding_windows(items))


@pytest.mark.parametrize("timestamp", [-1, float("nan"), float("inf")])
def test_rejects_invalid_timestamps(timestamp):
    with pytest.raises(ValueError, match="finite and non-negative"):
        list(iter_sliding_windows([Observation(timestamp, "bad")]))


def test_skips_empty_gaps_and_emits_final_partial_window():
    items = [Observation(0, "a"), Observation(12, "b")]
    result = list(iter_sliding_windows(items, 5, 2))
    assert result[0].observations == (items[0],)
    assert result[-1].observations == (items[1],)
    assert result[-1].start_seconds == 9
