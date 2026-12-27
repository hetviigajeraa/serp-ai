"""A5 — Website Performance Agent."""
from __future__ import annotations

import asyncio
import re

from app.agents.base import AgentContext, AgentResult, BaseAgent

LARGE_IMAGE_BYTES = 300_000
LEGACY_FORMAT = re.compile(r"\.(jpe?g|png|gif|bmp)(\?|$)", re.I)


class WebsitePerformanceAgent(BaseAgent):
    code = "A5"
    name = "Website Performance Agent"
    responsibility = "Lighthouse scores, Core Web Vitals and asset weight"
    description = ("Runs Google PageSpeed Insights (or local Lighthouse CLI) for key pages and reports performance "
                   "score, LCP, INP (field data), CLS, opportunities and render-blocking resources. Measures real "
                   "image transfer sizes. Reports an explicit 'unavailable' status when no tool is configured.")
    technologies = ["Google PageSpeed Insights API", "Lighthouse CLI", "HTTPX"]

    def tasks_for(self, ctx: AgentContext) -> int:
        return min(len(ctx.crawl.html_pages), int(ctx.options.get("performance_max_pages", 3))) or 1

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:
        if not ctx.options.get("run_performance", True):
            result.status = "skipped"
            result.notes.append("Performance checks disabled for this audit.")
            return
        pages = sorted(ctx.crawl.html_pages, key=lambda p: (p.depth, -len(p.inlinks)))
        targets = pages[: int(ctx.options.get("performance_max_pages", 3))]
        measurements = {}

        service = ctx.pagespeed
        if service is not None and service.available:
            for page in targets:
                await ctx.emit(self.code, f"Measuring {page.url}")
                m = await service.measure(page.url)
                measurements[page.url] = m
                if not m.get("available"):
                    result.notes.append(f"{page.url}: measurement unavailable — {m.get('reason')}")
                    continue
                self._findings_from_measurement(page, m, result)
                result.tasks_completed += 1
        else:
            reason = "PageSpeed API key not configured and Lighthouse CLI not found."
            for page in targets:
                measurements[page.url] = {"available": False, "reason": reason}
            result.notes.append(f"Lab/field performance metrics unavailable: {reason}")

        # Static, evidence-based checks from HTML (labelled heuristic where applicable)
        for page in targets:
            m = measurements.get(page.url, {})
            if not (m.get("available") and m.get("render_blocking")) and page.head_blocking_scripts:
                result.findings.append(self.finding(
                    "RENDER_BLOCKING_RESOURCES", page.url,
                    f"{len(page.head_blocking_scripts)} synchronous script(s) in <head> (static HTML heuristic).",
                    evidence={"scripts": page.head_blocking_scripts[:15], "source": "static_html_heuristic"},
                    confidence=0.6, metric=len(page.head_blocking_scripts)))
            no_dims = [i for i in page.images if not (i.get("width") and i.get("height"))]
            if len(no_dims) >= 3:
                result.findings.append(self.finding(
                    "IMG_NO_DIMENSIONS", page.url, f"{len(no_dims)} images have no width/height attributes (CLS risk heuristic).",
                    evidence={"images": [i["html"] for i in no_dims[:10]], "source": "static_html_heuristic"},
                    confidence=0.5, metric=len(no_dims)))

        # Real image transfer sizes
        if ctx.fetcher is not None:
            image_urls = []
            for page in targets:
                for img in page.images:
                    src = img.get("src") or ""
                    if src.startswith("http") and src not in [u for u, _ in image_urls]:
                        image_urls.append((src, page.url))
            image_urls = image_urls[: int(ctx.options.get("max_image_checks", 25))]

            async def size_of(src: str):
                res = await ctx.fetcher.fetch(src, method="HEAD", retries=1)
                length = res.headers.get("content-length") if not res.error else None
                return int(length) if length and length.isdigit() else None

            sizes = await asyncio.gather(*(size_of(s) for s, _ in image_urls), return_exceptions=True)
            measured = 0
            for (src, page_url), size in zip(image_urls, sizes):
                if isinstance(size, Exception) or size is None:
                    continue
                measured += 1
                if size > LARGE_IMAGE_BYTES:
                    result.findings.append(self.finding(
                        "LARGE_IMAGE", page_url, f"Image {src.rsplit('/', 1)[-1][:80]} is {size / 1024:.0f} KB.",
                        evidence={"image": src, "bytes": size, "threshold_bytes": LARGE_IMAGE_BYTES,
                                  "legacy_format": bool(LEGACY_FORMAT.search(src)), "source": "content-length header"},
                        element_key=src, confidence=0.95, method="measured", metric=size))
            result.metrics["images_measured"] = measured
        result.metrics["measurements"] = measurements

    def _findings_from_measurement(self, page, m: dict, result: AgentResult) -> None:
        url = page.url
        score = m.get("performance_score")
        evidence_base = {"source": m.get("source"), "strategy": m.get("strategy"), "fetch_time": m.get("fetch_time")}
        if score is not None:
            if score < 50:
                result.findings.append(self.finding(
                    "PERF_SCORE_POOR", url, f"Lighthouse performance score is {score}/100 ({m.get('strategy')}).",
                    evidence={**evidence_base, "performance_score": score, "opportunities": m.get("opportunities", [])[:5]},
                    confidence=0.9, method="measured", metric=score))
            elif score < 90:
                result.findings.append(self.finding(
                    "PERF_SCORE_NEEDS_IMPROVEMENT", url, f"Lighthouse performance score is {score}/100 ({m.get('strategy')}).",
                    evidence={**evidence_base, "performance_score": score, "opportunities": m.get("opportunities", [])[:5]},
                    confidence=0.9, method="measured", metric=score))
        lcp = m.get("lcp_ms")
        if lcp is not None and lcp > 2500:
            result.findings.append(self.finding(
                "LCP_POOR", url, f"Lab LCP is {lcp / 1000:.1f}s (good ≤ 2.5s).",
                evidence={**evidence_base, "lcp_ms": lcp, "field": m.get("field_data", {}).get("lcp_ms")},
                severity="HIGH" if lcp > 4000 else "MEDIUM", confidence=0.85, method="measured", metric=lcp))
        cls = m.get("cls")
        if cls is not None and cls > 0.1:
            result.findings.append(self.finding(
                "CLS_POOR", url, f"Lab CLS is {cls:.2f} (good ≤ 0.1).",
                evidence={**evidence_base, "cls": cls}, severity="HIGH" if cls > 0.25 else "MEDIUM",
                confidence=0.85, method="measured", metric=cls))
        inp = (m.get("field_data") or {}).get("inp_ms")
        if inp and inp.get("p75") and inp["p75"] > 200:
            result.findings.append(self.finding(
                "INP_POOR", url, f"Field INP p75 is {inp['p75']} ms (good ≤ 200 ms).",
                evidence={**evidence_base, "inp_field": inp}, severity="HIGH" if inp["p75"] > 500 else "MEDIUM",
                confidence=0.9, method="measured", metric=inp["p75"]))
        if m.get("render_blocking"):
            result.findings.append(self.finding(
                "RENDER_BLOCKING_RESOURCES", url, f"Lighthouse found {len(m['render_blocking'])} render-blocking resource(s).",
                evidence={**evidence_base, "resources": m["render_blocking"]}, confidence=0.9, method="measured",
                metric=len(m["render_blocking"])))
