"""Plain-language layer: every emitted issue code has plain wording; overview grouping works on simple objects."""
import re
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

from app.diagnosis.overview import build_overview
from app.diagnosis.plain import AREAS, PLAIN, grade, plain_for

AGENTS = Path(__file__).resolve().parents[1] / "app" / "agents"
NOT_CODES = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}


def emitted_codes() -> set[str]:
    found: set[str] = set()
    for f in AGENTS.glob("*.py"):
        found |= set(re.findall(r'"([A-Z][A-Z0-9_]{5,})"', f.read_text()))
    return found - NOT_CODES


def test_every_emitted_code_has_plain_wording():
    missing = sorted(c for c in emitted_codes() if c not in PLAIN)
    assert not missing, f"no plain-language entry for: {missing}"


def test_plain_entries_are_well_formed():
    for code, (headline, why, effort, who) in PLAIN.items():
        assert headline and why, code
        assert effort in {"quick", "moderate", "technical"}, code
        assert who in {"you", "developer"}, code
    assert plain_for("NOPE", "T", "W")["headline"] == "T"


def test_grade_bands():
    assert grade(95)["letter"] == "A"
    assert grade(80)["letter"] == "B"
    assert grade(65)["letter"] == "C"
    assert grade(50)["letter"] == "D"
    assert grade(10)["letter"] == "F"


def _issue(i, code, url, sev="HIGH", score=50, cat="technical"):
    return NS(id=i, code=code, url=url, severity=sev, category=cat, rank=i, title=code, why_it_matters="w",
              description="d", fix_hint="h", explanation={}, priority=NS(score=score))


def test_overview_groups_and_flags_failed_agent():
    a = NS(id=1, status="completed", config={"url": "https://x.test"}, finished_at=datetime.now(timezone.utc),
           pages_discovered=10, pages_processed=5, health_score=72.0, summary={"crawl": {"links_unverified": 3}})
    issues = [_issue(1, "TITLE_MISSING", "https://x.test/a", cat="on_page"),
              _issue(2, "TITLE_MISSING", "https://x.test/b", cat="on_page"),
              _issue(3, "ROBOTS_TXT_MISSING", "https://x.test/", sev="LOW", score=10)]
    execs = [NS(agent_code="A6", status="failed")]
    o = build_overview(a, issues, {}, execs)
    assert o["totals"]["problem_types"] == 2 and o["totals"]["raw_findings"] == 3
    top = o["fix_first"][0]
    assert top["code"] == "TITLE_MISSING" and top["pages_affected"] == 2
    texts = " ".join(n["text"] for n in o["notes"])
    assert "site-layout" in texts and "5 of the 10" in texts and "3 links" in texts
    assert next(x for x in o["areas"] if x["key"] == "structural")["status"] == "unknown"
    assert set(AREAS) == {x["key"] for x in o["areas"]}
