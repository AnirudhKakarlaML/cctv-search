"""Connect ingestion, YOLO + ByteTrack, temporal analysis, embeddings and storage."""
import hashlib
import json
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
from .search import GUN_SCENE, SCENES, RelevanceCheck, SearchEngine, embed_phrases
from .storage import Database, VectorStore
from .temporal.activity import build_activity_intervals, observation_id
from .temporal import (
    Camera, Region, analyse_trajectory, build_trajectories,
    detect_region_events, iter_sliding_windows,
)

Progress = Callable[[str, float], None]


class Pipeline:
    def __init__(self, settings: Settings | None = None, detector=None, embedder=None):
        self.settings = settings or Settings()
        self.settings.create_dirs()
        self.database = Database(self.settings.db_path, self.settings.data_dir)
        self.vectors = VectorStore(self.settings.embeddings_dir)
        self.engine = SearchEngine(self.database, self.vectors)
        self._detector, self._embedder = detector, embedder
        self._scenes = None
        self._lock = threading.RLock()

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
                      on_progress: Progress | None = None, *, camera_id: str | None = None,
                      camera: Camera | None = None, regions: Sequence[Region] = ()) -> str:
        """Index a video and its temporal metadata; camera regions are optional."""
        report = on_progress or (lambda stage, fraction: None)
        while not self._lock.acquire(timeout=0.5):
            report("Waiting for another video to finish", 0.0)
        try:
            return self._process(source, name, interval, report, camera_id, camera, regions)
        finally:
            self._lock.release()

    def _process(self, source: BinaryIO, name: str, interval: float, report: Progress,
                 camera_id: str | None, camera: Camera | None,
                 regions: Sequence[Region]) -> str:
        def stage(label: str, begin: float, end: float):
            return lambda done, total: report(label, begin + (end - begin) * done / total)

        report("Saving video", 0.0)
        video_id, video_path = self._store_upload(source, name)
        already_indexed = any(v.id == video_id for v in self.database.list_videos())
        frames_dir = self.settings.frames_dir / video_id / os.urandom(4).hex()
        temporal_path = self.settings.temporal_dir / f"{video_id}.json"
        try:
            info, frames = extract_frames(video_path, frames_dir, interval,
                                          on_progress=stage("Extracting frames", 0.02, 0.22))
            report("Loading detection and tracking model", 0.22)

            combined = getattr(self.detector, "detect_and_track", None)
            if callable(combined):
                detections, observations = combined(
                    frames, stage("Detecting and tracking objects", 0.24, 0.58))
            else:
                # Compatibility with injected detectors using the original API.
                detections = self.detector.detect(frames, stage("Detecting objects", 0.24, 0.40))
                track = getattr(self.detector, "track", None)
                observations = track(frames, stage("Tracking objects", 0.40, 0.58)) if callable(track) else ()

            resolved_camera_id = camera_id or (camera.camera_id if camera else video_id)
            trajectories = build_trajectories(observations, resolved_camera_id)
            windows = tuple(iter_sliding_windows(observations))
            activities = build_activity_intervals(trajectories)
            motion = [analyse_trajectory(item) for item in trajectories]
            events = ()
            if camera is not None:
                if camera.camera_id != resolved_camera_id:
                    raise ValueError("camera_id must match the supplied camera.camera_id.")
                if (camera.frame_width, camera.frame_height) != (info.width, info.height):
                    raise ValueError("Camera dimensions must match the extracted video frame dimensions.")
                events = tuple(
                    event
                    for trajectory in trajectories
                    for event in detect_region_events(trajectory, camera, regions)
                )
            temporal_payload = {
                "schema_version": 2,
                "camera_id": resolved_camera_id,
                "window_count": len(windows),
                "track_observation_count": len(observations),
                "observations": [
                    {
                        "observation_id": observation_id(item),
                        "frame_index": item.frame_index,
                        "timestamp_seconds": item.timestamp_seconds,
                        "track_id": item.track_id,
                        "class_name": item.class_name,
                        "confidence": item.confidence,
                        "bbox": list(item.bbox),
                        "source_pass": "coarse",
                    }
                    for item in observations
                ],
                "windows": [
                    {
                        "window_index": window.index,
                        "start_seconds": window.start_seconds,
                        "end_seconds": window.end_seconds,
                        "observation_refs": [observation_id(item) for item in window.observations],
                    }
                    for window in windows
                ],
                "activities": [item.to_dict() for item in activities],
                "trajectories": [
                    {
                        "track_id": trajectory.track_id,
                        "class_name": trajectory.class_name,
                        "start_seconds": trajectory.start_seconds,
                        "end_seconds": trajectory.end_seconds,
                        "motion": {
                            "direction": summary.direction,
                            "path_length_pixels": summary.path_length_pixels,
                            "net_displacement_pixels": summary.net_displacement_pixels,
                            "average_speed_pixels_per_second": summary.average_speed_pixels_per_second,
                            "is_moving": summary.is_moving,
                        },
                    }
                    for trajectory, summary in zip(trajectories, motion, strict=True)
                ],
                "events": [
                    {
                        "event_type": event.event_type,
                        "estimated": event.estimated,
                        "track_id": event.track_id,
                        "class_name": event.class_name,
                        "region_id": event.region_id,
                        "region_name": event.region_name,
                        "timestamp_seconds": event.timestamp_seconds,
                    }
                    for event in events
                ],
            }
            report("Loading search model", 0.6)
            embeddings = self.embedder.embed_images(
                [frame.path for frame in frames], stage("Making frames searchable", 0.63, 0.94))
            report("Saving index", 0.95)
            self.database.delete_video(video_id)
            self.vectors.save(video_id, embeddings)
            self.database.save_video(video_id, name, video_path, info.duration, info.fps,
                                     info.width, info.height, detections)
            temporary = temporal_path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(temporal_payload, indent=2), encoding="utf-8")
            os.replace(temporary, temporal_path)
        except BaseException:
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
               required_classes: Sequence[str] = (), min_gap: float = 0.0,
               include_weak: bool = False) -> list[SearchResult]:
        """Return matching frames, best first, or an empty list if nothing really matches.

        include_weak=True returns the closest frames even when none of them fit the text.
        """
        if not text.strip():
            raise ValueError("The search text is empty")
        query = embed_phrases(self.embedder.embed_texts, [text])[0]
        check = None
        if not include_weak:
            if self._scenes is None:
                self._scenes = embed_phrases(self.embedder.embed_texts, [*SCENES, GUN_SCENE])
            check = RelevanceCheck(text, query, self._scenes[:-1],
                                   self.settings.match_margin, self._scenes[-1])
        return self.engine.search(query, top_k, video_ids, required_classes, min_gap, check)

    def delete_video(self, video_id: str) -> None:
        with self._lock:
            self.database.delete_video(video_id)
            self.vectors.delete(video_id)
            shutil.rmtree(self.settings.frames_dir / video_id, ignore_errors=True)
            (self.settings.temporal_dir / f"{video_id}.json").unlink(missing_ok=True)
            for folder in (self.settings.videos_dir, self.settings.clips_dir):
                for path in folder.glob(f"{video_id}*"):
                    path.unlink(missing_ok=True)

    def _store_upload(self, source: BinaryIO, name: str) -> tuple[str, Path]:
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
