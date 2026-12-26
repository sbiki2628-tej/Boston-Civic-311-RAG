"""Text to vectors. Swap the model here; the rest of the app does not change."""
import hashlib
import math
import re
from functools import lru_cache

from .config import settings

DIM = 384
MODEL = "BAAI/bge-small-en-v1.5"


@lru_cache
def _model():
    from fastembed import TextEmbedding  # imported late: it is slow to load

    return TextEmbedding(MODEL)


def _hash_embed(text: str) -> list[float]:
    """Word-overlap vectors. Fast and offline, but no real meaning. Tests only."""
    v = [0.0] * DIM
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        v[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIM] += 1
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]


def embed_documents(texts: list[str]) -> list[list[float]]:
    if settings.embedder == "hash":
        return [_hash_embed(t) for t in texts]
    return [v.tolist() for v in _model().embed(texts)]


def embed_query(text: str) -> list[float]:
    if settings.embedder == "hash":
        return _hash_embed(text)
    return next(iter(_model().query_embed(text))).tolist()


def to_pgvector(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"
