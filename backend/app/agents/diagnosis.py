"""A7 — Explainable Diagnosis and Recommendation Agent (core research contribution)."""
from __future__ import annotations

import asyncio
import logging

from app.agents.base import AgentContext, AgentResult, BaseAgent, Finding
from app.diagnosis.engine import deterministic_explanation, diagnose
from app.diagnosis.scoring import health_score
from app.knowledge.service import get_knowledge
from app.recommendations.engine import generate_recommendation, refine_with_ai

log = logging.getLogger("serp_ai.diagnosis")


class DiagnosisAgent(BaseAgent):
    code = "A7"
    name = "Explainable Diagnosis & Recommendation Agent"
    responsibility = "Aggregation, deduplication, relationship detection, prioritization, explanation and recommendations"
    description = ("Aggregates the findings of A1–A6, removes duplicates, links related problems, computes the "
                   "explainable priority score PS = w1·S + w2·I + w3·F + w4·C, writes evidence-grounded explanations "
                   "(Gemini when configured, deterministic templates otherwise) and proposes corrective changes "
                   "that require human approval.")
    technologies = ["Python", "Priority scoring engine", "Rule-based relation graph", "Gemini (optional)"]
    input_schema = {"agent_results": "list[AgentResult] from A1–A6", "crawl": "CrawlResult"}
    output_schema = {"issues": "list[DiagnosedIssue]", "recommendations": "list[Recommendation]",
                     "relations": "list[Relation]", "health_score": "float"}

    def tasks_for(self, ctx: AgentContext) -> int:
        return 5

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:
        agent_results = ctx.shared.get("agent_results", [])
        findings: list[Finding] = [f for r in agent_results for f in r.findings]
        explain = ctx.options.get("explainability", True)
        await ctx.emit(self.code, f"Aggregating {len(findings)} findings from {len(agent_results)} agents")
        orchestrated = ctx.options.get("orchestration", True)
        diag = diagnose(findings, ctx.crawl, weights=ctx.options.get("weights"),
                        dedup=orchestrated, link_relations=orchestrated)
        issues = diag["issues"]
        result.tasks_completed = 1
        await ctx.emit(self.code, f"{diag['deduplicated']} duplicates merged, {len(diag['relations'])} relationships linked")
        result.tasks_completed = 2

        for i in issues:
            i["explanation"] = deterministic_explanation(i) if explain else {
                "summary": i["description"], "source": "none",
                "why": "", "evidence_summary": "", "priority_reason": i["priority"]["reason"], "context": ""}
        if explain and ctx.options.get("rag", True):
            try:
                refs = await asyncio.to_thread(get_knowledge().references_for_issues, issues)
                for i in issues:
                    r = refs.get(i["code"])
                    if r:
                        i["explanation"]["references"] = r["references"]
                        i["explanation"]["retrieval"] = r["backend"]
                await ctx.emit(self.code, f"Attached guideline references ({next(iter(refs.values()), {}).get('backend', 'n/a')})")
            except Exception as e:  # retrieval is additive - never fail the audit because of it
                log.warning("Guideline retrieval skipped: %s", e)
                await ctx.emit(self.code, "Guideline retrieval unavailable - continuing without references", level="warning")
        ai = ctx.ai
        if explain and ai is not None and getattr(ai, "available", False) and ctx.options.get("ai_enabled", True):
            top = issues[: int(ctx.options.get("ai_explanations", 25))]
            await ctx.emit(self.code, f"Requesting Gemini explanations for top {len(top)} issues")
            for start in range(0, len(top), 10):
                batch = top[start:start + 10]
                ai_out = await ai.explain_issues(batch)
                if not ai_out:
                    await ctx.emit(self.code, "Gemini did not return explanations (" + (getattr(ai, "last_error", None) or "no response")
                                   + "). Using built-in explanations instead.", level="warning")
                    break
                for i in batch:
                    if i["key"] in ai_out:
                        e = ai_out[i["key"]]
                        i["explanation"] = {**i["explanation"], "summary": e["summary"], "why": e["why"],
                                            "evidence_summary": e["evidence_summary"],
                                            "context": e.get("context") or i["explanation"].get("context", ""),
                                            "source": "ai", "model": e.get("model")}
        result.tasks_completed = 3

        keywords = ctx.shared.get("keywords") or {}
        recs = []
        refine_budget = int(ctx.options.get("ai_recommendations", 15))
        for i in issues:
            rec = generate_recommendation(i, ctx.crawl, keywords)
            if refine_budget > 0 and rec.get("patch") and rec["patch"]["operation"] in ("set_title", "set_meta_description") \
                    and ctx.options.get("ai_enabled", True) and explain:
                rec = await refine_with_ai(rec, i, ctx.crawl, ai, keywords)
                refine_budget -= 1
            recs.append(rec)
        result.tasks_completed = 4

        score = health_score(issues)
        result.metrics.update({
            "issues": issues, "recommendations": recs, "relations": diag["relations"],
            "raw_findings": diag["raw_findings"], "deduplicated": diag["deduplicated"],
            "health_score": score, "weights": diag["weights"],
        })
        result.tasks_completed = 5
