"""Human-in-the-loop optimization and closed-loop verification services."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.crawler.crawler import CrawlConfig, Crawler
from app.models.entities import AppliedChange, Audit, OptimizationApproval, Recommendation, SEOIssue, VerificationResult
from app.optimization.integrations import IntegrationUnavailable, LocalStaticSiteIntegration
from app.optimization.patcher import SUPPORTED_OPERATIONS, build_patch_bundle
from app.recommendations.engine import generate_recommendation, refine_with_ai
from app.services.gemini import AIService
from app.services.pagespeed import PerformanceService
from app.services.settings_service import effective_settings
from app.verification.engine import verify_issue

ISSUE_STATUS_FROM_VERIFICATION = {"resolved": "resolved", "partially_resolved": "partially_resolved",
                                  "unresolved": "unresolved", "verification_failed": None}


class WorkflowError(ValueError):
    pass


def _record(db: Session, rec: Recommendation, action: str, prev: str | None, new: str | None, comment: str | None) -> None:
    db.add(OptimizationApproval(recommendation_id=rec.id, action=action, previous_value=prev, new_value=new, comment=comment))


def approve(db: Session, rec: Recommendation, comment: str | None = None) -> Recommendation:
    if rec.status in ("applied",):
        raise WorkflowError("Recommendation already applied")
    prev = rec.status
    rec.status = "approved"
    _record(db, rec, "approved", prev, "approved", comment)
    if rec.issue and rec.issue.status == "open":
        rec.issue.status = "in_progress"
    db.commit()
    return rec


def reject(db: Session, rec: Recommendation, comment: str | None = None) -> Recommendation:
    if rec.status == "applied":
        raise WorkflowError("Applied recommendations must be rolled back before rejecting")
    prev = rec.status
    rec.status = "rejected"
    _record(db, rec, "rejected", prev, "rejected", comment)
    db.commit()
    return rec


def edit(db: Session, rec: Recommendation, proposed: str, patch_value: str | None, comment: str | None) -> Recommendation:
    if rec.status == "applied":
        raise WorkflowError("Applied recommendations cannot be edited")
    prev = rec.edited_state or rec.proposed_state
    rec.edited_state = proposed
    if patch_value is not None and rec.patch and "value" in rec.patch and isinstance(rec.patch["value"], str):
        rec.patch = {**rec.patch, "value": patch_value}
    rec.status = "pending"
    _record(db, rec, "edited", prev, proposed, comment)
    db.commit()
    return rec


async def regenerate(db: Session, rec: Recommendation) -> Recommendation:
    """Re-create a recommendation from the issue's evidence (used after an unresolved verification)."""
    issue = rec.issue
    audit = db.get(Audit, rec.audit_id)
    settings = effective_settings(db)
    from app.crawler.fetcher import SafeFetcher
    async with SafeFetcher(settings) as fetcher:
        seeds = [issue.url] + (issue.related_urls or [])[:5]
        crawl = await Crawler(fetcher, CrawlConfig(start_url=issue.url, seed_urls=seeds, use_sitemap=False,
                                                   check_links=False, check_https_redirect=False,
                                                   user_agent=settings.user_agent)).crawl()
    crawl.start_url = crawl.final_start_url = audit.config.get("url", crawl.start_url)
    idict = {"key": issue.key, "code": issue.code, "url": issue.url, "evidence": issue.evidence or {}, "confidence": issue.confidence,
             "html_element": issue.html_element, "description": issue.description}
    keywords = {}
    page = next((p for p in audit.pages if p.url == issue.url), None)
    if page and page.features:
        keywords = {issue.url: page.features.keywords or {}}
    new = generate_recommendation(idict, crawl, keywords)
    ai = AIService(settings)
    new = await refine_with_ai(new, idict, crawl, ai, keywords)
    prev = rec.edited_state or rec.proposed_state
    rec.original_state = str(new.get("original_state")) if new.get("original_state") is not None else rec.original_state
    rec.proposed_state = str(new.get("proposed_state"))
    rec.edited_state = None
    rec.patch = new.get("patch")
    rec.source = new.get("source", "rule")
    rec.ai_rationale = new.get("ai_rationale")
    rec.notes = new.get("notes", [])
    rec.status, rec.execution_status = "pending", "not_started"
    _record(db, rec, "regenerated", prev, rec.proposed_state, "Regenerated from current page state")
    db.commit()
    return rec


def _page_html(db: Session, rec: Recommendation) -> str | None:
    audit = db.get(Audit, rec.audit_id)
    page = next((p for p in audit.pages if p.url == rec.url), None)
    return page.html if page else None


def patch_bundle(db: Session, rec: Recommendation) -> dict[str, str]:
    data = {"code": rec.code, "title": rec.title, "url": rec.url, "original_state": rec.original_state,
            "proposed_state": rec.edited_state or rec.proposed_state, "reason": rec.reason,
            "verification_method": rec.verification_method, "patch": rec.patch}
    files = build_patch_bundle(data, _page_html(db, rec))
    if rec.status == "approved":
        db.add(AppliedChange(recommendation_id=rec.id, integration="download", status="downloaded",
                             previous_value=rec.original_state, new_value=rec.edited_state or rec.proposed_state,
                             details={"files": sorted(files)}))
        rec.execution_status = "downloaded"
        db.commit()
    return files


def apply(db: Session, rec: Recommendation) -> AppliedChange:
    if rec.status != "approved":
        raise WorkflowError("Only approved recommendations can be applied (human approval required).")
    if not rec.patch or rec.patch.get("operation") not in SUPPORTED_OPERATIONS:
        raise WorkflowError("This recommendation has no automatically applicable change; download the correction instead.")
    integration = LocalStaticSiteIntegration(effective_settings(db))
    try:
        result = integration.apply(rec.url, rec.patch)
    except IntegrationUnavailable as exc:
        change = AppliedChange(recommendation_id=rec.id, integration=integration.name, status="failed", error=str(exc),
                               new_value=rec.edited_state or rec.proposed_state)
        rec.execution_status = "failed"
        db.add(change)
        db.commit()
        raise WorkflowError(str(exc)) from exc
    change = AppliedChange(recommendation_id=rec.id, integration=integration.name, status="applied",
                           previous_value=result["previous_html"], new_value=rec.edited_state or rec.proposed_state,
                           details={"file": result["file"], "backup": result["backup"], "operation": rec.patch["operation"]})
    rec.status, rec.execution_status = "applied", "applied"
    db.add(change)
    db.commit()
    return change


def rollback(db: Session, change: AppliedChange) -> AppliedChange:
    if change.status != "applied":
        raise WorkflowError("Only applied changes can be rolled back")
    LocalStaticSiteIntegration(effective_settings(db)).rollback(change.details["file"], change.details["backup"])
    change.status = "rolled_back"
    rec = change.recommendation
    rec.status, rec.execution_status = "approved", "rolled_back"
    _record(db, rec, "rolled_back", "applied", "approved", None)
    db.commit()
    return change


def _issue_dict(issue: SEOIssue) -> dict[str, Any]:
    return {"key": issue.key, "code": issue.code, "url": issue.url, "evidence": issue.evidence or {}, "metric": issue.metric,
            "element_key": issue.element_key, "related_urls": issue.related_urls or [], "status": issue.status}


async def verify(db: Session, issue: SEOIssue, fetcher=None) -> VerificationResult:
    settings = effective_settings(db)
    audit = db.get(Audit, issue.audit_id)
    own = fetcher is None
    if own:
        from app.crawler.fetcher import SafeFetcher
        fetcher = SafeFetcher(settings)
    try:
        out = await verify_issue(_issue_dict(issue), fetcher, audit_config=audit.config, ai=AIService(settings),
                                 pagespeed=PerformanceService(settings), user_agent=settings.user_agent)
    finally:
        if own:
            await fetcher.aclose()
    rec = next((r for r in issue.recommendations if r.status in ("approved", "applied")), None)
    v = VerificationResult(audit_id=issue.audit_id, issue_id=issue.id, recommendation_id=rec.id if rec else None,
                           status=out["status"], previous_status=issue.status, previous_evidence=issue.evidence,
                           current_evidence=out.get("current_evidence"), message=out.get("message"))
    new_status = ISSUE_STATUS_FROM_VERIFICATION.get(out["status"])
    if new_status:
        issue.status = new_status
    db.add(v)
    db.commit()
    db.refresh(v)
    return v
