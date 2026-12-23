"""Part 1: object detection with YOLO11n."""
from collections.abc import Callable, Sequence
from pathlib import Path

from ..models import Detection, ExtractedFrame, FrameDetections
from ..utils import pick_device, read_image, run_in_batches


class ObjectDetector:
    """Detects the 80 COCO classes (person, car, bicycle, motorcycle, backpack, ...).

    Pass `model` to inject a fake in tests; otherwise YOLO is loaded, and downloaded
    to `model_path` on first use.
    """

    def __init__(self, model_path: str | Path = "yolo11n.pt", confidence: float = 0.35,
                 batch_size: int = 16, device: str | None = None, model=None):
        self.confidence = confidence
        self.batch_size = batch_size
        self.device = device or pick_device()
        if model is None:
            from ultralytics import YOLO
            model = YOLO(str(model_path))
        self.model = model

    def detect(self, frames: Sequence[ExtractedFrame],
               on_progress: Callable[[int, int], None] | None = None) -> list[FrameDetections]:
        """Return one FrameDetections per input frame, in the same order."""
        return run_in_batches(frames, self.batch_size, self._detect_batch, on_progress)

    def _detect_batch(self, frames: Sequence[ExtractedFrame]) -> list[FrameDetections]:
        # Images are read here, one batch at a time, so a long video never fills the memory.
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
