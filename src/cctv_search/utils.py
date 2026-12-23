"""Small helpers shared by several modules."""
from collections.abc import Callable, Sequence
from pathlib import Path

import cv2
import numpy as np


def read_image(path: Path) -> np.ndarray:
    """Read an image as BGR. Unlike cv2.imread, this handles any Windows path."""
    image = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Could not read image: {path}")
    return image


def write_jpeg(path: Path, image: np.ndarray, quality: int = 90) -> None:
    ok, buffer = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError(f"Could not encode image: {path}")
    Path(path).write_bytes(buffer.tobytes())


def pick_device() -> str:
    import torch
    return "cuda" if torch.cuda.is_available() else "cpu"


def run_in_batches(items: Sequence, batch_size: int, run: Callable[[Sequence], list],
                   on_progress: Callable[[int, int], None] | None = None) -> list:
    """Call run() on slices of items. If the GPU runs out of memory, halve the batch and retry."""
    import torch

    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    results, start = [], 0
    while start < len(items):
        batch = items[start:start + batch_size]
        out_of_memory = False
        try:
            output = run(batch)
        except torch.cuda.OutOfMemoryError:
            if len(batch) == 1:
                raise
            out_of_memory = True
        if out_of_memory:  # outside the except block, so the failed tensors are released
            torch.cuda.empty_cache()
            batch_size = len(batch) // 2
            continue
        results.extend(output)
        start += len(batch)
        if on_progress:
            on_progress(start, len(items))
    return results


def format_timestamp(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d}"
