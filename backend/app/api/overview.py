"""Plain-language audit overview endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.diagnosis.overview import build_overview
from app.models.entities import AgentExecution, Audit, Recommendation, SEOIssue
from app.schemas.serializers import ok

router = APIRouter(prefix="/api", tags=["overview"])


@router.get("/audits/{audit_id}/overview")
def overview(audit_id: int, db: Session = Depends(get_db)):
    a = db.get(Audit, audit_id)
    if a is None:
        raise HTTPException(404, "Audit not found")
    issues = db.query(SEOIssue).filter_by(audit_id=audit_id).all()
    recs: dict = {}
    for r in db.query(Recommendation).filter_by(audit_id=audit_id).all():
        recs.setdefault(r.code, r)
    execs = db.query(AgentExecution).filter_by(audit_id=audit_id).all()
    return ok(build_overview(a, issues, recs, execs))
