"""Convert Ultralytics ByteTrack result objects into temporal observations.

This adapter consumes tracker output; it does not create or manage a tracker.
"""
from __future__ import annotations
from collections.abc import Iterable, Sequence
from typing import Any
from ..models import ExtractedFrame
from ..temporal.observations import TrackObservation

class ByteTrackAdapter:
    """Adapt per-frame Ultralytics Results without changing tracker internals.

    Non-empty results must contain persistent ByteTrack IDs. Missing IDs are
    rejected rather than replaced with synthetic IDs.
    """
    def adapt(self, results: Iterable[Any], frames: Sequence[ExtractedFrame]) -> tuple[TrackObservation, ...]:
        result_list, frame_list = tuple(results), tuple(frames)
        if len(result_list) != len(frame_list):
            raise ValueError("Tracker results and frames must have the same length.")
        observations = []
        for result, frame in zip(result_list, frame_list, strict=True):
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                raise ValueError("Each tracker result must expose boxes.")
            xyxy = _as_list(getattr(boxes, "xyxy", None), "boxes.xyxy")
            if not xyxy:
                continue
            raw_ids = getattr(boxes, "id", None)
            if raw_ids is None:
                raise ValueError("Tracker output contains detections without track IDs. Pass ByteTrack results, not model.predict() output.")
            ids = _as_list(raw_ids, "boxes.id")
            classes = _as_list(getattr(boxes, "cls", None), "boxes.cls")
            confs = _as_list(getattr(boxes, "conf", None), "boxes.conf")
            if len({len(xyxy), len(ids), len(classes), len(confs)}) != 1:
                raise ValueError("Tracker box, ID, class and confidence arrays must align.")
            names = getattr(result, "names", None)
            if names is None:
                raise ValueError("Tracker result must expose class names in result.names.")
            for track_id, class_id, confidence, bbox in zip(ids, classes, confs, xyxy, strict=True):
                tid = _integer_id(track_id)
                try:
                    class_name = names[int(class_id)]
                    box = tuple(float(v) for v in bbox)
                    score = float(confidence)
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    raise ValueError("Invalid class, box or confidence in tracker result.") from exc
                observations.append(TrackObservation(int(frame.index), float(frame.timestamp), tid, class_name, score, box))
        return tuple(observations)

def _as_list(value: Any, field_name: str) -> list[Any]:
    if value is None:
        raise ValueError(f"Tracker result is missing {field_name}.")
    if hasattr(value, "tolist"):
        value = value.tolist()
    try:
        return list(value)
    except TypeError as exc:
        raise ValueError(f"Tracker field {field_name} must be iterable.") from exc

def _integer_id(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("ByteTrack IDs must be integers.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("ByteTrack IDs must be numeric integers.") from exc
    if not number.is_integer():
        raise ValueError("ByteTrack IDs must be integer-valued.")
    return int(number)
