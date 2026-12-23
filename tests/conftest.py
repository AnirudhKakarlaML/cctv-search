import cv2
import numpy as np
import pytest

from cctv_search.models import ExtractedFrame
from cctv_search.utils import write_jpeg


@pytest.fixture
def make_frames(tmp_path):
    """Create n small JPEG frames, one second apart."""
    def make(count, folder="images"):
        directory = tmp_path / folder
        directory.mkdir(parents=True, exist_ok=True)
        frames = []
        for i in range(count):
            path = directory / f"{i}.jpg"
            write_jpeg(path, np.full((48, 64, 3), i * 10 % 255, np.uint8))
            frames.append(ExtractedFrame(i * 10, float(i), path))
        return frames
    return make


@pytest.fixture
def sample_video(tmp_path):
    """A 5 second, 10 fps video."""
    path = tmp_path / "sample.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 48))
    assert writer.isOpened()
    for i in range(50):
        writer.write(np.full((48, 64, 3), i * 5, np.uint8))
    writer.release()
    return path
