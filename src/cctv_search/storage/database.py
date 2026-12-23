"""Part 3: SQLite tables for videos, frames and detections."""
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ..models import Detection, FrameDetections

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    path        TEXT NOT NULL,          -- relative to the data folder
    duration    REAL NOT NULL,
    fps         REAL NOT NULL,
    width       INTEGER NOT NULL,
    height      INTEGER NOT NULL,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS frames (
    id            INTEGER PRIMARY KEY,
    video_id      TEXT NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
    frame_index   INTEGER NOT NULL,
    timestamp     REAL NOT NULL,
    path          TEXT NOT NULL,        -- relative to the data folder
    embedding_row INTEGER NOT NULL,     -- row in this video's .npy file
    UNIQUE (video_id, embedding_row)
);
CREATE TABLE IF NOT EXISTS detections (
    id         INTEGER PRIMARY KEY,
    frame_id   INTEGER NOT NULL REFERENCES frames(id) ON DELETE CASCADE,
    class_name TEXT NOT NULL,
    confidence REAL NOT NULL,
    x1 REAL NOT NULL, y1 REAL NOT NULL, x2 REAL NOT NULL, y2 REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_detections_frame ON detections(frame_id);
CREATE INDEX IF NOT EXISTS idx_detections_class ON detections(class_name);
"""


@dataclass(frozen=True)
class VideoRecord:
    id: str
    name: str
    path: Path
    duration: float
    fps: float
    width: int
    height: int
    frame_count: int


class Database:
    def __init__(self, path: Path, data_dir: Path):
        self.path, self.data_dir = Path(path), Path(data_dir)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # One short connection per call: Streamlit runs each user action in its own thread.
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:  # commits, or rolls back on an error
                yield connection
        finally:
            connection.close()

    def _relative(self, path: Path) -> str:
        return Path(path).relative_to(self.data_dir).as_posix()

    def save_video(self, video_id: str, name: str, path: Path, duration: float, fps: float,
                   width: int, height: int, frames: Sequence[FrameDetections]) -> None:
        """Save a video with its frames and detections, replacing any earlier version.

        It is one transaction, so a video is either fully searchable or not there at all.
        frames[i] must match row i of the video's embeddings.
        """
        with self._connect() as connection:
            connection.execute("DELETE FROM videos WHERE id = ?", (video_id,))
            connection.execute(
                "INSERT INTO videos (id, name, path, duration, fps, width, height) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (video_id, name, self._relative(path), duration, fps, width, height))
            for row, item in enumerate(frames):
                frame_id = connection.execute(
                    "INSERT INTO frames (video_id, frame_index, timestamp, path, embedding_row) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (video_id, item.frame.index, item.frame.timestamp,
                     self._relative(item.frame.path), row)).lastrowid
                connection.executemany(
                    "INSERT INTO detections (frame_id, class_name, confidence, x1, y1, x2, y2) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(frame_id, d.class_name, d.confidence, *d.box) for d in item.detections])

    def delete_video(self, video_id: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM videos WHERE id = ?", (video_id,))

    def list_videos(self) -> list[VideoRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT v.*, COUNT(f.id) AS frame_count FROM videos v "
                "LEFT JOIN frames f ON f.video_id = v.id "
                "GROUP BY v.id ORDER BY v.created_at DESC, v.name").fetchall()
        return [VideoRecord(r["id"], r["name"], self.data_dir / r["path"], r["duration"],
                            r["fps"], r["width"], r["height"], r["frame_count"]) for r in rows]

    def list_classes(self) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT class_name FROM detections GROUP BY class_name ORDER BY COUNT(*) DESC")
            return [r["class_name"] for r in rows]

    def get_frames(self, video_id: str, required_classes: Sequence[str] = ()) -> list[sqlite3.Row]:
        """Frames of a video, optionally only those containing every required class."""
        query = "SELECT * FROM frames WHERE video_id = ?"
        values: list = [video_id]
        for class_name in required_classes:
            query += (" AND EXISTS (SELECT 1 FROM detections d "
                      "WHERE d.frame_id = frames.id AND d.class_name = ?)")
            values.append(class_name)
        with self._connect() as connection:
            return connection.execute(query + " ORDER BY embedding_row", values).fetchall()

    def get_detections(self, frame_id: int) -> list[Detection]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM detections WHERE frame_id = ? ORDER BY confidence DESC",
                (frame_id,)).fetchall()
        return [Detection(r["class_name"], r["confidence"], (r["x1"], r["y1"], r["x2"], r["y2"]))
                for r in rows]
