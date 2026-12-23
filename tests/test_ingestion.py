import pytest

from cctv_search.ingestion import extract_frames


def test_samples_at_the_interval(sample_video, tmp_path):
    info, frames = extract_frames(sample_video, tmp_path / "out", interval=1.0)
    assert [f.index for f in frames] == [0, 10, 20, 30, 40]
    assert [f.timestamp for f in frames] == pytest.approx([0, 1, 2, 3, 4], abs=0.01)
    assert info.duration == pytest.approx(5, abs=0.11)
    assert all(f.path.exists() for f in frames)


def test_large_frames_are_shrunk(sample_video, tmp_path):
    from cctv_search.utils import read_image
    info, frames = extract_frames(sample_video, tmp_path / "out", max_width=32)
    assert read_image(frames[0].path).shape[:2] == (24, 32)
    assert (info.width, info.height) == (64, 48)


def test_a_file_that_is_not_a_video(tmp_path):
    bad = tmp_path / "bad.mp4"
    bad.write_text("not a video")
    with pytest.raises(ValueError):
        extract_frames(bad, tmp_path / "out")
