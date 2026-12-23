"""Data types passed between modules. This file is the contract between the four parts."""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ExtractedFrame:
    """One sampled frame, saved as a JPEG."""
    index: int          # frame number in the original video
    timestamp: float    # seconds from the start of the video
    path: Path


@dataclass(frozen=True)
class Detection:
    """One object. The box is (x1, y1, x2, y2) in pixels of the saved frame."""
    class_name: str
    confidence: float
    box: tuple[float, float, float, float]


@dataclass(frozen=True)
class FrameDetections:
    frame: ExtractedFrame
    detections: list[Detection] = field(default_factory=list)


@dataclass(frozen=True)
class SearchResult:
    rank: int
    score: float        # cosine similarity, -1 to 1
    frame_id: int
    video_id: str
    video_name: str
    video_path: Path
    frame_path: Path
    timestamp: float
    detections: list[Detection] = field(default_factory=list)
