"""Research evaluation metrics (no fabricated values — computed only from real runs and expert annotations)."""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable

Pair = tuple[str, str]  # (page_url, issue_code)


def prf(tp: int, fp: int, fn: int) -> dict[str, float | None]:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = (2 * p * r / (p + r)) if p is not None and r is not None and (p + r) else (0.0 if p is not None and r is not None else None)
    return {"precision": p, "recall": r, "f1": f, "tp": tp, "fp": fp, "fn": fn}


def classification_report(predicted: Iterable[Pair], truth: Iterable[Pair], *, code_category: dict[str, str],
                          pages: Iterable[str] | None = None, codes: Iterable[str] | None = None) -> dict:
    pred, gold = set(predicted), set(truth)
    tp, fp, fn = len(pred & gold), len(pred - gold), len(gold - pred)
    micro = prf(tp, fp, fn)
    per_code = defaultdict(lambda: [0, 0, 0])
    for _, c in pred & gold:
        per_code[c][0] += 1
    for _, c in pred - gold:
        per_code[c][1] += 1
    for _, c in gold - pred:
        per_code[c][2] += 1
    code_scores = {c: prf(*v) for c, v in per_code.items()}
    f1s = [s["f1"] for s in code_scores.values() if s["f1"] is not None]
    macro = sum(f1s) / len(f1s) if f1s else None

    per_cat = defaultdict(lambda: [0, 0, 0])
    for c, (a, b, d) in per_code.items():
        cat = code_category.get(c, "other")
        per_cat[cat][0] += a
        per_cat[cat][1] += b
        per_cat[cat][2] += d
    category_scores = {cat: prf(*v) for cat, v in per_cat.items()}

    confusion = None
    if pages is not None and codes is not None:
        universe = len(set(pages)) * len(set(codes))
        confusion = {"tp": tp, "fp": fp, "fn": fn, "tn": max(0, universe - tp - fp - fn), "universe": universe}
    return {"micro": micro, "macro_f1": macro, "per_code": code_scores, "per_category": category_scores, "confusion_matrix": confusion}


def dcg(rels: list[float]) -> float:
    return sum((2 ** r - 1) / math.log2(i + 2) for i, r in enumerate(rels))


def ndcg_at_k(ranked: list[Pair], relevance: dict[Pair, float], k: int) -> float | None:
    if not relevance:
        return None
    gains = [relevance.get(p, 0.0) for p in ranked[:k]]
    ideal = sorted(relevance.values(), reverse=True)[:k]
    idcg = dcg(ideal)
    return dcg(gains) / idcg if idcg else None


def precision_at_k(ranked: list[Pair], truth: set[Pair], k: int) -> float | None:
    if not ranked:
        return None
    top = ranked[:k]
    return sum(1 for p in top if p in truth) / len(top)


def evidence_alignment(issues: list[dict]) -> float | None:
    """Share of reported issues that carry concrete evidence (HTML element or evidence fields)."""
    if not issues:
        return None
    ok = 0
    for i in issues:
        ev = {k: v for k, v in (i.get("evidence") or {}).items() if not k.startswith("_") and v not in (None, "", [], {})}
        if i.get("html_element") or ev:
            ok += 1
    return ok / len(issues)


def explanation_completeness(issues: list[dict]) -> float | None:
    """Share of issues whose explanation includes summary, why, evidence and ranking reason."""
    if not issues:
        return None
    fields = ("summary", "why", "evidence_summary", "priority_reason")
    total = 0.0
    for i in issues:
        e = i.get("explanation") or {}
        total += sum(1 for f in fields if str(e.get(f) or "").strip()) / len(fields)
    return total / len(issues)
