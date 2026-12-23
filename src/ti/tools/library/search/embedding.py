"""Meaning vectors: a small multilingual model that runs on this computer (nothing is sent anywhere)."""

from __future__ import annotations

import numpy as np

EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def embed(texts: list[str]) -> np.ndarray:
    from fastembed import TextEmbedding

    model = TextEmbedding(EMBED_MODEL)
    vecs = np.array(list(model.embed(texts, batch_size=64)), dtype=np.float32)
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
