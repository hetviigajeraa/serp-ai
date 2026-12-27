"""Performance measurement via Google PageSpeed Insights API or local Lighthouse CLI.

Only real measurements are returned. When neither tool is available the
service reports an explicit "unavailable" status — it never invents numbers.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings

PSI_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


def normalize_lighthouse(lhr: dict[str, Any], source: str, field: dict | None = None) -> dict[str, Any]:
    audits = lhr.get("audits", {})
    perf = (lhr.get("categories", {}).get("performance") or {}).get("score")

    def num(audit_id: str):
        v = (audits.get(audit_id) or {}).get("numericValue")
        return round(v, 3) if isinstance(v, (int, float)) else None

    opportunities = []
    for aid, a in audits.items():
        details = a.get("details") or {}
        if details.get("type") == "opportunity" and (a.get("score") is not None and a.get("score") < 0.9):
            opportunities.append({"id": aid, "title": a.get("title"), "savings_ms": details.get("overallSavingsMs"),
                                  "savings_bytes": details.get("overallSavingsBytes"), "display": a.get("displayValue")})
    opportunities.sort(key=lambda o: o.get("savings_ms") or 0, reverse=True)
    rb = audits.get("render-blocking-resources", {}).get("details", {}).get("items", []) or []
    diagnostics = []
    for aid in ("dom-size", "bootup-time", "mainthread-work-breakdown", "total-byte-weight", "uses-long-cache-ttl"):
        a = audits.get(aid)
        if a and a.get("score") is not None and a.get("score") < 0.9:
            diagnostics.append({"id": aid, "title": a.get("title"), "display": a.get("displayValue")})
    return {
        "available": True,
        "source": source,
        "strategy": (lhr.get("configSettings") or {}).get("formFactor", "mobile"),
        "performance_score": round(perf * 100) if isinstance(perf, (int, float)) else None,
        "lcp_ms": num("largest-contentful-paint"),
        "cls": num("cumulative-layout-shift"),
        "fcp_ms": num("first-contentful-paint"),
        "tbt_ms": num("total-blocking-time"),
        "speed_index_ms": num("speed-index"),
        "opportunities": opportunities[:8],
        "diagnostics": diagnostics,
        "render_blocking": [{"url": i.get("url"), "wasted_ms": i.get("wastedMs")} for i in rb[:15]],
        "field_data": field or {},
        "fetch_time": lhr.get("fetchTime"),
    }


def parse_field_data(data: dict) -> dict:
    metrics = (data.get("loadingExperience") or {}).get("metrics") or {}
    out = {}
    mapping = {"LARGEST_CONTENTFUL_PAINT_MS": "lcp_ms", "INTERACTION_TO_NEXT_PAINT": "inp_ms",
               "CUMULATIVE_LAYOUT_SHIFT_SCORE": "cls_x100"}
    for key, name in mapping.items():
        m = metrics.get(key)
        if m and "percentile" in m:
            out[name] = {"p75": m["percentile"], "category": m.get("category")}
    if out:
        out["origin_fallback"] = (data.get("loadingExperience") or {}).get("origin_fallback", False)
    return out


class PerformanceService:
    def __init__(self, settings: Settings | None = None, api_key: str | None = None):
        self.settings = settings or get_settings()
        self.api_key = api_key if api_key is not None else self.settings.pagespeed_api_key
        self.lighthouse = shutil.which(self.settings.lighthouse_path) if self.settings.lighthouse_path else None

    @property
    def available(self) -> bool:
        return bool(self.api_key) or bool(self.lighthouse)

    def describe(self) -> dict:
        return {"pagespeed_api": bool(self.api_key), "lighthouse_cli": bool(self.lighthouse)}

    async def measure(self, url: str, strategy: str = "mobile") -> dict[str, Any]:
        errors = []
        if self.api_key:
            try:
                return await self._pagespeed(url, strategy)
            except Exception as exc:
                errors.append(f"PageSpeed Insights: {type(exc).__name__}: {str(exc)[:200]}")
        if self.lighthouse:
            try:
                return await self._lighthouse(url, strategy)
            except Exception as exc:
                errors.append(f"Lighthouse CLI: {type(exc).__name__}: {str(exc)[:200]}")
        reason = "; ".join(errors) if errors else "No PageSpeed API key configured and Lighthouse CLI not found."
        return {"available": False, "reason": reason}

    async def _pagespeed(self, url: str, strategy: str) -> dict[str, Any]:
        import httpx

        params = {"url": url, "strategy": strategy, "category": "performance", "key": self.api_key}
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.get(PSI_ENDPOINT, params=params)
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        lhr = data.get("lighthouseResult") or {}
        return normalize_lighthouse(lhr, "pagespeed_insights", parse_field_data(data))

    async def _lighthouse(self, url: str, strategy: str) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.json"
            args = [self.lighthouse, url, "--output=json", f"--output-path={out}", "--only-categories=performance",
                    "--quiet", "--chrome-flags=--headless=new --no-sandbox"]
            if strategy == "desktop":
                args.append("--preset=desktop")
            proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
            except asyncio.TimeoutError:
                proc.kill()
                raise RuntimeError("Lighthouse timed out")
            if proc.returncode != 0 or not out.exists():
                raise RuntimeError(stderr.decode(errors="replace")[-300:])
            lhr = json.loads(out.read_text(encoding="utf-8"))
        return normalize_lighthouse(lhr, "lighthouse_cli")
