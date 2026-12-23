"""YOLO object detection and per-video ByteTrack inference."""
from collections.abc import Callable, Sequence
from pathlib import Path

from ..models import Detection, ExtractedFrame, FrameDetections
from ..tracking import ByteTrackAdapter
from ..utils import pick_device, read_image, run_in_batches


class ObjectDetector:
    """Runs YOLO detection and ByteTrack while preserving the detection API."""

    def __init__(self, model_path: str | Path = "yolo11n.pt", confidence: float = 0.35,
                 batch_size: int = 16, device: str | None = None, model=None):
        self.confidence = confidence
        self.batch_size = batch_size
        self.device = device or pick_device()
        self.model_path = str(model_path)
        if model is None:
            from ultralytics import YOLO
            model = YOLO(self.model_path)
        self.model = model
        self._track_adapter = ByteTrackAdapter()

    def detect(self, frames: Sequence[ExtractedFrame],
               on_progress: Callable[[int, int], None] | None = None) -> list[FrameDetections]:
        """Return one FrameDetections per input frame, in the same order."""
        return run_in_batches(frames, self.batch_size, self._detect_batch, on_progress)

    def track(self, frames: Sequence[ExtractedFrame],
              on_progress: Callable[[int, int], None] | None = None
              ) -> tuple[list[FrameDetections], tuple]:
        """Run ByteTrack sequentially across frames and return detections + track observations.

        The same YOLO model instance is reused. Tracker state is reset before and
        after this video so IDs cannot leak between separate uploaded videos.
        Sequential calls are intentional: ByteTrack needs frame order and a
        persistent tracker state, not independent per-frame predictions.
        """
        frame_list = tuple(frames)
        if not frame_list:
            return [], ()
        self._reset_tracker()
        results = []
        try:
            for index, frame in enumerate(frame_list, start=1):
                tracked = self.model.track(
                    source=str(frame.path),
                    conf=self.confidence,
                    device=self.device,
                    tracker="bytetrack.yaml",
                    persist=True,
                    verbose=False,
                    stream=False,
                )
                if not isinstance(tracked, (list, tuple)) or len(tracked) != 1:
                    raise RuntimeError(
                        "Ultralytics ByteTrack must return exactly one result for each frame."
                    )
                results.append(tracked[0])
                if on_progress is not None:
                    on_progress(index, len(frame_list))
            observations = self._track_adapter.adapt(results, frame_list)
            detections = [
                FrameDetections(frame, self._parse(result))
                for frame, result in zip(frame_list, results, strict=True)
            ]
            return detections, observations
        finally:
            self._reset_tracker()

    def _reset_tracker(self) -> None:
        """Clear Ultralytics' tracker state between independent video uploads."""
        predictor = getattr(self.model, "predictor", None)
        trackers = getattr(predictor, "trackers", None)
        if trackers is not None:
            for tracker in trackers:
                reset = getattr(tracker, "reset", None)
                if callable(reset):
                    reset()
            # Force the next tracking call to initialise a fresh tracker set.
            predictor.trackers = None
            if hasattr(predictor, "vid_path"):
                predictor.vid_path = None

    def _detect_batch(self, frames: Sequence[ExtractedFrame]) -> list[FrameDetections]:
        images = [read_image(frame.path) for frame in frames]
        outputs = self.model.predict(images, conf=self.confidence, device=self.device,
                                     verbose=False)
        return [FrameDetections(frame, self._parse(output))
                for frame, output in zip(frames, outputs, strict=True)]

    @staticmethod
    def _parse(output) -> list[Detection]:
        boxes = output.boxes
        return [
            Detection(output.names[int(class_id)], float(confidence), tuple(map(float, box)))
            for class_id, confidence, box in zip(
                boxes.cls.tolist(), boxes.conf.tolist(), boxes.xyxy.tolist(), strict=True)
        ]
