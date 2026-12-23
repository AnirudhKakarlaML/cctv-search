"""Part 4: connects ingestion, detection, embeddings, storage and search."""
import hashlib
import os
import shutil
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import BinaryIO

from .config import Settings
from .detection import ObjectDetector
from .embeddings import ClipEmbedder
from .ingestion import extract_frames
from .models import SearchResult
from .search import SearchEngine
from .storage import Database, VectorStore

Progress = Callable[[str, float], None]  # (stage name, fraction of the whole job, 0 to 1)


class Pipeline:
    def __init__(self, settings: Settings | None = None, detector=None, embedder=None):
        self.settings = settings or Settings()
        self.settings.create_dirs()
        self.database = Database(self.settings.db_path, self.settings.data_dir)
        self.vectors = VectorStore(self.settings.embeddings_dir)
        self.engine = SearchEngine(self.database, self.vectors)
        self._detector, self._embedder = detector, embedder
        # Two browser tabs, or a refresh, can start two runs. Only one may change files at a time.
        self._lock = threading.RLock()

    # Models are loaded on first use, so the app opens quickly.
    @property
    def detector(self) -> ObjectDetector:
        if self._detector is None:
            model = Path(self.settings.yolo_model)
            if not model.exists():
                model = self.settings.models_dir / model.name
            self._detector = ObjectDetector(model, self.settings.detection_confidence,
                                            self.settings.detection_batch_size)
        return self._detector

    @property
    def embedder(self) -> ClipEmbedder:
        if self._embedder is None:
            self._embedder = ClipEmbedder(
                self.settings.clip_model, self.settings.clip_pretrained,
                self.settings.embedding_batch_size, cache_dir=self.settings.models_dir)
        return self._embedder

    def process_video(self, source: BinaryIO, name: str, interval: float = 1.0,
                      on_progress: Progress | None = None) -> str:
        """Index a video and return its id. The same file again replaces its old index."""
        report = on_progress or (lambda stage, fraction: None)

        while not self._lock.acquire(timeout=0.5):
            report("Waiting for another video to finish", 0.0)
        try:
            return self._process(source, name, interval, report)
        finally:
            self._lock.release()

    def _process(self, source: BinaryIO, name: str, interval: float, report: Progress) -> str:
        def stage(label: str, begin: float, end: float):
            return lambda done, total: report(label, begin + (end - begin) * done / total)

        report("Saving video", 0.0)
        video_id, video_path = self._store_upload(source, name)
        already_indexed = any(v.id == video_id for v in self.database.list_videos())
        # Work in a new folder, so a failed re-run leaves the old index usable.
        frames_dir = self.settings.frames_dir / video_id / os.urandom(4).hex()
        try:
            info, frames = extract_frames(video_path, frames_dir, interval,
                                          on_progress=stage("Extracting frames", 0.02, 0.25))
            report("Loading detection model", 0.25)
            detections = self.detector.detect(frames, stage("Detecting objects", 0.27, 0.6))
            report("Loading search model", 0.6)
            embeddings = self.embedder.embed_images(
                [frame.path for frame in frames], stage("Making frames searchable", 0.63, 0.97))
            report("Saving index", 0.97)
            self.database.delete_video(video_id)
            self.vectors.save(video_id, embeddings)
            self.database.save_video(video_id, name, video_path, info.duration, info.fps,
                                     info.width, info.height, detections)
        except BaseException:  # includes Streamlit stopping the script half-way
            shutil.rmtree(frames_dir, ignore_errors=True)
            if not already_indexed:
                self.delete_video(video_id)
            raise
        for old in frames_dir.parent.iterdir():
            if old != frames_dir:
                shutil.rmtree(old, ignore_errors=True)
        report("Done", 1.0)
        return video_id

    def search(self, text: str, top_k: int = 12, video_ids: Sequence[str] | None = None,
               required_classes: Sequence[str] = (), min_gap: float = 0.0) -> list[SearchResult]:
        return self.engine.search(self.embedder.embed_text(text), top_k, video_ids,
                                  required_classes, min_gap)

    def delete_video(self, video_id: str) -> None:
        """Remove a video and everything made from it."""
        with self._lock:
            self.database.delete_video(video_id)
            self.vectors.delete(video_id)
            shutil.rmtree(self.settings.frames_dir / video_id, ignore_errors=True)
            for folder in (self.settings.videos_dir, self.settings.clips_dir):
                for path in folder.glob(f"{video_id}*"):
                    path.unlink(missing_ok=True)

    def _store_upload(self, source: BinaryIO, name: str) -> tuple[str, Path]:
        """Copy the upload to disk in chunks. The id is a hash of the content."""
        digest = hashlib.sha256()
        temporary = self.settings.videos_dir / f"upload-{os.urandom(4).hex()}.tmp"
        try:
            with open(temporary, "wb") as target:
                while chunk := source.read(8 * 1024 * 1024):
                    digest.update(chunk)
                    target.write(chunk)
            video_id = digest.hexdigest()[:16]
            path = self.settings.videos_dir / f"{video_id}{Path(name).suffix.lower()}"
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return video_id, path
