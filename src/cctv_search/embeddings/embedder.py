"""Part 2: image and text embeddings with OpenCLIP ViT-B-32."""
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np

from ..utils import pick_device, run_in_batches


class ClipEmbedder:
    """Turns images and text into unit-length vectors in the same space.

    Because every vector has length 1, cosine similarity is a plain dot product.
    Pass model, preprocess and tokenizer to inject fakes in tests.
    """

    def __init__(self, model_name: str = "ViT-B-32", pretrained: str = "laion2b_s34b_b79k",
                 batch_size: int = 32, device: str | None = None, cache_dir: Path | None = None,
                 model=None, preprocess=None, tokenizer=None):
        self.batch_size = batch_size
        self.device = device or pick_device()
        if model is None:
            import open_clip
            model, _, preprocess = open_clip.create_model_and_transforms(
                model_name, pretrained=pretrained, device=self.device,
                cache_dir=str(cache_dir) if cache_dir else None)
            tokenizer = open_clip.get_tokenizer(model_name)
            model.eval()
        self.model, self.preprocess, self.tokenizer = model, preprocess, tokenizer

    def embed_images(self, paths: Sequence[Path],
                     on_progress: Callable[[int, int], None] | None = None) -> np.ndarray:
        """Return a float32 array of shape (number of images, dimensions)."""
        if not paths:
            raise ValueError("No images to embed")
        return np.stack(run_in_batches(paths, self.batch_size, self._embed_batch, on_progress))

    def embed_text(self, text: str) -> np.ndarray:
        """Return a float32 vector of shape (dimensions,)."""
        if not text.strip():
            raise ValueError("The search text is empty")
        return self.embed_texts([text.strip()])[0]

    def embed_texts(self, texts: Sequence[str]) -> np.ndarray:
        """Return a float32 array of shape (number of texts, dimensions)."""
        return np.stack(run_in_batches(texts, self.batch_size, self._embed_text_batch))

    def _embed_text_batch(self, texts: Sequence[str]) -> list[np.ndarray]:
        import torch

        with torch.inference_mode():
            tokens = self.tokenizer(list(texts)).to(self.device)
            return list(self._normalize(self.model.encode_text(tokens)))

    def _embed_batch(self, paths: Sequence[Path]) -> list[np.ndarray]:
        import torch
        from PIL import Image

        tensors = []
        for path in paths:
            with Image.open(path) as image:
                tensors.append(self.preprocess(image.convert("RGB")))
        with torch.inference_mode():
            batch = torch.stack(tensors).to(self.device)
            return list(self._normalize(self.model.encode_image(batch)))

    @staticmethod
    def _normalize(features) -> np.ndarray:
        features = features.float()
        features = features / features.norm(dim=-1, keepdim=True).clamp_min(1e-12)
        return features.cpu().numpy().astype(np.float32)
