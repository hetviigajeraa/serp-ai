"""Issue, recommendation, optimization, verification and report endpoints."""
from __future__ import annotations

import io
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import AppliedChange, Audit, PriorityScore, Recommendation, SEOIssue, VerificationResult
from app.reporting import csv_export
from app.reporting.pdf import build_pdf
from app.schemas import serializers as S
from app.schemas.requests import IssueUpdate, RecommendationDecision, RecommendationEdit
from app.services import optimization_service as opt

router = APIRouter(prefix="/api", tags=["issues"])


def _get(db: Session, model, id_: int, label: str):
    obj = db.get(model, id_)
    if obj is None:
        raise HTTPException(404, f"{label} not found")
    return obj


# ---- issues ---------------------------------------------------------------------
@router.get("/issues")
def list_issues(audit_id: int, q: str | None = None, category: list[str] = Query(default=[]), severity: list[str] = Query(default=[]),
                status: list[str] = Query(default=[]), method: str | None = None, url: str | None = None,
                sort: str = "priority", limit: int = Query(50, le=500), offset: int = 0, db: Session = Depends(get_db)):
    query = db.query(SEOIssue).outerjoin(PriorityScore).filter(SEOIssue.audit_id == audit_id)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(or_(func.lower(SEOIssue.title).like(like), func.lower(SEOIssue.url).like(like),
                                 func.lower(SEOIssue.description).like(like), func.lower(SEOIssue.code).like(like)))
    if category:
        query = query.filter(SEOIssue.category.in_(category))
    if severity:
        query = query.filter(SEOIssue.severity.in_([s.upper() for s in severity]))
    if status:
        query = query.filter(SEOIssue.status.in_(status))
    if method:
        query = query.filter(SEOIssue.method == method)
    if url:
        query = query.filter(SEOIssue.url == url)
    order = {"priority": PriorityScore.score.desc(), "confidence": SEOIssue.confidence.desc(), "url": SEOIssue.url.asc(),
             "frequency": SEOIssue.frequency_pages.desc(), "recent": SEOIssue.updated_at.desc()}.get(sort, PriorityScore.score.desc())
    total = query.count()
    rows = query.order_by(order, SEOIssue.id).offset(offset).limit(limit).all()
    return S.ok([S.issue(i) for i in rows], {"total": total, "limit": limit, "offset": offset})


@router.get("/issues/{issue_id}")
def get_issue(issue_id: int, db: Session = Depends(get_db)):
    i = _get(db, SEOIssue, issue_id, "Issue")
    data = S.issue(i, full=True)
    data["recommendations"] = [S.recommendation(r, full=False) for r in i.recommendations]
    data["verifications"] = [S.verification(v) for v in sorted(i.verifications, key=lambda v: v.verified_at, reverse=True)]
    keys = {r["key"] for r in data["relations"]}
    related = db.query(SEOIssue).filter(SEOIssue.audit_id == i.audit_id, SEOIssue.key.in_(keys)).all() if keys else []
    data["related_issues"] = [S.issue(r) for r in related]
    return S.ok(data)


@router.patch("/issues/{issue_id}")
def update_issue(issue_id: int, body: IssueUpdate, db: Session = Depends(get_db)):
    i = _get(db, SEOIssue, issue_id, "Issue")
    i.status = body.status
    db.commit()
    return S.ok(S.issue(i))


@router.post("/issues/{issue_id}/verify")
async def verify_issue(issue_id: int, db: Session = Depends(get_db)):
    i = _get(db, SEOIssue, issue_id, "Issue")
    v = await opt.verify(db, i)
    return S.ok(S.verification(v))


@router.post("/audits/{audit_id}/verify")
async def verify_approved(audit_id: int, limit: int = Query(25, le=100), db: Session = Depends(get_db)):
    """Verify every issue whose recommendation was approved/applied (bounded)."""
    _get(db, Audit, audit_id, "Audit")
    issues = (db.query(SEOIssue).join(Recommendation).filter(SEOIssue.audit_id == audit_id,
                                                             Recommendation.status.in_(["approved", "applied"]),
                                                             SEOIssue.status != "resolved").distinct().limit(limit).all())
    out = []
    for i in issues:
        out.append(S.verification(await opt.verify(db, i)))
    return S.ok(out, {"verified": len(out)})


@router.get("/verifications")
def list_verifications(audit_id: int, status: str | None = None, db: Session = Depends(get_db)):
    q = db.query(VerificationResult).filter_by(audit_id=audit_id)
    if status:
        q = q.filter(VerificationResult.status == status)
    return S.ok([S.verification(v) for v in q.order_by(VerificationResult.verified_at.desc()).all()])


# ---- recommendations ----------------------------------------------------------------
@router.get("/recommendations")
def list_recommendations(audit_id: int, status: list[str] = Query(default=[]), patchable: bool | None = None,
                         q: str | None = None, limit: int = Query(50, le=500), offset: int = 0, db: Session = Depends(get_db)):
    query = db.query(Recommendation).join(SEOIssue).outerjoin(PriorityScore).filter(Recommendation.audit_id == audit_id)
    if status:
        query = query.filter(Recommendation.status.in_(status))
    if patchable is True:
        query = query.filter(Recommendation.patch.isnot(None))
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(or_(func.lower(Recommendation.title).like(like), func.lower(Recommendation.url).like(like)))
    total = query.count()
    rows = query.order_by(PriorityScore.score.desc(), Recommendation.id).offset(offset).limit(limit).all()
    return S.ok([S.recommendation(r) for r in rows], {"total": total})


@router.get("/recommendations/{rec_id}")
def get_recommendation(rec_id: int, db: Session = Depends(get_db)):
    return S.ok(S.recommendation(_get(db, Recommendation, rec_id, "Recommendation")))


def _wf(fn, *args):
    try:
        return fn(*args)
    except opt.WorkflowError as exc:
        raise HTTPException(409, str(exc))


@router.post("/recommendations/{rec_id}/approve")
def approve(rec_id: int, body: RecommendationDecision | None = None, db: Session = Depends(get_db)):
    r = _get(db, Recommendation, rec_id, "Recommendation")
    return S.ok(S.recommendation(_wf(opt.approve, db, r, body.comment if body else None)))


@router.post("/recommendations/{rec_id}/reject")
def reject(rec_id: int, body: RecommendationDecision | None = None, db: Session = Depends(get_db)):
    r = _get(db, Recommendation, rec_id, "Recommendation")
    return S.ok(S.recommendation(_wf(opt.reject, db, r, body.comment if body else None)))


@router.put("/recommendations/{rec_id}")
def edit(rec_id: int, body: RecommendationEdit, db: Session = Depends(get_db)):
    r = _get(db, Recommendation, rec_id, "Recommendation")
    return S.ok(S.recommendation(_wf(opt.edit, db, r, body.proposed_state, body.patch_value, body.comment)))


@router.post("/recommendations/{rec_id}/regenerate")
async def regenerate(rec_id: int, db: Session = Depends(get_db)):
    r = _get(db, Recommendation, rec_id, "Recommendation")
    try:
        r = await opt.regenerate(db, r)
    except Exception as exc:
        raise HTTPException(502, f"Could not regenerate: {exc}")
    return S.ok(S.recommendation(r))


@router.post("/recommendations/{rec_id}/apply")
def apply(rec_id: int, db: Session = Depends(get_db)):
    r = _get(db, Recommendation, rec_id, "Recommendation")
    change = _wf(opt.apply, db, r)
    return S.ok(S.change(change))


@router.get("/recommendations/{rec_id}/patch")
def download_patch(rec_id: int, db: Session = Depends(get_db)):
    r = _get(db, Recommendation, rec_id, "Recommendation")
    files = opt.patch_bundle(db, r)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="serp-ai-fix-{r.id}-{r.code.lower()}.zip"'})


@router.get("/optimizations")
def optimizations(audit_id: int, db: Session = Depends(get_db)):
    recs = (db.query(Recommendation).filter(Recommendation.audit_id == audit_id,
                                            Recommendation.status.in_(["approved", "applied", "rejected"]))
            .order_by(Recommendation.updated_at.desc()).all())
    changes = (db.query(AppliedChange).join(Recommendation).filter(Recommendation.audit_id == audit_id)
               .order_by(AppliedChange.created_at.desc()).all())
    from app.optimization.integrations import LocalStaticSiteIntegration
    from app.services.settings_service import effective_settings
    return S.ok({"recommendations": [S.recommendation(r) for r in recs], "changes": [S.change(c) for c in changes],
                 "integration": LocalStaticSiteIntegration(effective_settings(db)).describe()})


@router.post("/changes/{change_id}/rollback")
def rollback(change_id: int, db: Session = Depends(get_db)):
    c = _get(db, AppliedChange, change_id, "Change")
    try:
        return S.ok(S.change(opt.rollback(db, c)))
    except Exception as exc:
        raise HTTPException(409, str(exc))


# ---- reports ------------------------------------------------------------------------
def _report_data(db: Session, audit_id: int):
    a = _get(db, Audit, audit_id, "Audit")
    if a.status != "completed":
        raise HTTPException(409, "Reports are available once the audit has completed")
    issues = (db.query(SEOIssue).outerjoin(PriorityScore).filter(SEOIssue.audit_id == audit_id)
              .order_by(PriorityScore.score.desc()).all())
    issues_full = [S.issue(i, full=True) for i in issues]
    recs = [S.recommendation(r, full=False) for r in a.recommendations]
    vers = [S.verification(v) for v in sorted(a.verifications, key=lambda v: v.verified_at)]
    changes = [S.change(c) for r in a.recommendations for c in r.changes]
    return a, issues_full, recs, vers, changes


@router.get("/reports/{audit_id}/pdf")
def report_pdf(audit_id: int, db: Session = Depends(get_db)):
    a, issues, recs, vers, changes = _report_data(db, audit_id)
    pdf = build_pdf(S.audit(a, full=True), issues, recs, vers, changes)
    name = a.website.root_host.replace(".", "-")
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="serp-ai-report-{name}-{a.id}.pdf"'})


@router.get("/reports/{audit_id}/csv")
def report_csv(audit_id: int, type: str = "issues", db: Session = Depends(get_db)):
    if type not in csv_export.REPORT_TYPES:
        raise HTTPException(422, f"type must be one of {csv_export.REPORT_TYPES}")
    a, issues, recs, vers, _ = _report_data(db, audit_id)
    content = {"issues": lambda: csv_export.issues_csv(issues), "category": lambda: csv_export.category_csv(issues),
               "priority": lambda: csv_export.priority_csv(issues), "recommendations": lambda: csv_export.recommendations_csv(recs),
               "verification": lambda: csv_export.verification_csv(vers)}[type]()
    return Response(content.encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="serp-ai-{type}-{a.id}.csv"'})
