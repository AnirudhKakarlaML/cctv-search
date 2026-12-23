import io
import threading
import time

import cv2
import numpy as np
import pytest

from cctv_search.clips import make_clip
from cctv_search.config import Settings
from cctv_search.models import Detection, FrameDetections
from cctv_search.pipeline import Pipeline


class FakeDetector:
    fail = False

    def detect(self, frames, on_progress=None):
        if self.fail:
            raise RuntimeError("detector failed")
        return [FrameDetections(f, [Detection("person", 0.8, (0, 0, 9, 9))]) for f in frames]


class FakeEmbedder:
    """Row i points at angle i * 10 degrees; the query points at 20 degrees, so row 2 wins."""

    @staticmethod
    def _vector(degrees):
        return np.array([np.cos(np.radians(degrees)), np.sin(np.radians(degrees))], np.float32)

    def embed_images(self, paths, on_progress=None):
        return np.stack([self._vector(i * 10) for i in range(len(paths))])

    def embed_texts(self, texts):
        return np.stack([self._vector(self._angle(text)) for text in texts])

    @staticmethod
    def _angle(text):
        # "nowhere" points away from every frame; everyday scenes sit closer to them.
        return 150 if "nowhere" in text else 20 if "anything" in text else 80


@pytest.fixture
def pipeline(tmp_path):
    return Pipeline(Settings(data_dir=tmp_path / "data"), FakeDetector(), FakeEmbedder())


def files(pipeline):
    root = pipeline.settings.data_dir
    return sorted(p for p in root.rglob("*") if p.is_file() and p.name != "index.db")


def test_upload_to_search_to_delete(pipeline, sample_video):
    progress = []
    video_id = pipeline.process_video(io.BytesIO(sample_video.read_bytes()), "gate.avi",
                                      on_progress=lambda stage, value: progress.append(value))
    assert progress == sorted(progress) and progress[-1] == 1
    best = pipeline.search("anything", top_k=1)[0]
    assert (best.video_name, round(best.timestamp)) == ("gate.avi", 2)
    pipeline.delete_video(video_id)
    assert pipeline.search("anything") == [] and files(pipeline) == []


def test_search_for_something_absent_finds_nothing(pipeline, sample_video):
    pipeline.process_video(io.BytesIO(sample_video.read_bytes()), "gate.avi")
    assert pipeline.search("nowhere") == []
    assert len(pipeline.search("nowhere", include_weak=True)) == 5
    assert pipeline.search("anything")


def test_same_file_twice_replaces_the_index(pipeline, sample_video):
    data = sample_video.read_bytes()
    pipeline.process_video(io.BytesIO(data), "a.avi", interval=1)
    pipeline.process_video(io.BytesIO(data), "a.avi", interval=2)
    assert [v.frame_count for v in pipeline.database.list_videos()] == [3]
    assert len(list(pipeline.settings.frames_dir.rglob("*.jpg"))) == 3


def test_failure_leaves_nothing_behind(pipeline, sample_video):
    pipeline.detector.fail = True
    with pytest.raises(RuntimeError):
        pipeline.process_video(io.BytesIO(sample_video.read_bytes()), "a.avi")
    assert pipeline.database.list_videos() == [] and files(pipeline) == []


def test_failed_rerun_keeps_the_old_index(pipeline, sample_video):
    data = sample_video.read_bytes()
    pipeline.process_video(io.BytesIO(data), "a.avi")
    pipeline.detector.fail = True
    with pytest.raises(RuntimeError):
        pipeline.process_video(io.BytesIO(data), "a.avi")
    assert pipeline.search("anything", top_k=1)[0].frame_path.exists()


def test_clip(sample_video, tmp_path):
    clip = make_clip(sample_video, tmp_path / "clips", 1.0, 3.0)
    capture = cv2.VideoCapture(str(clip))
    assert capture.get(cv2.CAP_PROP_FRAME_COUNT) == pytest.approx(20, abs=2)
    capture.release()
    assert make_clip(sample_video, tmp_path / "clips", 1.0, 3.0) == clip


def test_an_abandoned_run_does_not_break_a_second_run_of_the_same_video(tmp_path, sample_video):
    """Refreshing the page stops the first run while a second one may already be going."""
    second_started = threading.Event()

    class Embedder(FakeEmbedder):
        def embed_images(self, paths, on_progress=None):
            if threading.current_thread().name == "first":
                second_started.wait(5)
                time.sleep(0.5)  # give the second run time to get as far as it can
                raise RuntimeError("page was refreshed")
            time.sleep(1)
            assert all(path.exists() for path in paths)
            return super().embed_images(paths)

    pipeline = Pipeline(Settings(data_dir=tmp_path / "data"), FakeDetector(), Embedder())
    data, errors = sample_video.read_bytes(), {}

    def run():
        name = threading.current_thread().name
        try:
            pipeline.process_video(io.BytesIO(data), "a.avi",
                                   on_progress=lambda *_: name == "second" and second_started.set())
        except BaseException as error:
            errors[name] = error

    first = threading.Thread(target=run, name="first")
    second = threading.Thread(target=run, name="second")
    first.start()
    time.sleep(0.3)
    second.start()
    first.join(20)
    second.join(20)
    assert list(errors) == ["first"]
    assert pipeline.search("anything", top_k=1)[0].frame_path.exists()



def test_temporal_payload_persists_source_observations_windows_and_activities(
    pipeline, sample_video
):
    from dataclasses import dataclass
    import json

    @dataclass(frozen=True)
    class TrackItem:
        frame_index: int
        timestamp_seconds: float
        track_id: int
        class_name: str
        confidence: float
        bbox: tuple[float, float, float, float]

    class TrackingDetector(FakeDetector):
        def track(self, frames, on_progress=None):
            return tuple(
                TrackItem(
                    frame_index=frame.index,
                    timestamp_seconds=frame.timestamp,
                    track_id=9,
                    class_name="person",
                    confidence=0.9,
                    bbox=(float(i * 10), 0.0, float(i * 10 + 10), 10.0),
                )
                for i, frame in enumerate(frames)
            )

    tracked_pipeline = Pipeline(
        pipeline.settings, TrackingDetector(), FakeEmbedder()
    )
    video_id = tracked_pipeline.process_video(
        io.BytesIO(sample_video.read_bytes()), "tracked.avi", interval=1.0
    )
    payload = json.loads(
        (tracked_pipeline.settings.temporal_dir / f"{video_id}.json").read_text()
    )
    assert payload["schema_version"] == 2
    assert len(payload["observations"]) == 5
    assert payload["observations"][0]["source_pass"] == "coarse"
    assert payload["windows"]
    assert payload["windows"][0]["observation_refs"]
    assert any(item["activity_type"] == "moving" for item in payload["activities"])
    assert payload["activities"][0]["evidence_refs"]


def test_pipeline_prefers_combined_inference(pipeline, sample_video):
    class CombinedDetector:
        def detect_and_track(self, frames, on_progress):
            return FakeDetector().detect(frames, on_progress), ()

    pipeline = Pipeline(pipeline.settings, CombinedDetector(), FakeEmbedder())
    pipeline.process_video(io.BytesIO(sample_video.read_bytes()), "combined.avi")
    assert pipeline.search("anything", top_k=1)[0].video_name == "combined.avi"


@pytest.mark.parametrize("tracked", [False, True])
def test_playback_clip_uses_relative_times_and_optional_ids(
        pipeline, sample_video, monkeypatch, tracked):
    import json
    import sqlite3

    monkeypatch.setenv("CCTV_DATA_DIR", str(pipeline.settings.data_dir))
    import jarvis

    monkeypatch.setattr(jarvis, "settings", pipeline.settings)
    monkeypatch.setattr(jarvis, "db", pipeline.database)
    monkeypatch.setattr(jarvis, "make_clip", lambda *args: sample_video)
    video_id = pipeline.process_video(io.BytesIO(sample_video.read_bytes()), "test.avi", interval=1)
    with sqlite3.connect(pipeline.settings.db_path) as conn:
        conn.execute("DELETE FROM detections WHERE frame_id IN "
                     "(SELECT id FROM frames WHERE video_id=? AND timestamp=3)", (video_id,))
    path = pipeline.settings.temporal_dir / f"{video_id}.json"
    if tracked:
        path.write_text(json.dumps({"observations": [
            dict(frame_index=20, class_name="person", bbox=[0, 0, 9, 9], track_id=7)
        ]}), encoding="utf-8")
    else:
        path.unlink(missing_ok=True)

    clip = jarvis.clip(dict(id=video_id, time=2, before=1, after=2))
    assert (clip["width"], clip["height"], clip["start"]) == (64, 48, 1)
    samples = {frame["time"]: frame["objects"] for frame in clip["frames"]}
    assert samples[2] == []
    assert samples[1][0]["box"] == [0, 0, 9, 9]
    assert samples[1][0].get("track") == (7 if tracked else None)


def test_pdf_export_and_invalid_ranges(pipeline, sample_video, monkeypatch):
    monkeypatch.setenv("CCTV_DATA_DIR", str(pipeline.settings.data_dir))
    import jarvis
    from cctv_search.report import note_lines

    monkeypatch.setattr(jarvis, "settings", pipeline.settings)
    monkeypatch.setattr(jarvis, "db", pipeline.database)
    video_id = pipeline.process_video(io.BytesIO(sample_video.read_bytes()), "test.avi", interval=1)
    params = dict(id=video_id, start=1, moment=2, end=4, notes="W" * 400)
    pdf = jarvis.pdf_report(params)
    assert pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF")
    assert b"/Subtype /Image" in pdf
    assert "".join(note_lines(params["notes"])) == params["notes"]
    assert len(list(note_lines(params["notes"]))) <= 9

    # A short clip between indexed frames still has a valid report.
    empty = jarvis.pdf_report(dict(params, start=1.1, moment=1.2, end=1.3))
    assert empty.startswith(b"%PDF-") and b"/Subtype /Image" not in empty
    for invalid in [dict(id="missing"), dict(start=-1), dict(end=8), dict(moment=0),
                    dict(moment=float("nan")), dict(notes="a"*401)]:
        with pytest.raises(ValueError):
            jarvis.pdf_report({**params, **invalid})


def test_region_edits_update_timeline_and_clip_report(pipeline, sample_video, monkeypatch):
    import json
    monkeypatch.setenv("CCTV_DATA_DIR", str(pipeline.settings.data_dir))
    import jarvis

    monkeypatch.setattr(jarvis, "settings", pipeline.settings)
    monkeypatch.setattr(jarvis, "db", pipeline.database)
    vid = pipeline.process_video(io.BytesIO(sample_video.read_bytes()), "door.avi", interval=1)
    path = pipeline.settings.temporal_dir / f"{vid}.json"
    data = json.loads(path.read_text())
    data["observations"] = [
        dict(frame_index=i*10, timestamp_seconds=i, track_id=1, class_name="person",
             confidence=0.9, bbox=[x-2, 20, x+2, 24])
        for i, x in enumerate([10, 32, 53])
    ]
    path.write_text(json.dumps(data))
    region = dict(name="Door", polygon=[[.4, .1], [.6, .1], [.6, .8], [.4, .8]])
    result = jarvis.save_regions(dict(video_id=vid, regions=[region]))
    assert result["event_counts"] == {"entered": 1, "exited": 1}
    saved = json.loads(path.read_text())
    assert saved["regions"][0]["name"] == "Door"
    assert saved["observations"] == data["observations"]
    with pytest.raises(ValueError):
        jarvis.save_regions(dict(video_id=vid, regions=[dict(name="Invalid", polygon=[])]))
    assert json.loads(path.read_text()) == saved
    params = dict(id=vid, start=0, moment=1, end=1.5)
    assert b"/Count 3" in jarvis.pdf_report(params)
    assert b"/Count 2" in jarvis.pdf_report(dict(params, start=3, moment=3, end=4))
    assert jarvis.save_regions(dict(video_id=vid, regions=[]))["events"] == 0
    assert json.loads(path.read_text())["regions"] == []
