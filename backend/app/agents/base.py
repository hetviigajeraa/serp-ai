"""Common agent contracts (input/output schemas, execution tracking)."""
from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Literal, Optional

from pydantic import BaseModel, Field

from app.crawler.models import CrawlResult
from app.diagnosis.catalog import ISSUES

Method = Literal["rule", "nlp", "ai", "measured"]


class Finding(BaseModel):
    """Structured output every agent produces (one detected problem on one URL)."""

    code: str
    agent: str
    category: str
    title: str
    description: str
    url: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    html_element: Optional[str] = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.9)
    method: Method = "rule"
    severity: Optional[str] = None  # override catalog severity
    metric: Optional[float] = None  # numeric magnitude (e.g. images without alt) for partial verification
    related_urls: list[str] = Field(default_factory=list)
    element_key: Optional[str] = None  # distinguishes several findings of the same code on one URL

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.code, self.url, self.element_key or "")


class AgentResult(BaseModel):
    agent_code: str
    agent_name: str
    status: Literal["completed", "partial", "failed", "skipped"] = "completed"
    findings: list[Finding] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_ms: int = 0
    tasks_assigned: int = 0
    tasks_completed: int = 0
    attempts: int = 1


LogFn = Callable[[str, str, str], Awaitable[None]]  # (agent_code, message, level)


@dataclass
class AgentContext:
    crawl: CrawlResult
    ai: Any = None  # app.services.gemini.AIService | None
    pagespeed: Any = None  # app.services.pagespeed.PerformanceService | None
    fetcher: Any = None
    options: dict[str, Any] = field(default_factory=dict)
    log: Optional[LogFn] = None
    shared: dict[str, Any] = field(default_factory=dict)  # cross-agent data (e.g. keywords)

    async def emit(self, agent: str, message: str, level: str = "info") -> None:
        if self.log:
            try:
                await self.log(agent, message, level)
            except Exception:
                pass


class BaseAgent:
    code: str = "A0"
    name: str = "Base Agent"
    responsibility: str = ""
    description: str = ""
    technologies: list[str] = []
    input_schema: dict[str, str] = {"crawl": "CrawlResult (pages, robots, sitemap, link status)"}
    output_schema: dict[str, str] = {"findings": "list[Finding]", "metrics": "dict"}

    def finding(self, code: str, url: str, description: str, **kw) -> Finding:
        it = ISSUES[code]
        return Finding(code=code, agent=self.code, category=it.category, title=it.title,
                       description=description, url=url, **kw)

    def tasks_for(self, ctx: AgentContext) -> int:
        return len(ctx.crawl.html_pages) or 1

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:  # pragma: no cover
        raise NotImplementedError

    async def run(self, ctx: AgentContext) -> AgentResult:
        result = AgentResult(agent_code=self.code, agent_name=self.name,
                             started_at=datetime.now(timezone.utc).isoformat(),
                             tasks_assigned=self.tasks_for(ctx))
        t0 = time.perf_counter()
        await ctx.emit(self.code, f"{self.name} started ({result.tasks_assigned} tasks)")
        try:
            await self.analyze(ctx, result)
            if result.status == "completed" and result.tasks_completed < result.tasks_assigned:
                result.tasks_completed = result.tasks_assigned
        except Exception as exc:
            result.status = "partial" if result.findings else "failed"
            result.error = f"{type(exc).__name__}: {exc}"
            result.notes.append(traceback.format_exc(limit=3)[-1500:])
            await ctx.emit(self.code, f"{self.name} error: {result.error}", "error")
        result.duration_ms = int((time.perf_counter() - t0) * 1000)
        result.finished_at = datetime.now(timezone.utc).isoformat()
        await ctx.emit(self.code, f"{self.name} {result.status}: {len(result.findings)} findings in {result.duration_ms} ms",
                       "info" if result.status == "completed" else "warning")
        return result

    @classmethod
    def describe(cls) -> dict[str, Any]:
        return {"code": cls.code, "name": cls.name, "responsibility": cls.responsibility,
                "description": cls.description, "technologies": cls.technologies,
                "input_schema": cls.input_schema, "output_schema": cls.output_schema,
                "issue_codes": [c for c, it in ISSUES.items() if it.agent == cls.code]}
