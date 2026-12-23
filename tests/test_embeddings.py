import numpy as np
import pytest
import torch

from cctv_search.embeddings import ClipEmbedder


class FakeClip:
    def __init__(self):
        self.batch_sizes = []

    def encode_image(self, batch):
        self.batch_sizes.append(len(batch))
        return batch.flatten(1)[:, :512] * 7 + 1

    def encode_text(self, tokens):
        return torch.full((len(tokens), 512), 3.0)


@pytest.fixture
def embedder():
    return ClipEmbedder(
        model=FakeClip(), batch_size=2, device="cpu",
        preprocess=lambda image: torch.from_numpy(np.array(image)).permute(2, 0, 1).float(),
        tokenizer=lambda texts: torch.zeros(len(texts), 77, dtype=torch.long))


def test_images(embedder, make_frames):
    vectors = embedder.embed_images([f.path for f in make_frames(5)])
    assert vectors.shape == (5, 512)
    assert vectors.dtype == np.float32
    assert np.linalg.norm(vectors, axis=1) == pytest.approx(np.ones(5), abs=1e-5)
    assert embedder.model.batch_sizes == [2, 2, 1]


def test_text(embedder):
    vector = embedder.embed_text("a red car")
    assert vector.shape == (512,)
    assert np.linalg.norm(vector) == pytest.approx(1, abs=1e-5)


def test_many_texts(embedder):
    assert embedder.embed_texts(["a", "b", "c"]).shape == (3, 512)


def test_empty_text(embedder):
    with pytest.raises(ValueError):
        embedder.embed_text("   ")


def test_uses_cuda_when_available(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    assert ClipEmbedder(model=FakeClip()).device == "cuda"
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    assert ClipEmbedder(model=FakeClip()).device == "cpu"
