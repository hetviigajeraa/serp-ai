"""Knowledge-base (RAG) endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.knowledge.service import get_knowledge
from app.schemas.serializers import ok

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


class EvalRequest(BaseModel):
    k: int = Field(5, ge=1, le=20)
    use_database: bool = False
    embedder: str | None = Field(None, pattern="^(minilm|hashing)$")


@router.get("/status")
def status():
    return ok(get_knowledge().status())


@router.post("/ingest")
def ingest():
    try:
        return ok(get_knowledge().ingest())
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingest failed: {str(e).splitlines()[0][:300]}")


@router.get("/search")
def search(q: str = Query(..., min_length=2, max_length=300), k: int = Query(5, ge=1, le=20)):
    return ok(get_knowledge().search(q, k))


@router.post("/evaluate")
def evaluate(body: EvalRequest):
    try:
        return ok(get_knowledge().evaluate(body.k, body.embedder, body.use_database))
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
