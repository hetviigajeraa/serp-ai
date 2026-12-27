"""ORM → JSON serializers used by the API (consistent shapes for the frontend)."""
from __future__ import annotations

from typing import Any

from app.models.entities import (AgentExecution, AppliedChange, Audit, CrawledPage, Recommendation, SEOIssue,
                                 VerificationResult, Website)


def _dt(v):
    return v.isoformat() if v else None


def website(w: Website) -> dict:
    return {"id": w.id, "url": w.url, "name": w.name, "root_host": w.root_host, "created_at": _dt(w.created_at)}


def audit(a: Audit, *, full: bool = False) -> dict:
    d = {"id": a.id, "website": website(a.website), "status": a.status, "variant": a.variant, "stage": a.stage,
         "progress": round(a.progress or 0, 1), "pages_discovered": a.pages_discovered, "pages_processed": a.pages_processed,
         "health_score": a.health_score, "total_issues": a.total_issues, "severity_counts": a.severity_counts or {},
         "category_counts": a.category_counts or {}, "engine": a.engine, "error": a.error,
         "created_at": _dt(a.created_at), "started_at": _dt(a.started_at), "finished_at": _dt(a.finished_at),
         "duration_ms": a.duration_ms, "config": {k: v for k, v in (a.config or {}).items() if k not in ("user_agent",)}}
    if full:
        d["summary"] = a.summary or {}
    return d


def execution(e: AgentExecution) -> dict:
    return {"id": e.id, "agent_code": e.agent_code, "agent_name": e.agent_name, "status": e.status,
            "tasks_assigned": e.tasks_assigned, "tasks_completed": e.tasks_completed, "findings_count": e.findings_count,
            "duration_ms": e.duration_ms, "attempts": e.attempts, "error": e.error, "notes": e.notes or [],
            "latest_activity": e.latest_activity, "started_at": _dt(e.started_at), "finished_at": _dt(e.finished_at),
            "metrics": _trim_metrics(e.metrics or {})}


def _trim_metrics(m: dict) -> dict:
    out = {}
    for k, v in m.items():
        if k in ("keywords", "graph", "ai_content"):
            out[k + "_count"] = len(v) if hasattr(v, "__len__") else None
            continue
        out[k] = v
    return out


def page(p: CrawledPage, *, full: bool = False) -> dict:
    d = {"id": p.id, "audit_id": p.audit_id, "url": p.url, "final_url": p.final_url, "status_code": p.status_code,
         "depth": p.depth, "title": p.title, "meta_description": p.meta_description, "h1": p.h1 or [],
         "word_count": p.word_count, "internal_links": p.internal_links_count, "external_links": p.external_links_count,
         "images": p.images_count, "inlinks": p.inlinks_count, "response_ms": p.response_ms, "is_indexable": p.is_indexable,
         "fetch_error": p.fetch_error, "render_note": p.render_note, "issue_count": p.issue_count,
         "max_priority": round(p.max_priority or 0, 1)}
    if full and p.features:
        f = dict(p.features.features or {})
        d["features"] = f
        d["keywords"] = p.features.keywords or {}
    return d


def issue(i: SEOIssue, *, full: bool = False) -> dict:
    p = i.priority
    d = {"id": i.id, "audit_id": i.audit_id, "page_id": i.page_id, "key": i.key, "code": i.code, "agent": i.agent,
         "agents": i.agents or [], "category": i.category, "title": i.title, "severity": i.severity, "url": i.url,
         "description": i.description, "confidence": i.confidence, "method": i.method, "status": i.status, "rank": i.rank,
         "priority_score": p.score if p else None, "frequency_pages": i.frequency_pages, "frequency_pct": i.frequency_pct,
         "metric": i.metric, "created_at": _dt(i.created_at), "updated_at": _dt(i.updated_at)}
    if full:
        d.update({"evidence": i.evidence or {}, "html_element": i.html_element, "related_urls": i.related_urls or [],
                  "impact": i.impact, "why_it_matters": i.why_it_matters, "fix_hint": i.fix_hint,
                  "verification_method": i.verification_method, "explanation": i.explanation or {}, "relations": i.relations or [],
                  "element_key": i.element_key,
                  "priority": {"score": p.score, "severity": p.severity, "impact": p.impact, "frequency": p.frequency,
                               "confidence": p.confidence, "weights": p.weights, "contributions": p.contributions,
                               "reason": p.reason} if p else None})
    return d


def recommendation(r: Recommendation, *, full: bool = True) -> dict:
    d = {"id": r.id, "audit_id": r.audit_id, "issue_id": r.issue_id, "code": r.code, "url": r.url, "title": r.title,
         "original_state": r.original_state, "proposed_state": r.proposed_state, "edited_state": r.edited_state,
         "proposal_type": r.proposal_type, "patch": r.patch, "reason": r.reason, "confidence": r.confidence,
         "approval_required": r.approval_required, "verification_method": r.verification_method, "source": r.source,
         "ai_rationale": r.ai_rationale, "notes": r.notes or [], "status": r.status, "execution_status": r.execution_status,
         "created_at": _dt(r.created_at), "updated_at": _dt(r.updated_at)}
    if full and r.issue is not None:
        i = r.issue
        d["issue"] = {"id": i.id, "title": i.title, "severity": i.severity, "priority_score": i.priority.score if i.priority else None,
                      "category": i.category, "status": i.status, "description": i.description, "evidence": i.evidence or {},
                      "html_element": i.html_element, "why_it_matters": i.why_it_matters, "explanation": i.explanation or {},
                      "confidence": i.confidence, "method": i.method,
                      "priority_reason": i.priority.reason if i.priority else None}
        d["history"] = [{"action": a.action, "previous_value": a.previous_value, "new_value": a.new_value, "comment": a.comment,
                         "actor": a.actor, "created_at": _dt(a.created_at)} for a in sorted(r.approvals, key=lambda x: x.created_at)]
        d["changes"] = [change(c) for c in sorted(r.changes, key=lambda x: x.created_at)]
    return d


def change(c: AppliedChange) -> dict:
    return {"id": c.id, "recommendation_id": c.recommendation_id, "integration": c.integration, "status": c.status,
            "previous_value": (c.previous_value or "")[:5000], "new_value": c.new_value, "details": c.details or {},
            "error": c.error, "created_at": _dt(c.created_at),
            "recommendation_title": c.recommendation.title if c.recommendation else None}


def verification(v: VerificationResult) -> dict:
    return {"id": v.id, "audit_id": v.audit_id, "issue_id": v.issue_id, "recommendation_id": v.recommendation_id,
            "status": v.status, "previous_status": v.previous_status, "previous_evidence": v.previous_evidence,
            "current_evidence": v.current_evidence, "message": v.message, "verified_at": _dt(v.verified_at),
            "issue_title": v.issue.title if v.issue else None, "url": v.issue.url if v.issue else None,
            "code": v.issue.code if v.issue else None}


def ok(data: Any = None, meta: dict | None = None) -> dict:
    return {"success": True, "data": data, "error": None, "meta": meta or {}}
