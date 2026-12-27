"""Audit lifecycle: start, run the orchestrator, stream progress, persist results."""
from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.agents import AGENT_BY_CODE, SPECIALIST_AGENTS
from app.core.security import normalize_url
from app.database.session import SessionLocal
from app.models.entities import (AgentExecution, AgentFinding, Audit, AuditLog, CrawledPage, PageFeatures, PriorityScore,
                                 Recommendation, SEOIssue, Website)
from app.orchestrator.events import bus
from app.orchestrator.graph import Cancelled, Runtime, run_audit_graph
from app.services.gemini import AIService
from app.services.pagespeed import PerformanceService
from app.services.settings_service import effective_settings, priority_weights

log = logging.getLogger("serp_ai.audit")
STAGE_PROGRESS = {"start": 1, "validate": 3, "crawl": 5, "plan": 50, "diagnose": 85, "finalize": 95}
LOGGED_EVENTS = {"stage", "agent", "agent_log", "audit_completed", "audit_failed", "audit_cancelled"}
LOGGED_CRAWL_KINDS = {"crawl_started", "robots", "sitemap", "crawl_finished", "link_check_started"}


def utcnow():
    return datetime.now(timezone.utc)


class AuditManager:
    def __init__(self):
        self.tasks: dict[int, asyncio.Task] = {}
        self.cancel_events: dict[int, asyncio.Event] = {}
        self.fetcher_factory = None  # tests may inject a fake fetcher factory

    # ---- creation ----------------------------------------------------------
    def create(self, db: Session, payload: dict[str, Any]) -> Audit:
        settings = effective_settings(db)
        url = normalize_url(payload["url"])
        from urllib.parse import urlsplit
        host = urlsplit(url).hostname or ""
        website = db.query(Website).filter(Website.url == url).one_or_none()
        if website is None:
            website = Website(url=url, name=(payload.get("name") or host.removeprefix("www.")), root_host=host)
            db.add(website)
            db.flush()
        elif payload.get("name"):
            website.name = payload["name"]
        max_pages = min(int(payload.get("max_pages") or settings.default_max_pages), settings.hard_max_pages)
        config = {
            "url": url, "max_pages": max_pages,
            "max_depth": int(payload.get("max_depth") if payload.get("max_depth") is not None else settings.default_max_depth),
            "include_patterns": payload.get("include_patterns") or [], "exclude_patterns": payload.get("exclude_patterns") or [],
            "respect_robots": payload.get("respect_robots", True), "analyze_content": payload.get("analyze_content", True),
            "run_performance": payload.get("run_performance", True), "ai_enabled": payload.get("ai_enabled", True),
            "variant": payload.get("variant", "full"), "rate_limit": settings.rate_limit_seconds,
            "concurrency": settings.crawl_concurrency, "user_agent": settings.user_agent,
            "performance_max_pages": settings.performance_max_pages, "ai_explanations": settings.gemini_max_explanations,
            "weights": priority_weights(db),
        }
        audit = Audit(website=website, status="queued", variant=config["variant"], config=config,
                      is_evaluation=bool(payload.get("is_evaluation")))
        db.add(audit)
        db.flush()
        for agent in SPECIALIST_AGENTS + [AGENT_BY_CODE["A7"]]:
            db.add(AgentExecution(audit_id=audit.id, agent_code=agent.code, agent_name=agent.name, status="pending"))
        db.commit()
        db.refresh(audit)
        return audit

    def start(self, audit_id: int) -> None:
        ev = asyncio.Event()
        self.cancel_events[audit_id] = ev
        task = asyncio.create_task(self.run(audit_id, ev))
        self.tasks[audit_id] = task
        task.add_done_callback(lambda _t: (self.tasks.pop(audit_id, None), self.cancel_events.pop(audit_id, None)))

    def cancel(self, audit_id: int) -> bool:
        ev = self.cancel_events.get(audit_id)
        if ev is None:
            return False
        ev.set()
        return True

    def is_running(self, audit_id: int) -> bool:
        return audit_id in self.tasks

    # ---- execution ---------------------------------------------------------
    async def run(self, audit_id: int, cancel_event: asyncio.Event) -> dict | None:
        db = SessionLocal()
        t0 = time.perf_counter()
        fetcher = None
        try:
            audit = db.get(Audit, audit_id)
            settings = effective_settings(db)
            audit.status, audit.started_at, audit.stage = "running", utcnow(), "start"
            db.commit()
            config = dict(audit.config)
            if self.fetcher_factory:
                fetcher = self.fetcher_factory()
            else:
                from app.crawler.fetcher import SafeFetcher
                fetcher = SafeFetcher(settings)
            ai = AIService(settings) if config.get("ai_enabled", True) else None
            rt = Runtime(fetcher=fetcher, ai=ai, pagespeed=PerformanceService(settings), cancel_event=cancel_event,
                         allow_private=settings.allow_private_networks)
            rt.emit = lambda ev: self._on_event(db, audit_id, config, ev)
            state, engine = await run_audit_graph(config, rt)
            await asyncio.to_thread(self._persist, audit_id, state, engine, ai, int((time.perf_counter() - t0) * 1000))
            self._publish(db, audit_id, {"type": "audit_completed", "message": "Audit completed"})
            return {"ok": True}
        except Cancelled:
            self._finish(db, audit_id, "cancelled", "Cancelled by user", t0)
            self._publish(db, audit_id, {"type": "audit_cancelled", "message": "Audit cancelled"})
        except Exception as exc:
            log.exception("Audit %s failed", audit_id)
            msg = f"{type(exc).__name__}: {exc}"[:2000]
            self._finish(db, audit_id, "failed", msg, t0)
            self._publish(db, audit_id, {"type": "audit_failed", "message": msg, "level": "error"})
        finally:
            if fetcher is not None and hasattr(fetcher, "aclose"):
                try:
                    await fetcher.aclose()
                except Exception:
                    pass
            db.close()
        return None

    def _finish(self, db: Session, audit_id: int, status: str, error: str, t0: float) -> None:
        db.rollback()
        audit = db.get(Audit, audit_id)
        if audit is None:
            return
        audit.status, audit.error, audit.finished_at = status, error, utcnow()
        audit.duration_ms = int((time.perf_counter() - t0) * 1000)
        for ex in audit.executions:
            if ex.status in ("pending", "running"):
                ex.status = "cancelled" if status == "cancelled" else "failed"
        db.commit()

    def _publish(self, db: Session, audit_id: int, event: dict) -> dict:
        ev = bus.publish(audit_id, event)
        if event.get("type") in LOGGED_EVENTS or (event.get("type") == "crawl" and event.get("kind") in LOGGED_CRAWL_KINDS):
            try:
                db.add(AuditLog(audit_id=audit_id, event_type=event["type"], agent=event.get("agent"),
                                level=event.get("level", "info"),
                                message=str(event.get("message") or self._describe(event))[:2000],
                                payload={k: v for k, v in event.items() if k not in ("result",)}))
                db.commit()
            except Exception:
                db.rollback()
        return ev

    @staticmethod
    def _describe(ev: dict) -> str:
        t = ev.get("kind") if ev.get("type") == "crawl" else ev.get("type")
        if t == "crawl_started":
            return f"Crawl started at {ev.get('url')}"
        if t == "agent":
            return f"{ev.get('agent')} {ev.get('status')}" + (f" — {ev.get('findings')} findings" if ev.get("findings") is not None else "")
        if t == "robots":
            return f"robots.txt {'found' if ev.get('present') else 'not found'} (status {ev.get('status')})"
        if t == "sitemap":
            return f"Sitemap {'found' if ev.get('found') else 'not found'} — {ev.get('urls', 0)} URLs"
        if t == "crawl_finished":
            return f"Crawl finished: {ev.get('pages')} pages in {ev.get('duration_ms')} ms"
        if t == "link_check_started":
            return f"Checking {ev.get('count')} link targets"
        return t or "event"

    async def _on_event(self, db: Session, audit_id: int, config: dict, ev: dict) -> None:
        self._publish(db, audit_id, ev)
        try:
            audit = db.get(Audit, audit_id)
            t = ev.get("type")
            if t == "stage":
                audit.stage = ev["stage"]
                audit.progress = max(audit.progress or 0, STAGE_PROGRESS.get(ev["stage"], audit.progress or 0))
                if ev.get("engine"):
                    audit.engine = ev["engine"]
                if ev["stage"] == "plan":
                    for p in ev.get("plan", []):
                        ex = self._execution(db, audit_id, p["agent"])
                        if ex:
                            ex.tasks_assigned = p["tasks"]
                            ex.status = "queued" if p["run"] else "skipped"
            elif t == "crawl" and ev.get("kind") == "page_crawled":
                audit.pages_processed = ev["processed"]
                audit.pages_discovered = ev.get("discovered", audit.pages_discovered)
                audit.progress = max(audit.progress or 0, 5 + 45 * min(1.0, ev["processed"] / max(1, config.get("max_pages", 50))))
            elif t == "agent":
                ex = self._execution(db, audit_id, ev["agent"])
                if ex:
                    status = ev.get("status")
                    if status == "running":
                        ex.status, ex.started_at = "running", utcnow()
                    else:
                        ex.status = status
                        ex.finished_at = utcnow()
                        ex.duration_ms = ev.get("duration_ms") or 0
                        ex.findings_count = ev.get("findings") or 0
                        ex.error = ev.get("error")
                        r = ev.get("result") or {}
                        ex.tasks_completed = r.get("tasks_completed", ex.tasks_completed)
                        ex.tasks_assigned = r.get("tasks_assigned", ex.tasks_assigned)
                        ex.attempts = r.get("attempts", 1)
                        ex.notes = r.get("notes", [])
                        if ev["agent"] != "A7":
                            done = db.query(AgentExecution).filter(AgentExecution.audit_id == audit_id,
                                                                   AgentExecution.agent_code != "A7",
                                                                   AgentExecution.status.in_(["completed", "partial", "failed", "skipped"])).count()
                            audit.progress = max(audit.progress or 0, 50 + 35 * done / 6)
            elif t == "agent_log":
                ex = self._execution(db, audit_id, ev.get("agent"))
                if ex:
                    ex.latest_activity = str(ev.get("message"))[:500]
            db.commit()
        except Exception:
            db.rollback()

    @staticmethod
    def _execution(db: Session, audit_id: int, code: str | None):
        if not code:
            return None
        return db.query(AgentExecution).filter_by(audit_id=audit_id, agent_code=code).one_or_none()

    # ---- persistence -------------------------------------------------------
    def _persist(self, audit_id: int, state: dict, engine: str, ai: AIService | None, duration_ms: int) -> None:
        db = SessionLocal()
        try:
            audit = db.get(Audit, audit_id)
            crawl = state["crawl"]
            diag = state["diagnosis"]
            agent_results = state.get("agent_results", [])
            keywords = {}
            for r in agent_results:
                if r.agent_code == "A4":
                    keywords = r.metrics.get("keywords", {})
            issues = diag.metrics.get("issues", [])
            recs = diag.metrics.get("recommendations", [])
            issues_by_url: dict[str, list] = {}
            for i in issues:
                issues_by_url.setdefault(i["url"], []).append(i)

            page_rows: dict[str, CrawledPage] = {}
            for p in crawl.pages:
                if p.url in page_rows:
                    continue
                pi = issues_by_url.get(p.url, [])
                row = CrawledPage(audit_id=audit_id, url=p.url, final_url=p.final_url, status_code=p.status_code, depth=p.depth,
                                  title=p.title, meta_description=p.meta_description, h1=p.h1, word_count=p.word_count,
                                  internal_links_count=len(p.internal_links), external_links_count=len(p.external_links),
                                  images_count=len(p.images), inlinks_count=len(p.inlinks), response_ms=p.response_ms,
                                  content_type=p.content_type, is_indexable=p.is_indexable, fetch_error=p.fetch_error,
                                  render_note=p.render_note, issue_count=len(pi),
                                  max_priority=max((i["priority_score"] for i in pi), default=0.0), html=p.html or None)
                row.features = PageFeatures(features=p.to_dict(), keywords=keywords.get(p.url, {}))
                db.add(row)
                page_rows[p.url] = row
            db.flush()

            exec_rows = {e.agent_code: e for e in audit.executions}
            for r in agent_results + [diag]:
                ex = exec_rows.get(r.agent_code)
                if ex is None:
                    continue
                ex.status = r.status
                ex.tasks_assigned, ex.tasks_completed = r.tasks_assigned, r.tasks_completed
                ex.duration_ms, ex.error, ex.notes, ex.attempts = r.duration_ms, r.error, r.notes, r.attempts
                ex.findings_count = len(r.findings) if r.agent_code != "A7" else len(issues)
                metrics = dict(r.metrics)
                if r.agent_code == "A7":
                    metrics = {k: v for k, v in metrics.items() if k not in ("issues", "recommendations")}
                ex.metrics = metrics
                for f in r.findings:
                    db.add(AgentFinding(audit_id=audit_id, execution_id=ex.id, agent_code=r.agent_code, code=f.code, url=f.url,
                                        category=f.category, description=f.description, evidence=f.evidence,
                                        confidence=f.confidence, method=f.method, metric=f.metric, element_key=f.element_key))

            issue_rows: dict[str, SEOIssue] = {}
            for i in issues:
                page = page_rows.get(i["url"])
                row = SEOIssue(audit_id=audit_id, page_id=page.id if page else None, key=i["key"], code=i["code"], agent=i["agent"],
                               agents=i["agents"], category=i["category"], title=i["title"], severity=i["severity"], url=i["url"],
                               description=i["description"], evidence=i["evidence"], html_element=i.get("html_element"),
                               confidence=i["confidence"], method=i["method"], metric=i.get("metric"), element_key=i.get("element_key"),
                               related_urls=i.get("related_urls", []), frequency_pages=i["frequency_pages"],
                               frequency_pct=i["frequency_pct"], impact=i["impact"], why_it_matters=i["why_it_matters"],
                               fix_hint=i["fix_hint"], verification_method=i["verification_method"],
                               explanation=i.get("explanation", {}), relations=i.get("relations", []), rank=i["rank"])
                p = i["priority"]
                row.priority = PriorityScore(score=p["score"], severity=p["severity"], impact=p["impact"], frequency=p["frequency"],
                                             confidence=p["confidence"], weights=p["weights"], contributions=p["contributions"],
                                             reason=p["reason"])
                db.add(row)
                issue_rows[i["key"]] = row
            db.flush()
            for rec in recs:
                issue = issue_rows.get(rec["issue_key"])
                if issue is None:
                    continue
                db.add(Recommendation(audit_id=audit_id, issue_id=issue.id, code=rec["code"], url=rec["url"], title=rec["title"],
                                      original_state=_s(rec.get("original_state")), proposed_state=_s(rec.get("proposed_state")),
                                      proposal_type=rec.get("proposal_type", "guidance"), patch=rec.get("patch"),
                                      reason=rec["reason"], confidence=rec["confidence"], approval_required=rec.get("approval_required", True),
                                      verification_method=rec["verification_method"], source=rec.get("source", "rule"),
                                      ai_rationale=rec.get("ai_rationale"), notes=rec.get("notes", [])))

            sev = Counter(i["severity"] for i in issues)
            cat = Counter(i["category"] for i in issues)
            structural = next((r.metrics for r in agent_results if r.agent_code == "A6"), {})
            perf = next((r.metrics for r in agent_results if r.agent_code == "A5"), {})
            a4 = next((r.metrics for r in agent_results if r.agent_code == "A4"), {})
            audit.summary = {
                "crawl": {"pages": len(crawl.pages), "html_pages": len(crawl.html_pages), "duration_ms": crawl.duration_ms,
                          "blocked_by_robots": len(crawl.blocked_by_robots), "skipped": len(crawl.skipped),
                          "links_checked": len(crawl.link_status),
                          "links_unverified": sum(1 for v in crawl.link_status.values() if v.get("unverified")), "final_start_url": crawl.final_start_url,
                          "status_codes": dict(Counter(str(p.status_code) for p in crawl.pages))},
                "robots": {k: v for k, v in crawl.robots.items() if k != "content"},
                "sitemap": {"found": crawl.sitemap.get("found"), "url_count": len(crawl.sitemap.get("urls", [])),
                            "checked": crawl.sitemap.get("checked", [])},
                "https": crawl.https,
                "structure": {k: v for k, v in structural.items() if k != "graph"},
                "graph": structural.get("graph"),
                "performance": perf.get("measurements", {}),
                "keywords": {"clusters": a4.get("clusters", []), "disclaimer": a4.get("disclaimer")},
                "diagnosis": {"raw_findings": diag.metrics.get("raw_findings"), "deduplicated": diag.metrics.get("deduplicated"),
                              "relations": len(diag.metrics.get("relations", [])), "weights": diag.metrics.get("weights")},
                "ai": ai.status() if ai else {"configured": False, "available": False},
                "engine": engine,
                "top_issues": [{"key": i["key"], "title": i["title"], "url": i["url"], "severity": i["severity"],
                                "priority_score": i["priority_score"]} for i in issues[:5]],
            }
            audit.health_score = diag.metrics.get("health_score")
            audit.total_issues = len(issues)
            audit.severity_counts = {k: sev.get(k, 0) for k in ("CRITICAL", "HIGH", "MEDIUM", "LOW")}
            audit.category_counts = dict(cat)
            audit.engine = engine
            audit.pages_processed = len(crawl.pages)
            audit.status, audit.stage, audit.progress = "completed", "completed", 100.0
            audit.finished_at = utcnow()
            audit.duration_ms = duration_ms
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()


def _s(v) -> str | None:
    if v is None:
        return None
    return v if isinstance(v, str) else str(v)


manager = AuditManager()
