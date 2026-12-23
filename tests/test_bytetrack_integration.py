import numpy as np
from ultralytics.engine.results import Results

from cctv_search.detection import ObjectDetector


class Predictions:
    """Feed deterministic detections into the real Ultralytics ByteTrack implementation."""

    def __init__(self, scores):
        self.scores = iter(scores)
        self.calls = []

    def predict(self, images, conf, **kwargs):
        self.calls.append((len(images), conf))
        results = []
        for image in images:
            score = next(self.scores)
            rows = [[1, 2, 11, 22, score, 0]] if score >= conf else []
            boxes = np.array(rows, dtype=np.float32).reshape(-1, 6)
            results.append(Results(image, path="frame.jpg", names={0: "person"}, boxes=boxes))
        return results


def test_weak_detection_continues_track_across_batches_without_entering_search(make_frames):
    model = Predictions([0.9, 0.8, 0.16, 0.9])
    detector = ObjectDetector(model=model, device="cpu", batch_size=2)
    detections, observations = detector.detect_and_track(make_frames(4))

    assert model.calls == [(2, 0.1), (2, 0.1)]
    assert [len(item.detections) for item in detections] == [1, 1, 0, 1]
    assert [item.frame_index for item in observations] == [0, 10, 20, 30]
    assert len({item.track_id for item in observations}) == 1


def test_track_state_does_not_cross_videos(make_frames):
    detector = ObjectDetector(model=Predictions([0.9, 0.16]), device="cpu")
    frames = make_frames(1)
    assert len(detector.track(frames)) == 1
    assert detector.track(frames) == ()


def test_empty_frame_and_unconfirmed_track_preserve_search(make_frames):
    detector = ObjectDetector(model=Predictions([0, 0.9]), device="cpu")
    detections, observations = detector.detect_and_track(make_frames(2))
    assert [len(item.detections) for item in detections] == [0, 1]
    assert observations == ()


def test_empty_video_returns_no_tracking_observations():
    detector = ObjectDetector(model=Predictions([]), device="cpu")
    assert detector.track([]) == ()
