"""Plain-language audit overview built from stored results (no web or database imports: easy to test)."""
from __future__ import annotations

from collections import defaultdict

from app.diagnosis.plain import AREAS, grade, plain_for

SEV_ORDER = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
SEV_PLAIN = {"CRITICAL": "Urgent", "HIGH": "Important", "MEDIUM": "Worth fixing", "LOW": "Nice to have"}
AGENT_PLAIN = {
    "A1": "the access check (can Google reach your pages)",
    "A2": "the page-content check (titles, headings, images)",
    "A3": "the writing check (thin or copied text)",
    "A4": "the search-words check",
    "A5": "the speed check",
    "A6": "the site-layout check (how pages link together)",
    "A7": "the final summary step",
}


def build_overview(a, issues, recs: dict, execs) -> dict:
    """Pure function over plain objects (easy to test without a database)."""
    crawl = (a.summary or {}).get("crawl", {}) if isinstance(a.summary, dict) else {}

    groups: dict[str, list] = defaultdict(list)
    for i in issues:
        groups[i.code].append(i)

    def group_key(items: list):
        best = max((i.priority.score if i.priority else 0) for i in items)
        return best

    cards = []
    for code, items in groups.items():
        items.sort(key=lambda i: (i.rank if i.rank is not None else 10 ** 6))
        first = items[0]
        p = plain_for(code, first.title, first.why_it_matters)
        urls = sorted({i.url for i in items})
        sev = max((i.severity for i in items), key=lambda s: SEV_ORDER.get(s, 0))
        rec = recs.get(code)
        refs = (first.explanation or {}).get("references") or []
        cards.append({
            "code": code, "area": first.category, "headline": p["headline"], "why": p["why"],
            "effort": p["effort"], "effort_label": p["effort_label"], "who": p["who"], "who_label": p["who_label"],
            "severity": sev, "severity_label": SEV_PLAIN.get(sev, sev),
            "pages_affected": len(urls), "examples": urls[:3], "_urls": urls, "first_issue_id": first.id,
            "technical_title": first.title, "what_we_saw": first.description,
            "what_to_do": (rec.edited_state or rec.proposed_state or rec.reason) if rec else first.fix_hint,
            "has_ready_fix": bool(rec and rec.patch), "recommendation_id": rec.id if rec else None,
            "source": {"title": refs[0]["title"], "url": refs[0]["source_url"], "publisher": refs[0]["publisher"]} if refs else None,
            "_score": group_key(items),
        })
    cards.sort(key=lambda c: (-c["_score"], -SEV_ORDER.get(c["severity"], 0), -c["pages_affected"]))
    for c in cards:
        c.pop("_score")

    failed = {e.agent_code: e for e in execs if e.status == "failed"}
    area_agents = {"technical": "A1", "on_page": "A2", "content": "A3", "keyword": "A4", "performance": "A5", "structural": "A6"}
    areas = []
    for key, meta in AREAS.items():
        cs = [c for c in cards if c["area"] == key]
        unavailable = area_agents[key] in failed
        worst = max((SEV_ORDER.get(c["severity"], 0) for c in cs), default=0)
        status = "unknown" if unavailable else "good" if not cs else "bad" if worst >= 3 else "warn"
        areas.append({"key": key, "label": meta["label"], "icon": meta["icon"], "status": status,
                      "problem_types": len(cs), "pages_affected": len({u for c in cs for u in c["_urls"]}) if cs else 0,
                      "top": cs[0]["headline"] if cs else None})

    notes = []
    for code, e in failed.items():
        notes.append({"tone": "warn", "text": f"We could not finish {AGENT_PLAIN.get(code, code)}, so its results are missing. "
                                              "The rest of the report is still valid."})
    perf = next((e for e in execs if e.agent_code == "A5"), None)
    if perf and perf.status == "completed" and not any(c["area"] == "performance" for c in cards):
        notes.append({"tone": "info", "text": "Speed was not measured. Add a free Google PageSpeed key in Settings to include it."})
    discovered, processed = a.pages_discovered or 0, a.pages_processed or 0
    if discovered > processed > 0:
        notes.append({"tone": "info", "text": f"We checked {processed} of the {discovered} pages we found. "
                                              "Start a new audit with a higher page limit to cover more."})
    unverified = crawl.get("links_unverified") or 0
    if unverified:
        notes.append({"tone": "info", "text": f"{unverified} links could not be verified because your site asked us to slow down. "
                                              "They are not counted as problems."})

    for c in cards:
        c.pop("_urls")
    return {
        "audit": {"id": a.id, "status": a.status, "url": (a.config or {}).get("url"), "finished_at": a.finished_at.isoformat() if a.finished_at else None,
                  "pages_checked": processed, "pages_found": discovered},
        "grade": grade(a.health_score) | {"score": a.health_score},
        "totals": {"problem_types": len(cards), "raw_findings": len(issues),
                   "quick_fixes": sum(1 for c in cards if c["effort"] == "quick"),
                   "you_can_do": sum(1 for c in cards if c["who"] == "you")},
        "fix_first": cards[:5], "all_fixes": cards, "areas": areas, "notes": notes,
        "disclaimer": ("This grade summarises the checks run by this tool. It is not a Google score and does not predict rankings. "
                       "Fixing problems helps search engines and visitors understand your site."),
    }
