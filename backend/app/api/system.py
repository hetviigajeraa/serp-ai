"""Health, settings and research-evaluation endpoints."""
from __future__ import annotations

import asyncio
from collections import Counter, defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import check_connection, get_db
from app.diagnosis.catalog import ISSUES
from app.evaluation.runner import EVAL_VARIANTS, run_evaluation
from app.models.entities import (EvaluationAnnotation, EvaluationDataset, EvaluationItem, EvaluationRun, SEOIssue,
                                 VerificationResult)
from app.orchestrator.graph import LANGGRAPH_AVAILABLE
from app.schemas.requests import AnnotationCreate, DatasetCreate, EvaluationRunCreate, ItemCreate, SettingsUpdate
from app.schemas.serializers import ok
from app.services.gemini import AIService
from app.services.settings_service import effective_settings, public_settings, update_settings

router = APIRouter(prefix="/api", tags=["system"])
_eval_tasks: dict[int, asyncio.Task] = {}


@router.get("/health")
def health(db: Session = Depends(get_db)):
    s = effective_settings(db)
    dbs = check_connection()
    return ok({"status": "ok" if dbs["ok"] else "degraded", "app": s.app_name, "version": s.version, "database": dbs,
               "orchestrator": "langgraph" if LANGGRAPH_AVAILABLE else "builtin",
               "gemini": AIService(s).status() | {"usage": None}, "pagespeed_configured": bool(s.pagespeed_api_key)})


@router.get("/settings")
def get_settings_route(db: Session = Depends(get_db)):
    return ok(public_settings(db))


@router.put("/settings")
def put_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    try:
        update_settings(db, body.values)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return ok(public_settings(db))


@router.post("/settings/test-gemini")
async def test_gemini(db: Session = Depends(get_db)):
    ai = AIService(effective_settings(db))
    if not ai.available:
        return ok({"ok": False, "message": ai.init_error or "No Gemini API key configured."})
    from pydantic import BaseModel

    class Ping(BaseModel):
        ok: bool

    out = await ai.generate_json('Return JSON {"ok": true}.', Ping, retries=0)
    return ok({"ok": bool(out and out.ok), "message": "Gemini responded." if out else f"Gemini request failed: {ai.last_error or 'check key/model'}",
               "model": ai.model})


# ---- research evaluation ---------------------------------------------------------
def _dataset(d: EvaluationDataset) -> dict:
    return {"id": d.id, "name": d.name, "description": d.description, "created_at": d.created_at.isoformat(),
            "items": [{"id": i.id, "url": i.url, "max_pages": i.max_pages, "notes": i.notes,
                       "annotations": [{"id": a.id, "code": a.code, "page_url": a.page_url, "relevance": a.relevance,
                                        "annotator": a.annotator} for a in i.annotations]} for i in d.items],
            "annotation_count": sum(len(i.annotations) for i in d.items)}


def _run(r: EvaluationRun) -> dict:
    return {"id": r.id, "dataset_id": r.dataset_id, "variants": r.variants, "status": r.status, "progress": r.progress,
            "results": r.results, "error": r.error, "created_at": r.created_at.isoformat(),
            "finished_at": r.finished_at.isoformat() if r.finished_at else None}


@router.get("/evaluation/variants")
def variants():
    return ok({"variants": EVAL_VARIANTS, "issue_codes": [{"code": c, "title": i.title, "category": i.category} for c, i in ISSUES.items()]})


@router.get("/evaluation/datasets")
def list_datasets(db: Session = Depends(get_db)):
    return ok([_dataset(d) for d in db.query(EvaluationDataset).order_by(EvaluationDataset.created_at.desc()).all()])


@router.post("/evaluation/datasets", status_code=201)
def create_dataset(body: DatasetCreate, db: Session = Depends(get_db)):
    d = EvaluationDataset(name=body.name, description=body.description)
    db.add(d)
    db.commit()
    return ok(_dataset(d))


@router.delete("/evaluation/datasets/{dataset_id}")
def delete_dataset(dataset_id: int, db: Session = Depends(get_db)):
    d = db.get(EvaluationDataset, dataset_id)
    if d is None:
        raise HTTPException(404, "Dataset not found")
    db.delete(d)
    db.commit()
    return ok({"deleted": dataset_id})


@router.post("/evaluation/datasets/{dataset_id}/items", status_code=201)
def add_item(dataset_id: int, body: ItemCreate, db: Session = Depends(get_db)):
    if db.get(EvaluationDataset, dataset_id) is None:
        raise HTTPException(404, "Dataset not found")
    item = EvaluationItem(dataset_id=dataset_id, url=body.url, max_pages=body.max_pages, notes=body.notes)
    db.add(item)
    db.commit()
    return ok({"id": item.id, "url": item.url})


@router.delete("/evaluation/items/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    item = db.get(EvaluationItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    db.delete(item)
    db.commit()
    return ok({"deleted": item_id})


@router.post("/evaluation/items/{item_id}/annotations", status_code=201)
def add_annotation(item_id: int, body: AnnotationCreate, db: Session = Depends(get_db)):
    item = db.get(EvaluationItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    if body.code not in ISSUES:
        raise HTTPException(422, "Unknown issue code")
    from app.core.security import normalize_url
    a = EvaluationAnnotation(item_id=item_id, code=body.code, page_url=normalize_url(body.page_url), relevance=body.relevance,
                             annotator=body.annotator)
    db.add(a)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "This annotation already exists")
    return ok({"id": a.id})


@router.delete("/evaluation/annotations/{annotation_id}")
def delete_annotation(annotation_id: int, db: Session = Depends(get_db)):
    a = db.get(EvaluationAnnotation, annotation_id)
    if a is None:
        raise HTTPException(404, "Annotation not found")
    db.delete(a)
    db.commit()
    return ok({"deleted": annotation_id})


@router.get("/evaluation/runs")
def list_runs(db: Session = Depends(get_db)):
    return ok([_run(r) for r in db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).all()])


@router.get("/evaluation/runs/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_db)):
    r = db.get(EvaluationRun, run_id)
    if r is None:
        raise HTTPException(404, "Run not found")
    return ok(_run(r))


@router.post("/evaluation/runs", status_code=201)
async def create_run(body: EvaluationRunCreate, db: Session = Depends(get_db)):
    d = db.get(EvaluationDataset, body.dataset_id)
    if d is None:
        raise HTTPException(404, "Dataset not found")
    if not any(i.annotations for i in d.items):
        raise HTTPException(422, "Add expert annotations to at least one dataset item before running an evaluation.")
    r = EvaluationRun(dataset_id=d.id, variants=list(dict.fromkeys(body.variants)), status="queued")
    db.add(r)
    db.commit()
    task = asyncio.create_task(run_evaluation(r.id))
    _eval_tasks[r.id] = task
    task.add_done_callback(lambda _t: _eval_tasks.pop(r.id, None))
    return ok(_run(r))


@router.get("/evaluation/optimization-impact")
def optimization_impact(db: Session = Depends(get_db)):
    """Before/after analysis computed from real verification results."""
    rows = db.query(VerificationResult).join(SEOIssue).all()
    if not rows:
        return ok({"total": 0, "by_status": {}, "by_category": {}})
    latest = {}
    for v in sorted(rows, key=lambda v: v.verified_at):
        latest[v.issue_id] = v
    by_status = Counter(v.status for v in latest.values())
    by_cat = defaultdict(Counter)
    for v in latest.values():
        by_cat[v.issue.category][v.status] += 1
    return ok({"total": len(latest), "by_status": dict(by_status), "by_category": {k: dict(c) for k, c in by_cat.items()},
               "resolution_rate": round(by_status.get("resolved", 0) / len(latest), 4)})
