"""Embedders. MiniLM is the research embedder; the hashing embedder is an offline lexical baseline."""
from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

EMBEDDING_DIM = 384
_STOP = set("a an the and or of to in on for with is are be as at by it its this that from can may should not no your you we they their".split())


class Embedder(Protocol):
    name: str
    dim: int
    research_grade: bool

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _l2(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _stem(w: str) -> str:
    return re.sub(r"(ing|ed|es|s)$", "", w)


class HashingEmbedder:
    """Deterministic signed feature-hashing (unigrams + bigrams). Needs no download.

    This is a lexical BASELINE, not the research embedder: report results from MiniLM.
    """
    name = "hashing-384"
    dim = EMBEDDING_DIM
    research_grade = False

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * self.dim
            toks = [_stem(w) for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in _STOP]

            def add(feat: str, w: float) -> None:
                h = hashlib.md5(feat.encode()).digest()
                v[int.from_bytes(h[:2], "big") % self.dim] += (1 if h[2] & 1 else -1) * w

            for i, w in enumerate(toks):
                add(w, 1.0)
                if i:
                    add(f"{toks[i - 1]}_{w}", 0.5)
            out.append(_l2(v))
        return out


class MiniLMEmbedder:
    """sentence-transformers/all-MiniLM-L6-v2 (384-d). The model downloads on first use (~90 MB)."""
    name = "sentence-transformers/all-MiniLM-L6-v2"
    dim = EMBEDDING_DIM
    research_grade = True

    def __init__(self) -> None:
        self._model = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # optional dependency
            self._model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        vecs = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [[float(x) for x in v] for v in vecs]


def minilm_available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        return True
    except Exception:
        return False


def create_embedder(kind: str | None = None) -> Embedder:
    """kind: 'minilm' | 'hashing' | None/'auto' (MiniLM when installed, else hashing - labelled as baseline)."""
    kind = (kind or "auto").lower()
    if kind == "hashing":
        return HashingEmbedder()
    if kind == "minilm" or (kind == "auto" and minilm_available()):
        return MiniLMEmbedder()
    return HashingEmbedder()


def to_vector_literal(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
