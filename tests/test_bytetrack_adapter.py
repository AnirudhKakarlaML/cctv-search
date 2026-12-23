from pathlib import Path
from types import SimpleNamespace
import pytest
from cctv_search.models import ExtractedFrame
from cctv_search.tracking import ByteTrackAdapter

def frame(i, t):
    return ExtractedFrame(index=i, timestamp=t, path=Path(f"f{i}.jpg"))

def result(ids=(7,), boxes=((1, 2, 11, 22),), classes=(0,), confs=(0.9,)):
    return SimpleNamespace(names={0: "person", 2: "car"}, boxes=SimpleNamespace(id=ids, xyxy=boxes, cls=classes, conf=confs))

def test_adapts_ids_and_frame_metadata():
    out = ByteTrackAdapter().adapt([result(), result((7, 8), ((2,3,12,23),(4,5,14,25)), (0,2), (0.8,0.7))], [frame(10,1.25),frame(20,2.5)])
    assert [(x.frame_index,x.timestamp_seconds,x.track_id,x.class_name) for x in out] == [(10,1.25,7,"person"),(20,2.5,7,"person"),(20,2.5,8,"car")]

def test_empty_frame_is_valid():
    empty=SimpleNamespace(names={0:"person"},boxes=SimpleNamespace(id=None,xyxy=[],cls=[],conf=[]))
    assert ByteTrackAdapter().adapt([empty],[frame(0,0.0)]) == ()

def test_rejects_missing_ids():
    with pytest.raises(ValueError,match="without track IDs"):
        ByteTrackAdapter().adapt([result(ids=None)],[frame(0,0.0)])

def test_rejects_result_frame_count_mismatch():
    with pytest.raises(ValueError,match="same length"):
        ByteTrackAdapter().adapt([],[frame(0,0.0)])

def test_rejects_misaligned_arrays():
    with pytest.raises(ValueError,match="must align"):
        ByteTrackAdapter().adapt([result(ids=(1,2))],[frame(0,0.0)])

def test_rejects_non_integer_id():
    with pytest.raises(ValueError,match="integer-valued"):
        ByteTrackAdapter().adapt([result(ids=(1.5,))],[frame(0,0.0)])

def test_rejects_unknown_class():
    with pytest.raises(ValueError,match="Invalid class"):
        ByteTrackAdapter().adapt([result(classes=(99,))],[frame(0,0.0)])
