"""Part 3: image embeddings on disk, one .npy file per video."""
import os
from pathlib import Path

import numpy as np


class VectorStore:
    """512 float32 numbers per frame is 2 KB, so an hour at 1 frame per second is about 7 MB."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, video_id: str) -> Path:
        return self.directory / f"{video_id}.npy"

    def save(self, video_id: str, embeddings: np.ndarray) -> None:
        # Write to a temporary file first, so a crash never leaves half a file behind.
        temporary = self.directory / f"{video_id}.tmp.npy"
        np.save(temporary, np.asarray(embeddings, dtype=np.float32))
        os.replace(temporary, self._path(video_id))

    def load(self, video_id: str) -> np.ndarray:
        return np.load(self._path(video_id))

    def delete(self, video_id: str) -> None:
        self._path(video_id).unlink(missing_ok=True)
