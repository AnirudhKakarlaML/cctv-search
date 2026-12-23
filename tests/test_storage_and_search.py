import numpy as np
import pytest

from cctv_search.models import Detection, FrameDetections
from cctv_search.search import RelevanceCheck, SearchEngine
from cctv_search.search.relevance import named_objects
from cctv_search.storage import Database, VectorStore

PERSON = Detection("person", 0.9, (1.0, 2.0, 3.0, 4.0))
CAR = Detection("car", 0.7, (5.0, 6.0, 7.0, 8.0))


@pytest.fixture
def index(tmp_path, make_frames):
    """Two videos with 2-number embeddings, so the right ranking is easy to see."""
    database, vectors = Database(tmp_path / "index.db", tmp_path), VectorStore(tmp_path / "vec")

    def add(video_id, embeddings, detections):
        frames = [FrameDetections(f, d)
                  for f, d in zip(make_frames(len(embeddings), video_id), detections, strict=True)]
        vectors.save(video_id, np.array(embeddings))
        database.save_video(video_id, f"{video_id}.mp4", tmp_path / f"{video_id}.mp4",
                            3.0, 10.0, 64, 48, frames)

    add("gate", [[1, 0], [0.9, 0.1], [0, 1]], [[PERSON, CAR], [PERSON], []])
    add("lobby", [[0.6, 0.8]], [[CAR]])
    return SearchEngine(database, vectors), add


def test_ranks_by_similarity(index):
    results = index[0].search(np.array([2.0, 0.0]), top_k=3)
    assert [(r.video_id, r.timestamp) for r in results] == [("gate", 0), ("gate", 1), ("lobby", 0)]
    assert [r.rank for r in results] == [1, 2, 3]
    assert results[0].score == pytest.approx(1.0)
    assert results[2].score == pytest.approx(0.6)
    assert results[0].video_name == "gate.mp4"
    assert results[0].detections == [PERSON, CAR]
    assert results[0].frame_path.exists()


def test_filters(index):
    engine, query = index[0], np.array([1.0, 0.0])
    assert {r.video_id for r in engine.search(query, video_ids=["lobby"])} == {"lobby"}
    assert engine.search(query, video_ids=[]) == []
    both = engine.search(query, required_classes=["person", "car"])
    assert [(r.video_id, r.timestamp) for r in both] == [("gate", 0)]


def test_min_gap_skips_the_same_moment(index):
    results = index[0].search(np.array([1.0, 0.0]), min_gap=1.5)
    assert [(r.video_id, r.timestamp) for r in results] == [("gate", 0), ("lobby", 0), ("gate", 2)]


def test_saving_again_replaces_and_deleting_cascades(index):
    engine, add = index
    add("gate", [[1, 0]], [[CAR]])
    assert {v.id: v.frame_count for v in engine.database.list_videos()} == {"gate": 1, "lobby": 1}
    assert engine.database.list_classes() == ["car"]
    engine.database.delete_video("gate")
    assert len(engine.search(np.array([1.0, 0.0]))) == 1


def test_index_survives_a_restart(index, tmp_path):
    reopened = SearchEngine(Database(tmp_path / "index.db", tmp_path), VectorStore(tmp_path / "vec"))
    assert len(reopened.search(np.array([1.0, 0.0]))) == 4


def test_different_model_is_reported(index):
    with pytest.raises(ValueError, match="different embedding model"):
        index[0].search(np.ones(3))


def test_check_drops_frames_that_fit_an_everyday_scene_better(index):
    query, scenes = np.array([1.0, 0.0]), np.array([[0.0, 1.0]])
    found = index[0].search(query, check=RelevanceCheck("a red kite", query, scenes))
    assert [(r.video_id, r.timestamp) for r in found] == [("gate", 0), ("gate", 1)]


def test_detected_object_counts_as_a_match(index):
    # The lobby frame looks more like the scene, but YOLO found a car in it.
    query, scenes = np.array([1.0, 0.0]), np.array([[0.0, 1.0]])
    found = index[0].search(query, check=RelevanceCheck("a car", query, scenes))
    assert [(r.video_id, r.timestamp) for r in found] == [("gate", 0), ("gate", 1), ("lobby", 0)]


def test_gun_search_must_look_like_a_gun():
    frame, sport = np.array([[1.0, 0.0]]), np.array([[0.9, 0.1]])
    gun_scene = np.array([0.0, 1.0])
    for text, expected in [("gun shooting", False), ("football", True)]:
        check = RelevanceCheck(text, np.array([1.0, 0.0]), sport * 0.7, gun_scene=gun_scene)
        assert check.matches(frame, np.array([1.0])).tolist() == [expected]


@pytest.mark.parametrize("text, expected", [
    ("Person walking", {"person"}), ("people with bikes", {"person", "bicycle"}),
    ("a red car", set()), ("gun shooting", set()), ("walking", set())])
def test_named_objects(text, expected):
    assert named_objects(text) == expected
