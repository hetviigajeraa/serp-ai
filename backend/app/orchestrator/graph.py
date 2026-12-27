"""Central agent orchestrator built on LangGraph.

Graph:  validate → crawl → plan → {A1..A6 in parallel} → diagnose (A7) → finalize

LangGraph is used when installed (it is in requirements.txt). A minimal built-in
runner that executes the *same node functions and edges* is used only if the
package cannot be imported, so the platform keeps working; the active engine is
reported in the audit summary.
"""
from __future__ import annotations

import asyncio
import operator
import time
from dataclasses import dataclass, field
from typing import Annotated, Any, Awaitable, Callable, Optional, TypedDict

from app.agents import SPECIALIST_AGENTS
from app.agents.base import AgentContext, AgentResult
from app.agents.diagnosis import DiagnosisAgent
from app.core.security import UnsafeURLError, validate_public_url
from app.crawler.crawler import CrawlConfig, Crawler

try:  # pragma: no cover - depends on environment
    from langgraph.graph import END, START, StateGraph

    LANGGRAPH_AVAILABLE = True
except Exception:  # pragma: no cover
    LANGGRAPH_AVAILABLE = False

EventFn = Callable[[dict[str, Any]], Awaitable[None]]

VARIANTS = {
    "full": "Full multi-agent framework",
    "no_explainability": "Framework without explainability",
    "no_keyword_content": "Framework without keyword/content analysis",
    "no_orchestration": "Framework without orchestration (independent agents, no aggregation)",
    "rule_based": "Rule-based auditing without LLM assistance",
}
TRANSIENT_ERRORS = ("Timeout", "ConnectError", "ReadError", "RemoteProtocolError", "PoolTimeout")


class AuditState(TypedDict, total=False):
    config: dict
    url: str
    crawl: Any
    plan: list
    agent_results: Annotated[list, operator.add]
    diagnosis: Any
    errors: Annotated[list, operator.add]
    timings: Annotated[list, operator.add]


@dataclass
class Runtime:
    fetcher: Any
    ai: Any = None
    pagespeed: Any = None
    emit: Optional[EventFn] = None
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    allow_private: bool = False
    resolver: Any = None

    async def event(self, **payload) -> None:
        if self.emit:
            try:
                await self.emit(payload)
            except Exception:
                pass


class Cancelled(Exception):
    pass


def build_nodes(rt: Runtime):
    def check_cancel():
        if rt.cancel_event.is_set():
            raise Cancelled()

    async def validate(state: AuditState) -> dict:
        t0 = time.perf_counter()
        await rt.event(type="stage", stage="validate", message="Validating website URL")
        try:
            url = await asyncio.to_thread(validate_public_url, state["config"]["url"], resolver=rt.resolver,
                                          allow_private=rt.allow_private)
        except UnsafeURLError as exc:
            raise ValueError(f"URL rejected: {exc}") from exc
        return {"url": url, "timings": [("validate", time.perf_counter() - t0)]}

    async def crawl(state: AuditState) -> dict:
        check_cancel()
        t0 = time.perf_counter()
        cfg = state["config"]
        await rt.event(type="stage", stage="crawl", message="Crawling website and extracting SEO features")

        async def progress(ev: dict) -> None:
            await rt.event(**{**ev, "type": "crawl", "kind": ev.get("type")})

        crawler = Crawler(rt.fetcher, CrawlConfig(
            start_url=state["url"], max_pages=cfg.get("max_pages", 50), max_depth=cfg.get("max_depth", 3),
            include_patterns=cfg.get("include_patterns", []), exclude_patterns=cfg.get("exclude_patterns", []),
            respect_robots=cfg.get("respect_robots", True), rate_limit=cfg.get("rate_limit", 0.3),
            concurrency=cfg.get("concurrency", 4), user_agent=cfg.get("user_agent", "SERP-AI-Bot/1.0"),
            seed_urls=cfg.get("seed_urls", []), use_sitemap=cfg.get("use_sitemap", True),
        ), progress=progress, cancel_event=rt.cancel_event)
        result = await crawler.crawl()
        check_cancel()
        if not result.pages:
            raise ValueError("No pages could be crawled (site unreachable or blocked by robots.txt).")
        return {"crawl": result, "timings": [("crawl", time.perf_counter() - t0)]}

    async def plan(state: AuditState) -> dict:
        check_cancel()
        cfg = state["config"]
        variant = cfg.get("variant", "full")
        skip = set(cfg.get("skip_agents", []))
        if variant == "no_keyword_content":
            skip |= {"A3", "A4"}
        if not cfg.get("analyze_content", True):
            skip |= {"A3"}
        plan = [{"agent": a.code, "name": a.name, "run": a.code not in skip,
                 "tasks": a().tasks_for(_ctx(state, rt, cfg)) if a.code not in skip else 0}
                for a in SPECIALIST_AGENTS]
        await rt.event(type="stage", stage="plan", message="Task plan created", plan=plan)
        return {"plan": plan}

    def make_agent_node(agent_cls):
        async def node(state: AuditState) -> dict:
            check_cancel()
            entry = next((p for p in state.get("plan", []) if p["agent"] == agent_cls.code), None)
            if entry is not None and not entry["run"]:
                res = AgentResult(agent_code=agent_cls.code, agent_name=agent_cls.name, status="skipped",
                                  notes=["Skipped by audit configuration/variant"])
                await rt.event(type="agent", agent=agent_cls.code, status="skipped")
                return {"agent_results": [res]}
            await rt.event(type="agent", agent=agent_cls.code, status="running")
            ctx = _ctx(state, rt, state["config"])
            attempts = 0
            while True:
                attempts += 1
                res = await agent_cls().run(ctx)
                res.attempts = attempts
                if res.status == "failed" and attempts < 3 and any(t in (res.error or "") for t in TRANSIENT_ERRORS):
                    await rt.event(type="agent_log", agent=agent_cls.code, level="warning",
                                   message=f"Retrying after recoverable error ({attempts}/2)")
                    await asyncio.sleep(1.0 * attempts)
                    continue
                break
            await rt.event(type="agent", agent=agent_cls.code, status=res.status, findings=len(res.findings),
                           duration_ms=res.duration_ms, error=res.error, result=res.model_dump(exclude={"findings"}))
            return {"agent_results": [res]}
        node.__name__ = f"agent_{agent_cls.code}"
        return node

    async def diagnose(state: AuditState) -> dict:
        check_cancel()
        cfg = state["config"]
        await rt.event(type="stage", stage="diagnose", message="Diagnosis agent aggregating findings")
        await rt.event(type="agent", agent="A7", status="running")
        ctx = _ctx(state, rt, cfg)
        ctx.shared["agent_results"] = sorted(state.get("agent_results", []), key=lambda r: r.agent_code)
        for r in ctx.shared["agent_results"]:
            if r.agent_code == "A4" and r.metrics.get("keywords"):
                ctx.shared["keywords"] = r.metrics["keywords"]
        res = await DiagnosisAgent().run(ctx)
        await rt.event(type="agent", agent="A7", status=res.status, findings=len(res.metrics.get("issues", [])),
                       duration_ms=res.duration_ms, error=res.error,
                       result=res.model_dump(exclude={"findings", "metrics"}))
        return {"diagnosis": res}

    async def finalize(state: AuditState) -> dict:
        await rt.event(type="stage", stage="finalize", message="Audit analysis complete")
        return {}

    return {"validate": validate, "crawl": crawl, "plan": plan, "diagnose": diagnose, "finalize": finalize,
            "agents": [make_agent_node(a) for a in SPECIALIST_AGENTS]}


def _ctx(state: AuditState, rt: Runtime, cfg: dict) -> AgentContext:
    variant = cfg.get("variant", "full")
    ai_enabled = cfg.get("ai_enabled", True) and variant != "rule_based"
    return AgentContext(
        crawl=state.get("crawl"), ai=rt.ai if ai_enabled else None, pagespeed=rt.pagespeed, fetcher=rt.fetcher,
        options={
            "ai_enabled": ai_enabled, "run_performance": cfg.get("run_performance", True),
            "explainability": variant not in ("no_explainability",),
            "weights": cfg.get("weights"), "performance_max_pages": cfg.get("performance_max_pages", 3),
            "ai_content_pages": cfg.get("ai_content_pages", 5), "ai_explanations": cfg.get("ai_explanations", 25),
            "use_sitemap": cfg.get("use_sitemap", True), "verification": cfg.get("verification", False),
            "orchestration": variant != "no_orchestration",
        },
        log=lambda agent, msg, level: rt.event(type="agent_log", agent=agent, message=msg, level=level),
    )


def build_graph(rt: Runtime):
    nodes = build_nodes(rt)
    if LANGGRAPH_AVAILABLE:
        g = StateGraph(AuditState)
        for name in ("validate", "crawl", "plan", "diagnose", "finalize"):
            g.add_node(name, nodes[name])
        g.add_edge(START, "validate")
        g.add_edge("validate", "crawl")
        g.add_edge("crawl", "plan")
        agent_names = []
        for node in nodes["agents"]:
            g.add_node(node.__name__, node)
            g.add_edge("plan", node.__name__)
            agent_names.append(node.__name__)
        g.add_edge(agent_names, "diagnose")
        g.add_edge("diagnose", "finalize")
        g.add_edge("finalize", END)
        return g.compile(), "langgraph"
    return _FallbackGraph(nodes), "builtin"


class _FallbackGraph:
    """Executes the same nodes/edges as the LangGraph definition (used only if LangGraph is missing)."""

    def __init__(self, nodes):
        self.nodes = nodes

    async def ainvoke(self, state: AuditState) -> AuditState:
        state = dict(state)
        state.setdefault("agent_results", [])
        state.setdefault("errors", [])
        state.setdefault("timings", [])

        def merge(update: dict):
            for k, v in update.items():
                if k in ("agent_results", "errors", "timings"):
                    state[k] = state.get(k, []) + list(v)
                else:
                    state[k] = v
        for name in ("validate", "crawl", "plan"):
            merge(await self.nodes[name](state))
        sequential = state["config"].get("variant") == "no_orchestration"
        if sequential:
            for node in self.nodes["agents"]:
                merge(await node(state))
        else:
            for update in await asyncio.gather(*(node(state) for node in self.nodes["agents"])):
                merge(update)
        merge(await self.nodes["diagnose"](state))
        merge(await self.nodes["finalize"](state))
        return state


async def run_audit_graph(config: dict, rt: Runtime) -> tuple[AuditState, str]:
    graph, engine = build_graph(rt)
    await rt.event(type="stage", stage="start", message=f"Orchestrator started ({engine})", engine=engine)
    state = await graph.ainvoke({"config": config, "agent_results": [], "errors": [], "timings": []})
    return state, engine
