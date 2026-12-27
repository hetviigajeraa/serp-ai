"""Audit, website, page, agent, event-stream and dashboard endpoints."""
from __future__ import annotations

import asyncio
import json
from collections import Counter, defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.agents import agent_catalog
from app.database.session import SessionLocal, get_db
from app.diagnosis.catalog import CATEGORIES, ISSUES
from app.models.entities import (AgentExecution, Audit, AuditLog, CrawledPage, Recommendation, SEOIssue, VerificationResult,
                                 Website)
from app.orchestrator.events import bus
from app.schemas import serializers as S
from app.schemas.requests import AuditCreate, WebsiteCreate
from app.services.audit_service import manager

router = APIRouter(prefix="/api", tags=["audits"])


def _audit_or_404(db: Session, audit_id: int) -> Audit:
    a = db.get(Audit, audit_id)
    if a is None:
        raise HTTPException(404, "Audit not found")
    return a


# ---- websites -----------------------------------------------------------------
@router.get("/websites")
def list_websites(db: Session = Depends(get_db)):
    rows = db.query(Website).order_by(Website.created_at.desc()).all()
    out = []
    for w in rows:
        last = db.query(Audit).filter(Audit.website_id == w.id, Audit.is_evaluation.is_(False)).order_by(Audit.created_at.desc()).first()
        out.append({**S.website(w), "audit_count": len(w.audits), "last_audit": S.audit(last) if last else None})
    return S.ok(out)


@router.post("/websites")
def create_website(body: WebsiteCreate, db: Session = Depends(get_db)):
    from urllib.parse import urlsplit

    from app.core.security import UnsafeURLError, normalize_url
    try:
        url = normalize_url(body.url)
    except UnsafeURLError as exc:
        raise HTTPException(422, str(exc))
    w = db.query(Website).filter_by(url=url).one_or_none()
    if w is None:
        host = urlsplit(url).hostname or ""
        w = Website(url=url, name=body.name or host.removeprefix("www."), root_host=host)
        db.add(w)
        db.commit()
    return S.ok(S.website(w))


@router.delete("/websites/{website_id}")
def delete_website(website_id: int, db: Session = Depends(get_db)):
    w = db.get(Website, website_id)
    if w is None:
        raise HTTPException(404, "Website not found")
    if any(manager.is_running(a.id) for a in w.audits):
        raise HTTPException(409, "An audit for this website is still running")
    db.delete(w)
    db.commit()
    return S.ok({"deleted": website_id})


# ---- audits -------------------------------------------------------------------
@router.post("/audits", status_code=201)
async def create_audit(body: AuditCreate, db: Session = Depends(get_db)):
    audit = manager.create(db, body.model_dump())
    manager.start(audit.id)
    return S.ok(S.audit(audit))


@router.get("/audits")
def list_audits(website_id: int | None = None, status: str | None = None, limit: int = Query(50, le=200), offset: int = 0,
                db: Session = Depends(get_db)):
    q = db.query(Audit).filter(Audit.is_evaluation.is_(False))
    if website_id:
        q = q.filter(Audit.website_id == website_id)
    if status:
        q = q.filter(Audit.status == status)
    total = q.count()
    rows = q.order_by(Audit.created_at.desc()).offset(offset).limit(limit).all()
    return S.ok([S.audit(a) for a in rows], {"total": total, "limit": limit, "offset": offset})


@router.get("/audits/{audit_id}")
def get_audit(audit_id: int, db: Session = Depends(get_db)):
    a = _audit_or_404(db, audit_id)
    data = S.audit(a, full=True)
    data["running"] = manager.is_running(audit_id)
    return S.ok(data)


@router.post("/audits/{audit_id}/cancel")
def cancel_audit(audit_id: int, db: Session = Depends(get_db)):
    a = _audit_or_404(db, audit_id)
    if a.status not in ("queued", "running"):
        raise HTTPException(409, f"Audit is already {a.status}")
    if not manager.cancel(audit_id):
        a.status, a.error = "cancelled", "Cancelled (no active worker)"
        db.commit()
    return S.ok({"cancelling": True})


@router.delete("/audits/{audit_id}")
def delete_audit(audit_id: int, db: Session = Depends(get_db)):
    a = _audit_or_404(db, audit_id)
    if manager.is_running(audit_id):
        raise HTTPException(409, "Cancel the audit before deleting it")
    db.delete(a)
    db.commit()
    return S.ok({"deleted": audit_id})


@router.get("/audits/{audit_id}/events")
async def audit_events(audit_id: int, request: Request):
    with SessionLocal() as db:
        a = db.get(Audit, audit_id)
        if a is None:
            raise HTTPException(404, "Audit not found")
        status = a.status
        snapshot = S.audit(a)

    async def stream():
        yield f"event: snapshot\ndata: {json.dumps(snapshot, default=str)}\n\n"
        if status in ("completed", "failed", "cancelled") and not bus.history(audit_id):
            yield f"event: end\ndata: {json.dumps({'status': status})}\n\n"
            return
        async for ev in bus.subscribe(audit_id):
            if await request.is_disconnected():
                break
            payload = {k: v for k, v in ev.items() if k != "result"}
            yield f"id: {ev.get('id', '')}\nevent: {ev.get('type', 'message')}\ndata: {json.dumps(payload, default=str)}\n\n"
        yield "event: end\ndata: {}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})


@router.get("/audits/{audit_id}/logs")
def audit_logs(audit_id: int, agent: str | None = None, limit: int = Query(300, le=2000), db: Session = Depends(get_db)):
    _audit_or_404(db, audit_id)
    q = db.query(AuditLog).filter(AuditLog.audit_id == audit_id)
    if agent:
        q = q.filter(AuditLog.agent == agent)
    rows = q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return S.ok([{"id": r.id, "type": r.event_type, "agent": r.agent, "level": r.level, "message": r.message,
                  "created_at": r.created_at.isoformat()} for r in reversed(rows)])


@router.get("/audits/{audit_id}/agents")
def audit_agents(audit_id: int, db: Session = Depends(get_db)):
    _audit_or_404(db, audit_id)
    rows = db.query(AgentExecution).filter_by(audit_id=audit_id).order_by(AgentExecution.agent_code).all()
    catalog = {a["code"]: a for a in agent_catalog()}
    return S.ok([{**S.execution(e), "definition": catalog.get(e.agent_code)} for e in rows])


@router.get("/audits/{audit_id}/summary")
def audit_summary(audit_id: int, db: Session = Depends(get_db)):
    a = _audit_or_404(db, audit_id)
    issues = db.query(SEOIssue).filter_by(audit_id=audit_id).all()
    by_cat_sev = defaultdict(lambda: Counter())
    for i in issues:
        by_cat_sev[i.category][i.severity] += 1
    status_counts = Counter(i.status for i in issues)
    method_counts = Counter(i.method for i in issues)
    prev = (db.query(Audit).filter(Audit.website_id == a.website_id, Audit.id != a.id, Audit.status == "completed",
                                   Audit.is_evaluation.is_(False), Audit.created_at < a.created_at)
            .order_by(Audit.created_at.desc()).first())
    history = (db.query(Audit).filter(Audit.website_id == a.website_id, Audit.status == "completed", Audit.is_evaluation.is_(False))
               .order_by(Audit.created_at.asc()).limit(30).all())
    comparison = None
    if prev:
        prev_codes = {(i.code, i.url) for i in prev.issues}
        cur_codes = {(i.code, i.url) for i in issues}
        comparison = {"previous_audit_id": prev.id, "previous_health": prev.health_score, "current_health": a.health_score,
                      "previous_issues": prev.total_issues, "current_issues": a.total_issues,
                      "fixed": len(prev_codes - cur_codes), "new": len(cur_codes - prev_codes),
                      "previous_severity": prev.severity_counts, "previous_finished_at": prev.finished_at.isoformat() if prev.finished_at else None}
    return S.ok({
        "audit": S.audit(a, full=True),
        "category_severity": {c: dict(by_cat_sev[c]) for c in CATEGORIES},
        "status_counts": dict(status_counts), "method_counts": dict(method_counts),
        "priority_buckets": dict(Counter(("80-100" if (i.priority and i.priority.score >= 80) else "60-79" if (i.priority and i.priority.score >= 60)
                                           else "40-59" if (i.priority and i.priority.score >= 40) else "0-39") for i in issues)),
        "comparison": comparison,
        "history": [{"audit_id": h.id, "date": h.finished_at.isoformat() if h.finished_at else None, "health_score": h.health_score,
                     "total_issues": h.total_issues} for h in history],
    })


# ---- pages ---------------------------------------------------------------------
@router.get("/audits/{audit_id}/pages")
def list_pages(audit_id: int, q: str | None = None, status: str | None = None, sort: str = "priority",
               limit: int = Query(100, le=500), offset: int = 0, db: Session = Depends(get_db)):
    _audit_or_404(db, audit_id)
    query = db.query(CrawledPage).filter(CrawledPage.audit_id == audit_id)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(func.lower(CrawledPage.url).like(like) | func.lower(func.coalesce(CrawledPage.title, "")).like(like))
    if status == "ok":
        query = query.filter(CrawledPage.status_code < 300)
    elif status == "redirect":
        query = query.filter(CrawledPage.status_code >= 300, CrawledPage.status_code < 400)
    elif status == "error":
        query = query.filter((CrawledPage.status_code >= 400) | CrawledPage.status_code.is_(None))
    order = {"priority": CrawledPage.max_priority.desc(), "issues": CrawledPage.issue_count.desc(), "depth": CrawledPage.depth.asc(),
             "words": CrawledPage.word_count.asc(), "url": CrawledPage.url.asc()}.get(sort, CrawledPage.max_priority.desc())
    total = query.count()
    rows = query.order_by(order).offset(offset).limit(limit).all()
    return S.ok([S.page(p) for p in rows], {"total": total})


@router.get("/pages/{page_id}")
def get_page(page_id: int, db: Session = Depends(get_db)):
    p = db.get(CrawledPage, page_id)
    if p is None:
        raise HTTPException(404, "Page not found")
    issues = db.query(SEOIssue).filter_by(audit_id=p.audit_id, url=p.url).order_by(SEOIssue.rank).all()
    data = S.page(p, full=True)
    data["issues"] = [S.issue(i) for i in issues]
    return S.ok(data)


# ---- agents & dashboard ---------------------------------------------------------
@router.get("/agents")
def agents():
    return S.ok(agent_catalog())


@router.get("/catalog/issues")
def issue_catalog():
    return S.ok([{"code": c, "agent": i.agent, "category": i.category, "title": i.title, "severity": i.severity,
                  "impact": i.impact, "page_level": i.page_level} for c, i in ISSUES.items()])


@router.get("/agents/activity")
def agents_activity(audit_id: int | None = None, db: Session = Depends(get_db)):
    """Agent stats for one audit (default: most recent) plus totals across all audits."""
    target = db.get(Audit, audit_id) if audit_id else (db.query(Audit).filter(Audit.is_evaluation.is_(False))
                                                        .order_by(Audit.created_at.desc()).first())
    totals = {}
    for code, runs, findings, avg_ms, errors in db.query(
            AgentExecution.agent_code, func.count(AgentExecution.id), func.coalesce(func.sum(AgentExecution.findings_count), 0),
            func.coalesce(func.avg(AgentExecution.duration_ms), 0),
            func.sum(case((AgentExecution.status == "failed", 1), else_=0))
    ).group_by(AgentExecution.agent_code).all():
        totals[code] = {"runs": runs, "findings": int(findings or 0), "avg_duration_ms": round(float(avg_ms or 0)), "failures": int(errors or 0)}
    catalog = agent_catalog()
    current = {}
    if target:
        for e in target.executions:
            current[e.agent_code] = S.execution(e)
    return S.ok({"audit": S.audit(target) if target else None, "running": manager.is_running(target.id) if target else False,
                 "agents": [{**a, "current": current.get(a["code"]), "totals": totals.get(a["code"], {})} for a in catalog]})


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    audits_q = db.query(Audit).filter(Audit.is_evaluation.is_(False))
    completed = audits_q.filter(Audit.status == "completed")
    completed_ids = [a.id for a in completed.with_entities(Audit.id).all()]
    issues_q = db.query(SEOIssue).filter(SEOIssue.audit_id.in_(completed_ids)) if completed_ids else None
    sev = Counter(dict(issues_q.with_entities(SEOIssue.severity, func.count()).group_by(SEOIssue.severity).all())) if issues_q else Counter()
    cat = Counter(dict(issues_q.with_entities(SEOIssue.category, func.count()).group_by(SEOIssue.category).all())) if issues_q else Counter()
    resolved = issues_q.filter(SEOIssue.status == "resolved").count() if issues_q else 0
    avg_health = completed.with_entities(func.avg(Audit.health_score)).scalar()
    pages_total = db.query(func.count(CrawledPage.id)).filter(CrawledPage.audit_id.in_(completed_ids)).scalar() if completed_ids else 0
    recent = audits_q.order_by(Audit.created_at.desc()).limit(8).all()
    health_series = [{"audit_id": a.id, "site": a.website.name, "date": a.finished_at.isoformat() if a.finished_at else None,
                      "health_score": a.health_score} for a in completed.order_by(Audit.finished_at.asc()).limit(40).all()]
    agent_rows = db.query(AgentExecution.agent_code, AgentExecution.status, func.count()).join(Audit).filter(
        Audit.is_evaluation.is_(False)).group_by(AgentExecution.agent_code, AgentExecution.status).all()
    agent_summary = defaultdict(dict)
    for code, status, n in agent_rows:
        agent_summary[code][status] = n
    activity = db.query(AuditLog).filter(AuditLog.event_type.in_(["stage", "agent", "audit_completed", "audit_failed", "audit_cancelled"])) \
        .order_by(AuditLog.created_at.desc()).limit(15).all()
    verifications = db.query(VerificationResult.status, func.count()).group_by(VerificationResult.status).all()
    recs = db.query(Recommendation.status, func.count()).filter(Recommendation.audit_id.in_(completed_ids)).group_by(Recommendation.status).all() if completed_ids else []
    return S.ok({
        "websites_audited": db.query(func.count(func.distinct(Audit.website_id))).filter(Audit.is_evaluation.is_(False), Audit.status == "completed").scalar() or 0,
        "total_audits": audits_q.count(), "completed_audits": len(completed_ids),
        "running_audits": audits_q.filter(Audit.status.in_(["queued", "running"])).count(),
        "pages_crawled": pages_total or 0, "total_issues": sum(sev.values()),
        "critical_issues": sev.get("CRITICAL", 0), "high_issues": sev.get("HIGH", 0),
        "average_health": round(avg_health, 1) if avg_health is not None else None, "issues_resolved": resolved,
        "severity_distribution": {k: sev.get(k, 0) for k in ("CRITICAL", "HIGH", "MEDIUM", "LOW")},
        "category_distribution": {c: cat.get(c, 0) for c in CATEGORIES},
        "recent_audits": [S.audit(a) for a in recent], "health_series": health_series,
        "agent_summary": dict(agent_summary),
        "recent_activity": [{"audit_id": l.audit_id, "type": l.event_type, "agent": l.agent, "message": l.message, "level": l.level,
                             "created_at": l.created_at.isoformat()} for l in activity],
        "verification_counts": dict(verifications), "recommendation_counts": dict(recs),
    })
