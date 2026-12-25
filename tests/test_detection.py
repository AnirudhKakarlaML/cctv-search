from types import SimpleNamespace

import pytest
import torch

from cctv_search.detection import ObjectDetector
from cctv_search.detection.detector import _sampled_frame_rate
from cctv_search.utils import run_in_batches


class FakeYolo:
    """Finds one person per image, plus a bicycle in the first image of each batch."""

    def __init__(self):
        self.batch_sizes = []

    def predict(self, images, **options):
        self.batch_sizes.append(len(images))
        self.options = options
        outputs = []
        for i in range(len(images)):
            rows = [[1, 2, 30, 40, 0.9, 0]] + ([[5, 6, 20, 20, 0.5, 1]] if i == 0 else [])
            data = torch.tensor(rows)
            outputs.append(SimpleNamespace(
                names={0: "person", 1: "bicycle"},
                boxes=SimpleNamespace(xyxy=data[:, :4], conf=data[:, 4], cls=data[:, 5])))
        return outputs


def test_sampled_frame_rate_tracks_extraction_interval(make_frames):
    frames = make_frames(4)
    assert _sampled_frame_rate(frames) == 1

    half_second = [frame.__class__(frame.index, frame.timestamp * 0.5, frame.path)
                   for frame in frames]
    assert _sampled_frame_rate(half_second) == 2

    five_seconds = [frame.__class__(frame.index, frame.timestamp * 5, frame.path)
                    for frame in frames]
    assert _sampled_frame_rate(five_seconds) == 1


def test_single_frame_uses_conservative_tracker_rate(make_frames):
    assert _sampled_frame_rate(make_frames(1)) == 1


def test_results_are_structured_and_keep_their_frame(make_frames):
    frames, model = make_frames(5), FakeYolo()
    results = ObjectDetector(model=model, batch_size=2, confidence=0.4, device="cpu").detect(frames)
    assert model.batch_sizes == [2, 2, 1]
    assert model.options["conf"] == 0.4
    assert [r.frame for r in results] == frames
    person, bicycle = results[0].detections
    assert (person.class_name, person.box) == ("person", (1, 2, 30, 40))
    assert person.confidence == pytest.approx(0.9)
    assert bicycle.class_name == "bicycle"


def test_no_objects(make_frames):
    empty = SimpleNamespace(names={}, boxes=SimpleNamespace(
        xyxy=torch.empty(0, 4), conf=torch.empty(0), cls=torch.empty(0)))
    model = SimpleNamespace(predict=lambda images, **_: [empty] * len(images))
    assert ObjectDetector(model=model, device="cpu").detect(make_frames(1))[0].detections == []


def test_batch_is_halved_when_the_gpu_runs_out_of_memory():
    sizes = []

    def run(batch):
        if len(batch) > 2:
            raise torch.cuda.OutOfMemoryError()
        sizes.append(len(batch))
        return list(batch)

    assert run_in_batches(list(range(9)), 8, run) == list(range(9))
    assert max(sizes) == 2
