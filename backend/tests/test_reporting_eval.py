"""Report generation and evaluation metrics (no database required)."""
import pytest

from app.evaluation.metrics import classification_report, evidence_alignment, explanation_completeness, ndcg_at_k, precision_at_k
from app.reporting import csv_export
from app.reporting.pdf import build_pdf


def _issue(n, sev="HIGH"):
    return {"id": n, "rank": n, "key": f"k{n}", "code": "TITLE_MISSING", "title": "Missing title tag", "severity": sev,
            "category": "on_page", "url": f"https://example.com/{n}", "description": "No title", "confidence": 0.9,
            "method": "rule", "frequency_pages": 1, "status": "open", "agents": ["A2"], "evidence": {"title_count": 0},
            "html_element": "<title></title>", "priority_score": 70.0, "why_it_matters": "Important.",
            "priority": {"score": 70, "severity": 75, "impact": 80, "frequency": 10, "confidence": 90,
                         "weights": {"severity": .4, "impact": .3, "frequency": .2, "confidence": .1}, "reason": "Priority 70"},
            "explanation": {"summary": "s", "why": "w", "evidence_summary": "e", "priority_reason": "p", "source": "rule"}}


def test_pdf_and_csv():
    audit = {"id": 1, "website": {"name": "Example", "url": "https://example.com/"}, "variant": "full", "health_score": 72.5,
             "total_issues": 2, "severity_counts": {"HIGH": 1, "LOW": 1}, "category_counts": {"on_page": 2},
             "summary": {"crawl": {"pages": 3}, "engine": "langgraph"}, "created_at": "2026-11-19"}
    issues = [_issue(1), _issue(2, "LOW")]
    pdf = build_pdf(audit, issues, [{"issue_id": 1, "status": "approved", "proposed_state": "<title>x</title>"}], [], [])
    assert pdf[:4] == b"%PDF" and len(pdf) > 2000
    assert "Missing title tag" in csv_export.issues_csv(issues)
    assert "on_page,2" in csv_export.category_csv(issues).replace("\r", "")
    assert "Priority 70" in csv_export.priority_csv(issues)


def test_classification_metrics():
    truth = {("a", "X"), ("a", "Y"), ("b", "X")}
    pred = {("a", "X"), ("b", "Y")}
    r = classification_report(pred, truth, code_category={"X": "on_page", "Y": "technical"}, pages=["a", "b"], codes=["X", "Y", "Z"])
    assert r["micro"]["tp"] == 1 and r["micro"]["fp"] == 1 and r["micro"]["fn"] == 2
    assert r["micro"]["precision"] == pytest.approx(0.5) and r["micro"]["recall"] == pytest.approx(1 / 3)
    assert r["confusion_matrix"]["tn"] == 6 - 4
    assert r["macro_f1"] is not None


def test_ranking_metrics():
    rel = {("a", "X"): 3, ("a", "Y"): 1}
    assert ndcg_at_k([("a", "X"), ("a", "Y")], rel, 5) == pytest.approx(1.0)
    assert ndcg_at_k([("a", "Y"), ("a", "X")], rel, 5) < 1.0
    assert precision_at_k([("a", "X"), ("z", "Q")], {("a", "X")}, 2) == 0.5
    assert ndcg_at_k([], {}, 5) is None


def test_explainability_metrics():
    issues = [_issue(1)]
    assert evidence_alignment(issues) == 1.0
    assert explanation_completeness(issues) == 1.0
    assert evidence_alignment([]) is None
