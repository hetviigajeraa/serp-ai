"""Retrieval evaluation: recall@k and MRR against a hand-labelled query set (a doc is a hit if any expected doc is retrieved)."""
from __future__ import annotations

from typing import Callable


def evaluate_retrieval(queries: list[dict], search: Callable[[str, int], list], k: int = 5) -> dict:
    hits = 0
    rr = 0.0
    misses = []
    for q in queries:
        res = search(q["query"], k)
        rank = next((i for i, h in enumerate(res) if h.doc_slug in q["expectedDocs"]), -1)
        if rank >= 0:
            hits += 1
            rr += 1 / (rank + 1)
        else:
            misses.append({"id": q["id"], "query": q["query"], "got": [h.doc_slug for h in res]})
    n = len(queries)
    return {"k": k, "n": n, "recall_at_k": hits / n if n else 0.0, "mrr": rr / n if n else 0.0, "misses": misses}
