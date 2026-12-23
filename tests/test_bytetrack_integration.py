from types import SimpleNamespace

from cctv_search.detection import ObjectDetector


class FakeTracker:
    def __init__(self):
        self.calls = []
        self.predictor = None

    def track(self, **kwargs):
        self.calls.append(kwargs)
        self.predictor = SimpleNamespace(trackers=None, vid_path=None)
        return [SimpleNamespace(
            names={0: "person"},
            boxes=SimpleNamespace(
                id=[3], xyxy=[[1, 2, 11, 22]], cls=[0], conf=[0.9],
            ),
        )]


def test_track_uses_bytetrack_and_persistent_per_frame_state(make_frames):
    frames = make_frames(3)
    model = FakeTracker()
    detector = ObjectDetector(model=model, device="cpu")
    detections, observations = detector.track(frames)

    assert len(detections) == 3
    assert [item.frame for item in detections] == frames
    assert [item.track_id for item in observations] == [3, 3, 3]
    assert [call["tracker"] for call in model.calls] == ["bytetrack.yaml"] * 3
    assert [call["persist"] for call in model.calls] == [True] * 3
    assert [call["source"] for call in model.calls] == [str(frame.path) for frame in frames]


def test_empty_video_returns_empty_tracking_results(make_frames):
    detector = ObjectDetector(model=FakeTracker(), device="cpu")
    assert detector.track([]) == ([], ())
