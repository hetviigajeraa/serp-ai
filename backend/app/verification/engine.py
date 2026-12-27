"""Closed-loop verification: re-crawl → re-extract → re-detect → compare."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.agents import AGENT_BY_CODE
from app.agents.base import AgentContext
from app.crawler.crawler import CrawlConfig, Crawler
from app.diagnosis.catalog import ISSUES

AI_ONLY_CODES = {"CONTENT_GAP", "INTENT_MISALIGNMENT"}


def _matches(issue: dict, finding) -> bool:
    if finding.code != issue["code"]:
        return False
    if finding.url != issue["url"]:
        return False
    if issue.get("element_key") and (finding.element_key or "") != issue["element_key"]:
        return False
    return True


async def verify_issue(issue: dict, fetcher, *, audit_config: dict | None = None, ai=None, pagespeed=None,
                       user_agent: str = "SERP-AI-Bot/1.0") -> dict[str, Any]:
    code = issue["code"]
    it = ISSUES[code]
    now = datetime.now(timezone.utc).isoformat()
    base = {"issue_key": issue["key"], "code": code, "url": issue["url"], "verified_at": now,
            "previous_status": issue.get("status", "open"), "previous_evidence": issue.get("evidence")}
    if code in AI_ONLY_CODES and not (ai and getattr(ai, "available", False)):
        return {**base, "status": "verification_failed", "current_evidence": None,
                "message": "This AI-assisted finding can only be re-checked when Gemini is configured."}

    cfg = audit_config or {}
    if it.page_level:
        seeds = [issue["url"]] + [u for u in issue.get("related_urls", []) if u != issue["url"]][:10]
        crawl_cfg = CrawlConfig(start_url=issue["url"], seed_urls=seeds, check_links=code in ("BROKEN_INTERNAL_LINK", "BROKEN_EXTERNAL_LINK", "CANONICAL_BROKEN"),
                                use_sitemap=False, check_https_redirect=False, user_agent=user_agent, rate_limit=0.2)
        options = {"verification": True}
    else:
        crawl_cfg = CrawlConfig(start_url=cfg.get("url") or issue["url"], max_pages=cfg.get("max_pages", 50),
                                max_depth=cfg.get("max_depth", 3), include_patterns=cfg.get("include_patterns", []),
                                exclude_patterns=cfg.get("exclude_patterns", []), respect_robots=cfg.get("respect_robots", True),
                                user_agent=user_agent)
        options = {"verification": False}
    try:
        crawl = await Crawler(fetcher, crawl_cfg).crawl()
    except Exception as exc:
        return {**base, "status": "verification_failed", "current_evidence": None, "message": f"Re-crawl failed: {exc}"}
    page = crawl.page_by_url(issue["url"])
    if it.page_level and (page is None or (page.fetch_error and code not in ("REDIRECT_LOOP",))):
        return {**base, "status": "verification_failed", "current_evidence": {"fetch_error": page.fetch_error if page else "not fetched"},
                "message": "The affected page could not be fetched again."}

    agent = AGENT_BY_CODE[it.agent]()
    ctx = AgentContext(crawl=crawl, ai=ai if code in AI_ONLY_CODES else None,
                       pagespeed=pagespeed if it.agent == "A5" else None, fetcher=fetcher,
                       options={**options, "ai_enabled": code in AI_ONLY_CODES, "run_performance": True,
                                "performance_max_pages": 1, "ai_content_pages": 1})
    result = await agent.run(ctx)
    if result.status == "failed":
        return {**base, "status": "verification_failed", "current_evidence": {"agent_error": result.error},
                "message": f"Detector failed during verification: {result.error}"}
    matches = [f for f in result.findings if _matches(issue, f)]
    current_snapshot = {}
    if page is not None:
        current_snapshot = {"status_code": page.status_code, "title": page.title, "meta_description": page.meta_description,
                            "h1": page.h1[:3], "canonical": page.canonical, "word_count": page.word_count,
                            "images_without_alt": sum(1 for i in page.images if not i["has_alt_attr"])}
    if not matches:
        return {**base, "status": "resolved", "current_evidence": {"page": current_snapshot, "finding": None},
                "message": f"The {it.title.lower()} issue was not detected on re-check."}
    f = matches[0]
    old_metric, new_metric = issue.get("metric"), f.metric
    if old_metric is not None and new_metric is not None and code not in ("TITLE_TOO_LONG", "TITLE_TOO_SHORT", "META_DESC_LENGTH") \
            and new_metric < old_metric:
        status, message = "partially_resolved", f"Improved from {old_metric:g} to {new_metric:g}, but the issue is still present."
    else:
        status, message = "unresolved", "The issue is still detected after re-crawling."
    return {**base, "status": status, "message": message,
            "current_evidence": {"page": current_snapshot, "finding": f.model_dump()}}
