"""YOLO object detection and per-video ByteTrack inference."""
from collections.abc import Callable, Sequence
from pathlib import Path
from statistics import median

from ..models import Detection, ExtractedFrame, FrameDetections
from ..temporal.observations import TrackObservation
from ..tracking import ByteTrackAdapter
from ..utils import pick_device, read_image, run_in_batches


def _sampled_frame_rate(frames: Sequence[ExtractedFrame]) -> int:
    """Estimate FPS from extracted samples for ByteTrack's lost-track clock.

    The tracker receives sparse extracted frames, not native video frames.
    Using its default 30 FPS makes its lost-track buffer much longer in
    wall-clock time than intended. Calibrate the clock to the median sample
    interval; one sample per second is the conservative minimum.
    """
    gaps = [
        float(current.timestamp) - float(previous.timestamp)
        for previous, current in zip(frames, frames[1:])
        if float(current.timestamp) > float(previous.timestamp)
    ]
    return max(1, round(1.0 / median(gaps))) if gaps else 1


class ObjectDetector:
    """Share batched YOLO inference between search and sequential ByteTrack updates."""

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
        """Return ordinary YOLO detections, preserving existing search behaviour."""
        return run_in_batches(frames, self.batch_size, self._detect_batch, on_progress)

    def track(self, frames: Sequence[ExtractedFrame],
              on_progress: Callable[[int, int], None] | None = None) -> tuple[TrackObservation, ...]:
        return self.detect_and_track(frames, on_progress)[1]

    def detect_and_track(
        self, frames: Sequence[ExtractedFrame],
        on_progress: Callable[[int, int], None] | None = None,
    ) -> tuple[list[FrameDetections], tuple[TrackObservation, ...]]:
        """Run YOLO once per batch and keep tracking state local to this video."""
        if not frames:
            return [], ()

        from types import SimpleNamespace

        import yaml
        from ultralytics.engine.results import Boxes
        from ultralytics.trackers.byte_tracker import BYTETracker
        from ultralytics.utils import ROOT

        config = ROOT / "cfg" / "trackers" / "bytetrack.yaml"
        args = SimpleNamespace(**yaml.safe_load(config.read_text(encoding="utf-8")))
        # Keep ByteTrack's association algorithm unchanged; correct only its time base.\n        tracker = BYTETracker(args, frame_rate=_sampled_frame_rate(frames))
        threshold = min(self.confidence, args.track_low_thresh)
        observations = []

        def process(batch):
            images = [read_image(frame.path) for frame in batch]
            outputs = self.model.predict(images, conf=threshold, device=self.device, verbose=False)
            # Finish all GPU transfers before advancing the tracker. A CUDA OOM
            # retry must never apply part of a batch twice.
            results = [output.cpu().numpy() for output in outputs]
            detections = []
            for frame, result in zip(batch, results, strict=True):
                searchable = [d for d in self._parse(result) if d.confidence >= self.confidence]
                detections.append(FrameDetections(frame, searchable))
                # Advance even on empty frames so lost tracks can expire.
                tracks = tracker.update(result.boxes, result.orig_img)
                if len(tracks):
                    # ByteTrack appends the source detection index after xyxy, ID, score, class.
                    result.boxes = Boxes(tracks[:, :-1], result.orig_shape)
                    observations.extend(self._track_adapter.adapt([result], [frame]))
            return detections

        detections = run_in_batches(frames, self.batch_size, process, on_progress)
        return detections, tuple(observations)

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
