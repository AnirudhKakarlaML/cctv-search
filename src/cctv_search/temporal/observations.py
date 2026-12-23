"""Shared observation contract for tracker-to-temporal integration."""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class TrackObservation:
    """One tracker-associated object observation in a sampled frame."""
    frame_index: int
    timestamp_seconds: float
    track_id: int
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]

    def __post_init__(self) -> None:
        if isinstance(self.frame_index, bool) or not isinstance(self.frame_index, int) or self.frame_index < 0:
            raise ValueError("frame_index must be a non-negative integer.")
        if isinstance(self.track_id, bool) or not isinstance(self.track_id, int):
            raise ValueError("track_id must be an integer.")
        if not isinstance(self.class_name, str) or not self.class_name.strip():
            raise ValueError("class_name must be a non-empty string.")
        timestamp, confidence = float(self.timestamp_seconds), float(self.confidence)
        if not isfinite(timestamp) or timestamp < 0:
            raise ValueError("timestamp_seconds must be finite and non-negative.")
        if not isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError("confidence must be finite and between 0 and 1.")
        if len(self.bbox) != 4:
            raise ValueError("bbox must contain exactly four coordinates.")
        box = tuple(float(value) for value in self.bbox)
        if not all(isfinite(value) for value in box):
            raise ValueError("bbox coordinates must be finite.")
        x1, y1, x2, y2 = box
        if x2 < x1 or y2 < y1:
            raise ValueError("bbox maximum coordinates must not be below minimum coordinates.")
        object.__setattr__(self, "timestamp_seconds", timestamp)
        object.__setattr__(self, "confidence", confidence)
        object.__setattr__(self, "bbox", box)
