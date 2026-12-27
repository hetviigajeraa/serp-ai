"""Runs baseline / proposed / ablation variants on an annotated dataset and computes metrics."""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from app.crawler.crawler import CrawlConfig, Crawler
from app.database.session import SessionLocal
from app.diagnosis.catalog import ISSUES
from app.evaluation.metrics import (classification_report, evidence_alignment, explanation_completeness, ndcg_at_k,
                                    precision_at_k)
from app.models.entities import EvaluationDataset, EvaluationRun
from app.orchestrator.graph import VARIANTS, Runtime, run_audit_graph
from app.services.gemini import AIService
from app.services.pagespeed import PerformanceService
from app.services.settings_service import effective_settings

EVAL_VARIANTS = {"rule_based": "Rule-based SEO auditing (baseline)", "llm_only": "LLM-only SEO analysis (baseline)", **VARIANTS}
LLM_CODES = [c for c, it in ISSUES.items() if it.page_level and it.agent in ("A1", "A2", "A3", "A6")]
CODE_CATEGORY = {c: it.category for c, it in ISSUES.items()}


def _cost(usage: dict) -> float | None:
    pin, pout = os.getenv("GEMINI_PRICE_INPUT_PER_1M"), os.getenv("GEMINI_PRICE_OUTPUT_PER_1M")
    if not pin or not pout:
        return None
    return round(usage.get("prompt_tokens", 0) / 1e6 * float(pin) + usage.get("output_tokens", 0) / 1e6 * float(pout), 6)


async def _run_llm_only(url: str, max_pages: int, fetcher, ai: AIService) -> tuple[list[dict], dict]:
    if not ai.available:
        return [], {"status": "unavailable", "reason": "Gemini is not configured; the LLM-only baseline cannot run."}
    crawl = await Crawler(fetcher, CrawlConfig(start_url=url, max_pages=max_pages, max_depth=2, rate_limit=0.3)).crawl()
    issues = []
    for p in crawl.html_pages:
        summary = {"url": p.url, "status": p.status_code, "title": p.title, "title_tags": p.title_count,
                   "meta_description": p.meta_description, "meta_robots": p.meta_robots, "canonical": p.canonical,
                   "lang": p.lang, "viewport": p.viewport, "headings": [f"H{h['level']}: {h['text'][:80]}" for h in p.headings[:30]],
                   "word_count": p.word_count, "internal_links": len(p.internal_links), "images": len(p.images),
                   "images_without_alt": sum(1 for i in p.images if not i["has_alt_attr"]),
                   "json_ld_types": [j.get("@type") for j in p.json_ld], "text_excerpt": p.content_text[:2500]}
        codes = await ai.llm_only_audit(summary, LLM_CODES) or []
        for rank, code in enumerate(codes):
            issues.append({"url": p.url, "code": code, "priority_score": 100 - rank, "evidence": {}, "explanation": {}})
    issues.sort(key=lambda i: -i["priority_score"])
    return issues, {"status": "completed", "pages": len(crawl.html_pages)}


async def run_evaluation(run_id: int, fetcher_factory=None) -> None:
    db = SessionLocal()
    try:
        run = db.get(EvaluationRun, run_id)
        dataset = db.get(EvaluationDataset, run.dataset_id)
        settings = effective_settings(db)
        run.status = "running"
        db.commit()
        items = [(it.id, it.url, it.max_pages, [(a.page_url, a.code, a.relevance) for a in it.annotations]) for it in dataset.items]
        if not items or not any(a for *_, a in items):
            raise ValueError("The dataset needs at least one item with expert annotations before it can be evaluated.")
        results = {"variants": {}, "items": len(items), "started_at": datetime.now(timezone.utc).isoformat()}
        total_steps = len(items) * len(run.variants)
        step = 0
        for variant in run.variants:
            agg_pred, agg_truth, agg_pages = set(), set(), set()
            ndcgs, p_at_k, evid, expl, durations, completion = [], [], [], [], [], []
            usage_total = {"calls": 0, "prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0}
            notes = []
            for item_id, url, max_pages, annotations in items:
                step += 1
                if fetcher_factory:
                    fetcher = fetcher_factory()
                else:
                    from app.crawler.fetcher import SafeFetcher
                    fetcher = SafeFetcher(settings)
                ai = AIService(settings)
                t0 = time.perf_counter()
                try:
                    if variant == "llm_only":
                        issues, info = await _run_llm_only(url, max_pages, fetcher, ai)
                        if info["status"] != "completed":
                            notes.append(info.get("reason"))
                            completion.append(0.0)
                            continue
                        completion.append(1.0)
                    else:
                        rt = Runtime(fetcher=fetcher, ai=ai, pagespeed=PerformanceService(settings),
                                     allow_private=settings.allow_private_networks)
                        state, _ = await run_audit_graph({"url": url, "max_pages": max_pages, "max_depth": 2, "variant": variant,
                                                          "rate_limit": settings.rate_limit_seconds, "user_agent": settings.user_agent}, rt)
                        issues = state["diagnosis"].metrics["issues"]
                        res = state.get("agent_results", [])
                        scheduled = [r for r in res if r.status != "skipped"] + [state["diagnosis"]]
                        completion.append(sum(1 for r in scheduled if r.status == "completed") / len(scheduled))
                except Exception as exc:
                    notes.append(f"{url}: {type(exc).__name__}: {exc}"[:300])
                    completion.append(0.0)
                    continue
                finally:
                    if hasattr(fetcher, "aclose"):
                        await fetcher.aclose()
                durations.append(time.perf_counter() - t0)
                for k in usage_total:
                    usage_total[k] += ai.usage.get(k, 0)
                annotated_pages = {a[0] for a in annotations}
                pred = [(i["url"], i["code"]) for i in issues if i["url"] in annotated_pages]
                truth = {(a[0], a[1]) for a in annotations}
                agg_pred |= {(f"{item_id}|{u}", c) for u, c in pred}
                agg_truth |= {(f"{item_id}|{u}", c) for u, c in truth}
                agg_pages |= {f"{item_id}|{u}" for u in annotated_pages}
                rel = {(a[0], a[1]): float(a[2]) for a in annotations}
                ranked = [(i["url"], i["code"]) for i in sorted(issues, key=lambda x: -x["priority_score"]) if i["url"] in annotated_pages]
                ndcgs.append({"ndcg@5": ndcg_at_k(ranked, rel, 5), "ndcg@10": ndcg_at_k(ranked, rel, 10)})
                p_at_k.append({"p@5": precision_at_k(ranked, truth, 5), "p@10": precision_at_k(ranked, truth, 10)})
                scoped = [i for i in issues if i["url"] in annotated_pages]
                evid.append(evidence_alignment(scoped))
                expl.append(explanation_completeness(scoped))
                run.progress = round(step / total_steps * 100, 1)
                db.commit()

            def mean(values):
                vals = [v for v in values if v is not None]
                return round(sum(vals) / len(vals), 4) if vals else None

            report = classification_report(agg_pred, agg_truth, code_category=CODE_CATEGORY, pages=agg_pages, codes=ISSUES.keys()) \
                if agg_truth else None
            results["variants"][variant] = {
                "label": EVAL_VARIANTS.get(variant, variant),
                "classification": report,
                "ndcg@5": mean([n["ndcg@5"] for n in ndcgs]), "ndcg@10": mean([n["ndcg@10"] for n in ndcgs]),
                "precision@5": mean([p["p@5"] for p in p_at_k]), "precision@10": mean([p["p@10"] for p in p_at_k]),
                "evidence_alignment": mean(evid), "explanation_completeness": mean(expl),
                "recommendation_relevance": None,
                "task_completion_rate": mean(completion),
                "avg_execution_seconds": mean(durations),
                "token_usage": usage_total, "api_cost_usd": _cost(usage_total),
                "items_evaluated": len(durations), "notes": notes,
            }
        results["finished_at"] = datetime.now(timezone.utc).isoformat()
        results["recommendation_relevance_note"] = "Recommendation relevance requires expert ratings and is not computed automatically."
        run.results = results
        run.status = "completed"
        run.progress = 100
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        run = db.get(EvaluationRun, run_id)
        if run:
            run.status, run.error, run.finished_at = "failed", f"{type(exc).__name__}: {exc}"[:2000], datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()
