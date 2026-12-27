"""CSV exports built from stored audit data."""
from __future__ import annotations

import csv
import io
import json
from collections import defaultdict

REPORT_TYPES = ("issues", "category", "priority", "recommendations", "verification")


def _csv(rows: list[list]) -> str:
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    return buf.getvalue()


def issues_csv(issues: list[dict]) -> str:
    rows = [["rank", "priority_score", "severity", "category", "code", "title", "url", "description", "confidence",
             "method", "frequency_pages", "status", "detected_by", "evidence"]]
    for i in issues:
        rows.append([i.get("rank"), i.get("priority_score"), i["severity"], i["category"], i["code"], i["title"], i["url"],
                     i["description"], i["confidence"], i["method"], i.get("frequency_pages"), i.get("status"),
                     "|".join(i.get("agents", [])), json.dumps({k: v for k, v in i["evidence"].items() if not k.startswith("_")}, default=str)[:2000]])
    return _csv(rows)


def category_csv(issues: list[dict]) -> str:
    agg = defaultdict(lambda: {"total": 0, "CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "pages": set()})
    for i in issues:
        a = agg[i["category"]]
        a["total"] += 1
        a[i["severity"]] += 1
        a["pages"].add(i["url"])
    rows = [["category", "total", "critical", "high", "medium", "low", "affected_pages"]]
    for cat, a in sorted(agg.items(), key=lambda kv: -kv[1]["total"]):
        rows.append([cat, a["total"], a["CRITICAL"], a["HIGH"], a["MEDIUM"], a["LOW"], len(a["pages"])])
    return _csv(rows)


def priority_csv(issues: list[dict]) -> str:
    rows = [["rank", "title", "url", "severity", "priority_score", "S", "I", "F", "C", "w_S", "w_I", "w_F", "w_C", "reason"]]
    for i in issues:
        p = i.get("priority") or {}
        w = p.get("weights") or {}
        rows.append([i.get("rank"), i["title"], i["url"], i["severity"], p.get("score"), p.get("severity"), p.get("impact"),
                     p.get("frequency"), p.get("confidence"), w.get("severity"), w.get("impact"), w.get("frequency"),
                     w.get("confidence"), p.get("reason")])
    return _csv(rows)


def recommendations_csv(recs: list[dict]) -> str:
    rows = [["id", "code", "url", "title", "status", "execution_status", "source", "confidence", "original_state",
             "proposed_state", "edited_state", "reason", "verification_method"]]
    for r in recs:
        rows.append([r["id"], r["code"], r["url"], r["title"], r["status"], r.get("execution_status"), r["source"], r["confidence"],
                     r.get("original_state"), r.get("proposed_state"), r.get("edited_state"), r["reason"], r["verification_method"]])
    return _csv(rows)


def verification_csv(vers: list[dict]) -> str:
    rows = [["verified_at", "issue", "url", "previous_status", "status", "message", "previous_evidence", "current_evidence"]]
    for v in vers:
        rows.append([v.get("verified_at"), v.get("issue_title"), v.get("url"), v.get("previous_status"), v["status"], v.get("message"),
                     json.dumps(v.get("previous_evidence"), default=str)[:1500], json.dumps(v.get("current_evidence"), default=str)[:1500]])
    return _csv(rows)
