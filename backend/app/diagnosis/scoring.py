"""Explainable priority scoring.

    PS_i = w1*S_i + w2*I_i + w3*F_i + w4*C_i

S = severity, I = estimated impact, F = frequency, C = detection confidence,
all normalized to 0..100. Default weights 0.40 / 0.30 / 0.20 / 0.10 (sum = 1).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from app.diagnosis.catalog import SEVERITY_SCORES

DEFAULT_WEIGHTS = {"severity": 0.40, "impact": 0.30, "frequency": 0.20, "confidence": 0.10}
FACTOR_LABELS = {"severity": "Severity", "impact": "Estimated impact", "frequency": "Frequency", "confidence": "Detection confidence"}


def validate_weights(weights: dict[str, float]) -> dict[str, float]:
    missing = set(DEFAULT_WEIGHTS) - set(weights)
    if missing:
        raise ValueError(f"Missing weights: {sorted(missing)}")
    clean = {k: float(weights[k]) for k in DEFAULT_WEIGHTS}
    for k, v in clean.items():
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"Weight '{k}' must be between 0 and 1")
    if abs(sum(clean.values()) - 1.0) > 1e-6:
        raise ValueError(f"Weights must total 1 (got {sum(clean.values()):.4f})")
    return clean


def _clamp(v: float) -> float:
    return max(0.0, min(100.0, float(v)))


@dataclass
class PriorityBreakdown:
    severity: float
    impact: float
    frequency: float
    confidence: float
    weights: dict
    contributions: dict
    score: float
    reason: str

    def to_dict(self) -> dict:
        return asdict(self)


def priority_score(severity: float, impact: float, frequency: float, confidence: float,
                   weights: dict[str, float] | None = None, *, severity_label: str | None = None,
                   frequency_note: str | None = None) -> PriorityBreakdown:
    w = validate_weights(weights or DEFAULT_WEIGHTS)
    values = {"severity": _clamp(severity), "impact": _clamp(impact), "frequency": _clamp(frequency), "confidence": _clamp(confidence)}
    contributions = {k: round(w[k] * values[k], 2) for k in values}
    score = round(sum(w[k] * values[k] for k in values), 2)
    parts = []
    for k in ("severity", "impact", "frequency", "confidence"):
        detail = f"{w[k]:.2f} × {values[k]:.0f}"
        label = FACTOR_LABELS[k]
        if k == "severity" and severity_label:
            label = f"Severity ({severity_label})"
        if k == "frequency" and frequency_note:
            detail += f", {frequency_note}"
        parts.append(f"{label} adds {contributions[k]:.1f} ({detail})")
    top = max(contributions, key=contributions.get)
    reason = f"Priority {score:.1f}/100. " + "; ".join(parts) + f". The largest driver is {FACTOR_LABELS[top].lower()}."
    return PriorityBreakdown(values["severity"], values["impact"], values["frequency"], values["confidence"], w, contributions, score, reason)


def severity_value(label: str) -> float:
    return SEVERITY_SCORES.get(label.upper(), 50.0)


def page_importance(depth: int | None, inlinks: int, is_home: bool) -> float:
    """Multiplier (0.6-1.0) applied to catalog impact: issues on prominent pages matter more."""
    if is_home:
        return 1.0
    base = {0: 1.0, 1: 0.9, 2: 0.8}.get(depth if depth is not None else 9, 0.7)
    boost = min(0.1, inlinks * 0.01)
    return max(0.6, min(1.0, base + boost))


SEVERITY_PENALTY = {"CRITICAL": 14.0, "HIGH": 7.0, "MEDIUM": 3.0, "LOW": 1.0}


def health_score(issues: list[dict]) -> float:
    """SERP AI health score (internal heuristic, 0-100).

    Each distinct issue type deducts a severity-based penalty scaled by how much
    of the site it affects: penalty * (0.4 + 0.6 * frequency_share).
    """
    by_code: dict[str, dict] = {}
    for i in issues:
        cur = by_code.get(i["code"])
        if cur is None or severity_value(i["severity"]) > severity_value(cur["severity"]):
            by_code[i["code"]] = {"severity": i["severity"], "freq": i.get("frequency_pct", 0)}
        else:
            cur["freq"] = max(cur["freq"], i.get("frequency_pct", 0))
    total = sum(SEVERITY_PENALTY.get(v["severity"], 2.0) * (0.4 + 0.6 * v["freq"] / 100) for v in by_code.values())
    return round(max(0.0, 100.0 - total), 1)
