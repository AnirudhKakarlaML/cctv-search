"""Part 3: cosine similarity search with NumPy."""
from collections.abc import Sequence

import numpy as np

from ..models import SearchResult
from ..storage import Database, VectorStore
from .relevance import RelevanceCheck


class SearchEngine:
    def __init__(self, database: Database, vectors: VectorStore):
        self.database, self.vectors = database, vectors

    def search(self, query: np.ndarray, top_k: int = 12, video_ids: Sequence[str] | None = None,
               required_classes: Sequence[str] = (), min_gap: float = 0.0,
               check: RelevanceCheck | None = None) -> list[SearchResult]:
        """Return the top_k frames most similar to the query embedding, best first.

        video_ids         search only these videos (None means all)
        required_classes  keep only frames where YOLO found every one of these classes
        min_gap           skip a frame within this many seconds of a better result from the
                          same video, so one moment does not fill the whole page
        check             drop frames that do not really show the query. Without it the closest
                          frames are always returned, however poor
        """
        if top_k < 1:
            return []
        query = np.asarray(query, dtype=np.float32).reshape(-1)
        length = np.linalg.norm(query)
        if length == 0:
            raise ValueError("The query embedding is all zeros")
        query = query / length

        candidates = []
        for video in self.database.list_videos():
            if video_ids is not None and video.id not in video_ids:
                continue
            frames = self.database.get_frames(video.id, required_classes)
            if not frames:
                continue
            matrix = self.vectors.load(video.id)
            if matrix.shape[1] != query.shape[0]:
                raise ValueError(
                    f"'{video.name}' was indexed with a different embedding model. "
                    "Remove it and process it again.")
            matrix = matrix[[frame["embedding_row"] for frame in frames]]
            lengths = np.linalg.norm(matrix, axis=1)
            scores = matrix @ query / np.maximum(lengths, 1e-12)
            if check is None:
                keep = np.ones(len(frames), dtype=bool)
            else:
                units = matrix / np.maximum(lengths, 1e-12)[:, None]
                keep = check.matches(units, scores)
                if check.objects:
                    keep |= [check.confirmed_by(self.database.get_detections(frame["id"]))
                             for frame in frames]
            candidates.extend((float(score), video, frame)
                              for score, frame, kept in zip(scores, frames, keep, strict=True)
                              if kept)
        candidates.sort(key=lambda item: item[0], reverse=True)

        results: list[SearchResult] = []
        for score, video, frame in candidates:
            if min_gap and any(r.video_id == video.id
                               and abs(r.timestamp - frame["timestamp"]) < min_gap
                               for r in results):
                continue
            results.append(SearchResult(
                rank=len(results) + 1, score=score, frame_id=frame["id"], video_id=video.id,
                video_name=video.name, video_path=video.path,
                frame_path=self.database.data_dir / frame["path"], timestamp=frame["timestamp"],
                detections=self.database.get_detections(frame["id"])))
            if len(results) == top_k:
                break
        return results
