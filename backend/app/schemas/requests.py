"""Request payload schemas (Pydantic)."""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.core.security import UnsafeURLError, normalize_url


class AuditCreate(BaseModel):
    url: str = Field(..., min_length=3, max_length=2048)
    name: Optional[str] = Field(None, max_length=255)
    max_pages: int = Field(50, ge=1, le=500)
    max_depth: int = Field(3, ge=0, le=10)
    include_patterns: list[str] = Field(default_factory=list, max_length=20)
    exclude_patterns: list[str] = Field(default_factory=list, max_length=20)
    respect_robots: bool = True
    analyze_content: bool = True
    run_performance: bool = True
    ai_enabled: bool = True
    variant: Literal["full", "no_explainability", "no_keyword_content", "no_orchestration", "rule_based"] = "full"

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        try:
            return normalize_url(v)
        except UnsafeURLError as exc:
            raise ValueError(str(exc)) from exc

    @field_validator("include_patterns", "exclude_patterns")
    @classmethod
    def _patterns(cls, v: list[str]) -> list[str]:
        out = []
        for p in v:
            p = p.strip()
            if not p:
                continue
            if len(p) > 200:
                raise ValueError("Pattern too long")
            try:
                re.compile(p)
            except re.error as exc:
                raise ValueError(f"Invalid pattern '{p}': {exc}") from exc
            out.append(p)
        return out


class WebsiteCreate(BaseModel):
    url: str
    name: Optional[str] = None


class IssueUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved", "partially_resolved", "unresolved", "ignored"]


class RecommendationEdit(BaseModel):
    proposed_state: str = Field(..., min_length=1, max_length=20000)
    patch_value: Optional[str] = Field(None, max_length=5000)
    comment: Optional[str] = Field(None, max_length=2000)


class RecommendationDecision(BaseModel):
    comment: Optional[str] = Field(None, max_length=2000)


class SettingsUpdate(BaseModel):
    values: dict


class DatasetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class ItemCreate(BaseModel):
    url: str
    max_pages: int = Field(10, ge=1, le=100)
    notes: Optional[str] = None

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        try:
            return normalize_url(v)
        except UnsafeURLError as exc:
            raise ValueError(str(exc)) from exc


class AnnotationCreate(BaseModel):
    code: str
    page_url: str
    relevance: int = Field(1, ge=1, le=3)
    annotator: str = Field("expert", max_length=120)


class EvaluationRunCreate(BaseModel):
    dataset_id: int
    variants: list[Literal["rule_based", "llm_only", "full", "no_explainability", "no_keyword_content", "no_orchestration"]] = Field(
        default_factory=lambda: ["rule_based", "llm_only", "full"], min_length=1)
