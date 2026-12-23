"""Sample frames from a video at a fixed time interval."""
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2

from ..models import ExtractedFrame
from ..utils import write_jpeg


@dataclass(frozen=True)
class VideoInfo:
    fps: float
    duration: float
    width: int
    height: int


def extract_frames(video_path: Path, output_dir: Path, interval: float = 1.0,
                   max_width: int = 1280,
                   on_progress: Callable[[int, int], None] | None = None,
                   ) -> tuple[VideoInfo, list[ExtractedFrame]]:
    """Save one frame every `interval` seconds as a JPEG.

    Timestamps come from the video itself, not from frame_number / fps, because phones
    record at a variable frame rate and the simple formula drifts.
    """
    if interval <= 0:
        raise ValueError("interval must be greater than 0")
    capture = cv2.VideoCapture(str(video_path))
    try:
        if not capture.isOpened():
            raise ValueError("This file could not be opened as a video.")
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not 0 < fps < 1000:
            fps = 25.0
        total = max(int(capture.get(cv2.CAP_PROP_FRAME_COUNT)), 0)
        output_dir.mkdir(parents=True, exist_ok=True)

        frames: list[ExtractedFrame] = []
        width = height = 0
        index, timestamp, next_sample = 0, 0.0, 0.0
        while capture.grab():
            reported = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000
            # Some files report no usable time after the first frame. Fall back to the frame rate.
            timestamp = reported if index == 0 or reported > timestamp else timestamp + 1 / fps
            if timestamp + 1e-6 >= next_sample:
                ok, image = capture.retrieve()
                if ok:
                    height, width = image.shape[:2]
                    if width > max_width:
                        size = (max_width, round(height * max_width / width))
                        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
                    path = output_dir / f"{index:08d}.jpg"
                    write_jpeg(path, image)
                    frames.append(ExtractedFrame(index, timestamp, path))
                    while next_sample <= timestamp + 1e-6:
                        next_sample += interval
            index += 1
            if on_progress and total and index % 30 == 0:
                on_progress(min(index, total), total)
    finally:
        capture.release()

    if not frames:
        raise ValueError("No frames could be read from this video.")
    return VideoInfo(fps, timestamp + 1 / fps, width, height), frames
