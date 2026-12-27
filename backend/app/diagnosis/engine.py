"""Finding aggregation: deduplication, relationship detection and prioritization."""
from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Any

from app.agents.base import Finding
from app.crawler.models import CrawlResult
from app.diagnosis.catalog import ISSUES
from app.diagnosis.scoring import DEFAULT_WEIGHTS, page_importance, priority_score, severity_value

# (code_a, code_b, scope, label). scope: same_url | target (a.evidence.target == b.url) | related (b.url in a.related_urls)
RELATION_RULES = [
    ("TITLE_MISSING", "META_DESC_MISSING", "same_url", "Page metadata is incomplete"),
    ("TITLE_MISSING", "H1_MISSING", "same_url", "Page has no primary topic signal"),
    ("BROKEN_INTERNAL_LINK", "HTTP_4XX_PAGE", "target", "Broken link points to an error page"),
    ("BROKEN_INTERNAL_LINK", "HTTP_5XX_PAGE", "target", "Broken link points to a failing page"),
    ("NOINDEX_PAGE", "NOINDEX_IN_SITEMAP", "same_url", "Contradictory indexing signals"),
    ("THIN_CONTENT", "NEAR_DUPLICATE_CONTENT", "same_url", "Low-value page: thin and similar to others"),
    ("THIN_CONTENT", "DUPLICATE_CONTENT", "same_url", "Low-value duplicated page"),
    ("TITLE_DUPLICATE", "KEYWORD_CANNIBALIZATION", "same_url", "Pages compete for the same topic"),
    ("TITLE_DUPLICATE", "NEAR_DUPLICATE_CONTENT", "same_url", "Duplicated page templates"),
    ("NEAR_DUPLICATE_CONTENT", "KEYWORD_CANNIBALIZATION", "same_url", "Overlapping pages target the same term"),
    ("ORPHAN_PAGE", "SITEMAP_INVALID_URL", "same_url", "Page only discoverable via sitemap"),
    ("LOW_INLINKS", "DEEP_PAGE", "same_url", "Weakly linked, deep page"),
    ("ORPHAN_PAGE", "FEW_INTERNAL_LINKS", "same_url", "Isolated page in the link graph"),
    ("LCP_POOR", "LARGE_IMAGE", "same_url", "Heavy images likely slow the main content"),
    ("LCP_POOR", "RENDER_BLOCKING_RESOURCES", "same_url", "Render-blocking resources delay main content"),
    ("PERF_SCORE_POOR", "LARGE_IMAGE", "same_url", "Heavy images contribute to poor performance"),
    ("PERF_SCORE_POOR", "RENDER_BLOCKING_RESOURCES", "same_url", "Blocking resources contribute to poor performance"),
    ("CLS_POOR", "IMG_NO_DIMENSIONS", "same_url", "Images without dimensions can cause layout shift"),
    ("CANONICAL_MISSING", "DUPLICATE_URL_VARIANT", "same_url", "Duplicate URLs without canonicalization"),
    ("STRUCTURED_DATA_MISSING", "OG_TAGS_MISSING", "same_url", "Page lacks machine-readable metadata"),
    ("H1_MISSING", "HEADING_SKIP", "same_url", "Broken heading outline"),
    ("PRIMARY_KEYWORD_NOT_IN_TITLE", "TITLE_CONTENT_MISMATCH", "same_url", "Title does not reflect the page topic"),
]


SITE_WIDE_CODES = {"ROBOTS_TXT_MISSING", "ROBOTS_BLOCKS_ALL", "SITEMAP_MISSING", "HTTPS_NOT_USED", "HTTP_NOT_REDIRECTED"}


def issue_key(code: str, url: str, element_key: str | None) -> str:
    return hashlib.sha1(f"{code}|{url}|{element_key or ''}".encode()).hexdigest()[:20]


def deduplicate(findings: list[Finding]) -> list[Finding]:
    """Merge findings with the same (code, url, element) key. Keeps max confidence, unions evidence/agents."""
    merged: dict[tuple, Finding] = {}
    agents: dict[tuple, set] = defaultdict(set)
    for f in findings:
        k = f.key
        agents[k].add(f.agent)
        if k not in merged:
            merged[k] = f.model_copy(deep=True)
            continue
        cur = merged[k]
        if f.confidence > cur.confidence:
            f2 = f.model_copy(deep=True)
            f2.evidence = {**cur.evidence, **f.evidence}
            f2.related_urls = sorted(set(cur.related_urls) | set(f.related_urls))
            merged[k] = f2
        else:
            cur.evidence = {**f.evidence, **cur.evidence}
            cur.related_urls = sorted(set(cur.related_urls) | set(f.related_urls))
    out = []
    for k, f in merged.items():
        f.evidence["_detected_by"] = sorted(agents[k])
        out.append(f)
    return out


def diagnose(findings: list[Finding], crawl: CrawlResult, *, weights: dict | None = None,
             dedup: bool = True, link_relations: bool = True) -> dict[str, Any]:
    weights = weights or DEFAULT_WEIGHTS
    raw_count = len(findings)
    unique = deduplicate(findings) if dedup else [f.model_copy(deep=True) for f in findings]
    total_pages = max(1, len(crawl.html_pages) or len(crawl.pages))
    pages_per_code: dict[str, set] = defaultdict(set)
    for f in unique:
        pages_per_code[f.code].add(f.url)

    home_urls = {crawl.start_url, crawl.final_start_url}
    issues: list[dict[str, Any]] = []
    for f in unique:
        it = ISSUES[f.code]
        severity = (f.severity or it.severity).upper()
        page = crawl.page_by_url(f.url)
        if f.code not in SITE_WIDE_CODES:
            importance = page_importance(page.depth, len(page.inlinks), f.url in home_urls) if page is not None else 0.8
            n_pages = len(pages_per_code[f.code])
            freq = min(100.0, n_pages / total_pages * 100)
            freq_note = f"{n_pages} of {total_pages} pages"
        else:
            importance = 1.0
            freq = 100.0
            freq_note = "site-wide"
            n_pages = len(pages_per_code[f.code])
        impact = it.impact * importance
        pb = priority_score(severity_value(severity), impact, freq, f.confidence * 100, weights,
                            severity_label=severity, frequency_note=freq_note)
        issues.append({
            "key": issue_key(f.code, f.url, f.element_key),
            "code": f.code, "agent": f.agent, "agents": f.evidence.get("_detected_by", [f.agent]),
            "category": f.category, "title": f.title, "severity": severity, "url": f.url,
            "description": f.description, "evidence": f.evidence, "html_element": f.html_element,
            "confidence": round(f.confidence, 3), "method": f.method, "metric": f.metric,
            "element_key": f.element_key, "related_urls": f.related_urls,
            "frequency_pages": n_pages, "frequency_pct": round(freq, 1), "impact": round(impact, 1),
            "priority": pb.to_dict(), "priority_score": pb.score,
            "why_it_matters": it.why, "fix_hint": it.fix, "verification_method": it.verification,
            "related_issue_keys": [], "relations": [],
        })

    seen_keys: dict[str, int] = {}
    for i in issues:  # keys must be unique even when deduplication is disabled (ablation)
        n = seen_keys.get(i["key"], 0)
        seen_keys[i["key"]] = n + 1
        if n:
            i["key"] = f"{i['key']}-{n}"

    # Relationship detection
    by_url: dict[str, list[dict]] = defaultdict(list)
    for i in issues:
        by_url[i["url"]].append(i)
    relations = []
    for code_a, code_b, scope, label in (RELATION_RULES if link_relations else []):
        for a in (i for i in issues if i["code"] == code_a):
            if scope == "same_url":
                candidates = [b for b in by_url[a["url"]] if b["code"] == code_b]
            elif scope == "target":
                target = a["evidence"].get("target")
                candidates = [b for b in by_url.get(target, []) if b["code"] == code_b]
            else:
                candidates = [b for u in a["related_urls"] for b in by_url.get(u, []) if b["code"] == code_b]
            for b in candidates:
                relations.append({"from": a["key"], "to": b["key"], "label": label})
                a["related_issue_keys"].append(b["key"])
                b["related_issue_keys"].append(a["key"])
                a["relations"].append({"key": b["key"], "label": label, "code": b["code"]})
                b["relations"].append({"key": a["key"], "label": label, "code": a["code"]})

    issues.sort(key=lambda i: i["priority_score"], reverse=True)
    for rank, i in enumerate(issues, start=1):
        i["rank"] = rank
    return {"issues": issues, "relations": relations, "raw_findings": raw_count,
            "deduplicated": raw_count - len(unique), "weights": weights}


def deterministic_explanation(issue: dict) -> dict[str, str]:
    ev = issue["evidence"]
    evidence_bits = []
    if issue.get("html_element"):
        evidence_bits.append(f"Element found: {issue['html_element'][:200]}")
    for k, v in ev.items():
        if k.startswith("_") or k in ("images", "chain", "graph"):
            continue
        if isinstance(v, (str, int, float)) and str(v):
            evidence_bits.append(f"{k.replace('_', ' ')}: {str(v)[:160]}")
        if len(evidence_bits) >= 4:
            break
    evidence_summary = "; ".join(evidence_bits) if evidence_bits else "No additional evidence fields were captured for this finding."
    related = ""
    if issue.get("relations"):
        related = " Related: " + "; ".join(sorted({r["label"] for r in issue["relations"]})) + "."
    return {
        "summary": f"{issue['title']} on {issue['url']}: {issue['description']}",
        "why": issue["why_it_matters"],
        "evidence_summary": evidence_summary,
        "priority_reason": issue["priority"]["reason"],
        "context": related.strip(),
        "source": "rule",
    }
