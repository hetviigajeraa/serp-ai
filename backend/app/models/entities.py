"""SQLAlchemy ORM models for SERP AI."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetimes on every database. SQLite drops tzinfo, which made the browser read
    UTC timestamps as local time (a 5h30m error in India); this restores the UTC marker on load."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)


class AppSession(Base, TimestampMixin):
    """Local application session / user (single-tenant local deployment)."""
    __tablename__ = "app_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), default="Local user")
    email: Mapped[Optional[str]] = mapped_column(String(255))


class Website(Base, TimestampMixin):
    __tablename__ = "websites"
    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(2048), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    root_host: Mapped[str] = mapped_column(String(255), index=True)
    audits: Mapped[list["Audit"]] = relationship(back_populates="website", cascade="all, delete-orphan")


class Audit(Base, TimestampMixin):
    __tablename__ = "audits"
    id: Mapped[int] = mapped_column(primary_key=True)
    website_id: Mapped[int] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    variant: Mapped[str] = mapped_column(String(40), default="full")
    config: Mapped[dict] = mapped_column(JSONType, default=dict)
    stage: Mapped[str] = mapped_column(String(40), default="queued")
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    pages_discovered: Mapped[int] = mapped_column(Integer, default=0)
    pages_processed: Mapped[int] = mapped_column(Integer, default=0)
    health_score: Mapped[Optional[float]] = mapped_column(Float)
    total_issues: Mapped[int] = mapped_column(Integer, default=0)
    severity_counts: Mapped[dict] = mapped_column(JSONType, default=dict)
    category_counts: Mapped[dict] = mapped_column(JSONType, default=dict)
    summary: Mapped[dict] = mapped_column(JSONType, default=dict)
    engine: Mapped[Optional[str]] = mapped_column(String(20))
    error: Mapped[Optional[str]] = mapped_column(Text)
    started_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime())
    finished_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime())
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    is_evaluation: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    website: Mapped[Website] = relationship(back_populates="audits")
    pages: Mapped[list["CrawledPage"]] = relationship(back_populates="audit", cascade="all, delete-orphan")
    executions: Mapped[list["AgentExecution"]] = relationship(back_populates="audit", cascade="all, delete-orphan")
    issues: Mapped[list["SEOIssue"]] = relationship(back_populates="audit", cascade="all, delete-orphan")
    recommendations: Mapped[list["Recommendation"]] = relationship(back_populates="audit", cascade="all, delete-orphan")
    logs: Mapped[list["AuditLog"]] = relationship(back_populates="audit", cascade="all, delete-orphan")
    findings: Mapped[list["AgentFinding"]] = relationship(back_populates="audit", cascade="all, delete-orphan")
    verifications: Mapped[list["VerificationResult"]] = relationship(back_populates="audit", cascade="all, delete-orphan")


class CrawledPage(Base):
    __tablename__ = "crawled_pages"
    __table_args__ = (UniqueConstraint("audit_id", "url", name="uq_page_audit_url"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    final_url: Mapped[str] = mapped_column(String(2048))
    status_code: Mapped[Optional[int]] = mapped_column(Integer)
    depth: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[Optional[str]] = mapped_column(Text)
    meta_description: Mapped[Optional[str]] = mapped_column(Text)
    h1: Mapped[list] = mapped_column(JSONType, default=list)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    internal_links_count: Mapped[int] = mapped_column(Integer, default=0)
    external_links_count: Mapped[int] = mapped_column(Integer, default=0)
    images_count: Mapped[int] = mapped_column(Integer, default=0)
    inlinks_count: Mapped[int] = mapped_column(Integer, default=0)
    response_ms: Mapped[int] = mapped_column(Integer, default=0)
    content_type: Mapped[Optional[str]] = mapped_column(String(120))
    is_indexable: Mapped[bool] = mapped_column(Boolean, default=False)
    fetch_error: Mapped[Optional[str]] = mapped_column(Text)
    render_note: Mapped[Optional[str]] = mapped_column(Text)
    issue_count: Mapped[int] = mapped_column(Integer, default=0)
    max_priority: Mapped[float] = mapped_column(Float, default=0.0)
    html: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    audit: Mapped[Audit] = relationship(back_populates="pages")
    features: Mapped[Optional["PageFeatures"]] = relationship(back_populates="page", cascade="all, delete-orphan", uselist=False)


class PageFeatures(Base):
    __tablename__ = "page_features"
    id: Mapped[int] = mapped_column(primary_key=True)
    page_id: Mapped[int] = mapped_column(ForeignKey("crawled_pages.id", ondelete="CASCADE"), unique=True)
    features: Mapped[dict] = mapped_column(JSONType, default=dict)
    keywords: Mapped[dict] = mapped_column(JSONType, default=dict)
    page: Mapped[CrawledPage] = relationship(back_populates="features")


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    __table_args__ = (Index("ix_exec_audit_agent", "audit_id", "agent_code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"))
    agent_code: Mapped[str] = mapped_column(String(4))
    agent_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    tasks_assigned: Mapped[int] = mapped_column(Integer, default=0)
    tasks_completed: Mapped[int] = mapped_column(Integer, default=0)
    findings_count: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text)
    notes: Mapped[list] = mapped_column(JSONType, default=list)
    metrics: Mapped[dict] = mapped_column(JSONType, default=dict)
    latest_activity: Mapped[Optional[str]] = mapped_column(Text)
    started_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime())
    finished_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime())
    audit: Mapped[Audit] = relationship(back_populates="executions")


class AgentFinding(Base):
    __tablename__ = "agent_findings"
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    execution_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agent_executions.id", ondelete="SET NULL"))
    agent_code: Mapped[str] = mapped_column(String(4))
    code: Mapped[str] = mapped_column(String(60), index=True)
    url: Mapped[str] = mapped_column(String(2048))
    category: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSONType, default=dict)
    confidence: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(12))
    metric: Mapped[Optional[float]] = mapped_column(Float)
    element_key: Mapped[Optional[str]] = mapped_column(Text)
    audit: Mapped[Audit] = relationship(back_populates="findings")


class SEOIssue(Base, TimestampMixin):
    __tablename__ = "seo_issues"
    __table_args__ = (UniqueConstraint("audit_id", "key", name="uq_issue_audit_key"),
                      Index("ix_issue_filters", "audit_id", "severity", "category", "status"))
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    page_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crawled_pages.id", ondelete="SET NULL"))
    key: Mapped[str] = mapped_column(String(40))
    code: Mapped[str] = mapped_column(String(60), index=True)
    agent: Mapped[str] = mapped_column(String(4))
    agents: Mapped[list] = mapped_column(JSONType, default=list)
    category: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(255))
    severity: Mapped[str] = mapped_column(String(10))
    url: Mapped[str] = mapped_column(String(2048))
    description: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSONType, default=dict)
    html_element: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(12))
    metric: Mapped[Optional[float]] = mapped_column(Float)
    element_key: Mapped[Optional[str]] = mapped_column(Text)
    related_urls: Mapped[list] = mapped_column(JSONType, default=list)
    frequency_pages: Mapped[int] = mapped_column(Integer, default=1)
    frequency_pct: Mapped[float] = mapped_column(Float, default=0)
    impact: Mapped[float] = mapped_column(Float, default=0)
    why_it_matters: Mapped[str] = mapped_column(Text)
    fix_hint: Mapped[str] = mapped_column(Text)
    verification_method: Mapped[str] = mapped_column(Text)
    explanation: Mapped[dict] = mapped_column(JSONType, default=dict)
    relations: Mapped[list] = mapped_column(JSONType, default=list)
    rank: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="open", index=True)

    audit: Mapped[Audit] = relationship(back_populates="issues")
    priority: Mapped[Optional["PriorityScore"]] = relationship(back_populates="issue", cascade="all, delete-orphan", uselist=False)
    recommendations: Mapped[list["Recommendation"]] = relationship(back_populates="issue", cascade="all, delete-orphan")
    verifications: Mapped[list["VerificationResult"]] = relationship(back_populates="issue", cascade="all, delete-orphan")


class PriorityScore(Base):
    __tablename__ = "priority_scores"
    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("seo_issues.id", ondelete="CASCADE"), unique=True)
    score: Mapped[float] = mapped_column(Float, index=True)
    severity: Mapped[float] = mapped_column(Float)
    impact: Mapped[float] = mapped_column(Float)
    frequency: Mapped[float] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    weights: Mapped[dict] = mapped_column(JSONType, default=dict)
    contributions: Mapped[dict] = mapped_column(JSONType, default=dict)
    reason: Mapped[str] = mapped_column(Text)
    issue: Mapped[SEOIssue] = relationship(back_populates="priority")


class Recommendation(Base, TimestampMixin):
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("seo_issues.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(60))
    url: Mapped[str] = mapped_column(String(2048))
    title: Mapped[str] = mapped_column(String(255))
    original_state: Mapped[Optional[str]] = mapped_column(Text)
    proposed_state: Mapped[Optional[str]] = mapped_column(Text)
    edited_state: Mapped[Optional[str]] = mapped_column(Text)
    proposal_type: Mapped[str] = mapped_column(String(20), default="guidance")
    patch: Mapped[Optional[dict]] = mapped_column(JSONType)
    reason: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=True)
    verification_method: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(10), default="rule")
    ai_rationale: Mapped[Optional[str]] = mapped_column(Text)
    notes: Mapped[list] = mapped_column(JSONType, default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    execution_status: Mapped[str] = mapped_column(String(20), default="not_started")

    audit: Mapped[Audit] = relationship(back_populates="recommendations")
    issue: Mapped[SEOIssue] = relationship(back_populates="recommendations")
    approvals: Mapped[list["OptimizationApproval"]] = relationship(back_populates="recommendation", cascade="all, delete-orphan")
    changes: Mapped[list["AppliedChange"]] = relationship(back_populates="recommendation", cascade="all, delete-orphan")


class OptimizationApproval(Base):
    __tablename__ = "optimization_approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("recommendations.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(20))
    previous_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)
    actor: Mapped[str] = mapped_column(String(120), default="local user")
    comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    recommendation: Mapped[Recommendation] = relationship(back_populates="approvals")


class AppliedChange(Base):
    __tablename__ = "applied_changes"
    id: Mapped[int] = mapped_column(primary_key=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("recommendations.id", ondelete="CASCADE"), index=True)
    integration: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20))
    previous_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSONType, default=dict)
    error: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    recommendation: Mapped[Recommendation] = relationship(back_populates="changes")


class VerificationResult(Base):
    __tablename__ = "verification_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("seo_issues.id", ondelete="CASCADE"), index=True)
    recommendation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("recommendations.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(24))
    previous_status: Mapped[Optional[str]] = mapped_column(String(24))
    previous_evidence: Mapped[Optional[dict]] = mapped_column(JSONType)
    current_evidence: Mapped[Optional[dict]] = mapped_column(JSONType)
    message: Mapped[Optional[str]] = mapped_column(Text)
    verified_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    audit: Mapped[Audit] = relationship(back_populates="verifications")
    issue: Mapped[SEOIssue] = relationship(back_populates="verifications")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[Optional[int]] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(30))
    agent: Mapped[Optional[str]] = mapped_column(String(4))
    level: Mapped[str] = mapped_column(String(10), default="info")
    message: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    audit: Mapped[Optional[Audit]] = relationship(back_populates="logs")


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONType)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)


class EvaluationDataset(Base, TimestampMixin):
    __tablename__ = "evaluation_datasets"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text)
    items: Mapped[list["EvaluationItem"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    runs: Mapped[list["EvaluationRun"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class EvaluationItem(Base):
    __tablename__ = "evaluation_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("evaluation_datasets.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(2048))
    max_pages: Mapped[int] = mapped_column(Integer, default=10)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    dataset: Mapped[EvaluationDataset] = relationship(back_populates="items")
    annotations: Mapped[list["EvaluationAnnotation"]] = relationship(back_populates="item", cascade="all, delete-orphan")


class EvaluationAnnotation(Base):
    """Expert ground truth: issue code present on a page, with graded relevance (1-3) for ranking metrics."""
    __tablename__ = "evaluation_annotations"
    __table_args__ = (UniqueConstraint("item_id", "code", "page_url", name="uq_annotation"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("evaluation_items.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(60))
    page_url: Mapped[str] = mapped_column(String(2048))
    relevance: Mapped[int] = mapped_column(Integer, default=1)
    annotator: Mapped[str] = mapped_column(String(120), default="expert")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    item: Mapped[EvaluationItem] = relationship(back_populates="annotations")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("evaluation_datasets.id", ondelete="CASCADE"), index=True)
    variants: Mapped[list] = mapped_column(JSONType, default=list)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    progress: Mapped[float] = mapped_column(Float, default=0)
    results: Mapped[dict] = mapped_column(JSONType, default=dict)
    error: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime())
    dataset: Mapped[EvaluationDataset] = relationship(back_populates="runs")
