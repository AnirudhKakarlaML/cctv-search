"""All settings in one place. Each can be overridden by an environment variable."""
import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _env(name, default):
    return field(default_factory=lambda: type(default)(os.environ.get(name, default)))


@dataclass
class Settings:
    data_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("CCTV_DATA_DIR", PROJECT_ROOT / "data"))
    )
    yolo_model: str = _env("CCTV_YOLO_MODEL", "yolo11n.pt")
    detection_confidence: float = _env("CCTV_DETECTION_CONFIDENCE", 0.35)
    detection_batch_size: int = _env("CCTV_DETECTION_BATCH", 16)
    clip_model: str = _env("CCTV_CLIP_MODEL", "ViT-B-32")
    clip_pretrained: str = _env("CCTV_CLIP_PRETRAINED", "laion2b_s34b_b79k")
    match_margin: float = _env("CCTV_MATCH_MARGIN", -0.02)
    embedding_batch_size: int = _env("CCTV_EMBEDDING_BATCH", 32)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "index.db"

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"

    @property
    def frames_dir(self) -> Path:
        return self.data_dir / "frames"

    @property
    def embeddings_dir(self) -> Path:
        return self.data_dir / "embeddings"

    @property
    def temporal_dir(self) -> Path:
        return self.data_dir / "temporal"

    @property
    def clips_dir(self) -> Path:
        return self.data_dir / "clips"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    def create_dirs(self) -> None:
        for path in (self.videos_dir, self.frames_dir, self.embeddings_dir,
                     self.temporal_dir, self.clips_dir, self.models_dir):
            path.mkdir(parents=True, exist_ok=True)
