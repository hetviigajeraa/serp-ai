"""Centralized Gemini AI service (official google-genai SDK).

All prompts are grounded in structured evidence produced by the deterministic
agents. Outputs are validated with Pydantic; invalid outputs are discarded.
When no API key is configured the service reports `available = False` and every
caller falls back to deterministic logic (and labels its output accordingly).
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Optional, Type

from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings, get_settings

log = logging.getLogger("serp_ai.gemini")

SYSTEM_INSTRUCTION = (
    "You are the explainability layer of SERP AI, an SEO auditing platform. "
    "Use ONLY the evidence supplied in the prompt. Never invent HTML elements, HTTP status codes, performance metrics, "
    "keyword search volumes, rankings, traffic numbers or website content. If the evidence is insufficient, say so explicitly. "
    "Never promise or guarantee ranking improvements. Respond with valid JSON only, matching the requested schema."
)


class TitleReview(BaseModel):
    relevant: bool
    reason: str = Field(max_length=600)


class ContentAnalysis(BaseModel):
    search_intent: str
    intent_matches: bool
    intent_reason: str = Field(max_length=800)
    missing_subtopics: list[str] = Field(default_factory=list, max_length=10)
    quality_notes: list[str] = Field(default_factory=list, max_length=6)


class IssueExplanation(BaseModel):
    key: str
    summary: str = Field(max_length=700)
    why: str = Field(max_length=900)
    evidence_summary: str = Field(max_length=700)
    context: str = Field(default="", max_length=600)


class ExplanationBatch(BaseModel):
    explanations: list[IssueExplanation]


class CopySuggestion(BaseModel):
    text: str = Field(max_length=400)
    rationale: str = Field(max_length=500)
    evidence_used: list[str] = Field(default_factory=list, max_length=6)


class LLMOnlyIssue(BaseModel):
    code: str
    reason: str = Field(max_length=400)


class LLMOnlyAudit(BaseModel):
    issues: list[LLMOnlyIssue]


def _extract_json(text: str) -> Any:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).rstrip("`").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
        if m:
            return json.loads(m.group(1))
        raise


class AIService:
    def __init__(self, settings: Settings | None = None, api_key: str | None = None, model: str | None = None):
        self.settings = settings or get_settings()
        self.api_key = api_key if api_key is not None else self.settings.gemini_api_key
        self.model = model or self.settings.gemini_model
        self.timeout = self.settings.gemini_timeout
        self.usage = {"calls": 0, "failures": 0, "prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        self._client = None
        self._types = None
        self.init_error: Optional[str] = None
        self.last_error: Optional[str] = None
        if self.api_key:
            try:
                from google import genai  # type: ignore
                from google.genai import types  # type: ignore

                self._client = genai.Client(api_key=self.api_key)
                self._types = types
            except Exception as exc:
                self.init_error = f"google-genai SDK unavailable: {exc}"
                log.warning(self.init_error)

    @property
    def available(self) -> bool:
        return self._client is not None

    def status(self) -> dict:
        return {"configured": bool(self.api_key), "available": self.available, "model": self.model,
                "error": self.init_error, "last_error": self.last_error, "usage": dict(self.usage)}

    async def generate_json(self, prompt: str, schema: Type[BaseModel], *, retries: int = 3, temperature: float = 0.2) -> Optional[BaseModel]:
        if not self.available:
            return None
        types = self._types
        config = types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION, temperature=temperature,
                                             response_mime_type="application/json")
        last_error = None
        for attempt in range(retries + 1):
            try:
                self.usage["calls"] += 1
                response = await asyncio.wait_for(
                    asyncio.to_thread(self._client.models.generate_content, model=self.model, contents=prompt, config=config),
                    timeout=self.timeout)
                meta = getattr(response, "usage_metadata", None)
                if meta is not None:
                    self.usage["prompt_tokens"] += getattr(meta, "prompt_token_count", 0) or 0
                    self.usage["output_tokens"] += getattr(meta, "candidates_token_count", 0) or 0
                    self.usage["total_tokens"] += getattr(meta, "total_token_count", 0) or 0
                data = _extract_json(response.text or "")
                return schema.model_validate(data)
            except (ValidationError, json.JSONDecodeError) as exc:
                last_error = f"invalid structured output: {exc}"
            except asyncio.TimeoutError:
                last_error = "timeout"
            except Exception as exc:  # API errors, rate limits
                last_error = f"{type(exc).__name__}: {exc}"
                if any(m in str(exc) for m in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                    await asyncio.sleep(5 * (attempt + 1))
                    continue
            await asyncio.sleep(1.0 * (attempt + 1))
        self.usage["failures"] += 1
        self.last_error = self._clean(last_error)
        log.warning("Gemini call failed: %s", self.last_error)
        return None

    def _clean(self, text: str | None) -> str:
        """Short, key-free error text that is safe to show in the UI."""
        t = (text or "unknown error").replace(self.api_key or "\0", "[key]")
        return t[:300]

    # ---- task-specific helpers -------------------------------------------------
    async def review_title_relevance(self, title: str, content: str, url: str) -> Optional[dict]:
        prompt = (f"Decide whether this page title accurately reflects the page content.\nURL: {url}\nTITLE: {title}\n"
                  f"CONTENT EXCERPT:\n{content[:3000]}\n\nReturn JSON {{\"relevant\": bool, \"reason\": str}}.")
        out = await self.generate_json(prompt, TitleReview)
        return {**out.model_dump(), "source": "ai", "model": self.model} if out else None

    async def analyze_content(self, url: str, title: str | None, h1: list[str], headings: list[str], content: str) -> Optional[dict]:
        prompt = (
            "Assess this page's search intent and topical completeness using only the text below.\n"
            f"URL: {url}\nTITLE: {title}\nH1: {h1[:3]}\nHEADINGS: {headings}\nCONTENT:\n{content}\n\n"
            "Return JSON: {\"search_intent\": one of informational|commercial|transactional|navigational, "
            "\"intent_matches\": bool (does the page format serve that intent), \"intent_reason\": str, "
            "\"missing_subtopics\": [up to 6 short subtopics a searcher would expect but the content does not cover], "
            "\"quality_notes\": [up to 4 short notes]}. Base everything on the supplied text.")
        out = await self.generate_json(prompt, ContentAnalysis)
        return out.model_dump() if out else None

    async def explain_issues(self, issues: list[dict]) -> dict[str, dict]:
        if not issues:
            return {}
        payload = [{"key": i["key"], "issue": i["title"], "url": i["url"], "severity": i["severity"],
                    "description": i["description"], "evidence": {k: v for k, v in i["evidence"].items() if not k.startswith("_")},
                    "html_element": (i.get("html_element") or "")[:300], "related": [r["label"] for r in i.get("relations", [])][:4],
                    "general_importance": i["why_it_matters"],
                    "guidelines": [r["passage"] for r in (i.get("explanation", {}).get("references") or [])][:2]} for i in issues]
        prompt = ("Write a concise, page-specific explanation for each SEO issue below, grounded only in its evidence. "
                  "Where 'guidelines' passages are given you may rely on them for general background, but never claim more than they say.\n"
                  f"ISSUES:\n{json.dumps(payload, default=str)[:30000]}\n\n"
                  "Return JSON {\"explanations\": [{\"key\": same key, \"summary\": what is wrong on this page, "
                  "\"why\": why it matters for this specific page, \"evidence_summary\": which evidence shows it, "
                  "\"context\": how it relates to other listed issues or ''}]}.")
        out = await self.generate_json(prompt, ExplanationBatch)
        if not out:
            return {}
        valid_keys = {i["key"] for i in issues}
        return {e.key: {**e.model_dump(), "source": "ai", "model": self.model} for e in out.explanations if e.key in valid_keys}

    async def suggest_copy(self, kind: str, *, url: str, title: str | None, h1: list[str], content: str,
                           primary_keyword: str | None, constraints: str) -> Optional[dict]:
        prompt = (f"Write a {kind} for this page using only facts present in the content.\nURL: {url}\nCURRENT TITLE: {title}\n"
                  f"H1: {h1[:2]}\nESTIMATED MAIN TOPIC (from on-page text): {primary_keyword}\nCONTENT:\n{content[:4000]}\n"
                  f"CONSTRAINTS: {constraints}\nReturn JSON {{\"text\": str, \"rationale\": str, \"evidence_used\": [short quotes from content]}}.")
        out = await self.generate_json(prompt, CopySuggestion, temperature=0.4)
        return {**out.model_dump(), "source": "ai", "model": self.model} if out else None

    async def llm_only_audit(self, page_summary: dict, allowed_codes: list[str]) -> Optional[list[str]]:
        """Baseline for research evaluation: the LLM alone judges issues from a raw page summary."""
        prompt = ("You are auditing one web page for SEO problems. From the allowed issue codes, list the ones that apply.\n"
                  f"ALLOWED CODES: {allowed_codes}\nPAGE DATA:\n{json.dumps(page_summary, default=str)[:12000]}\n"
                  "Return JSON {\"issues\": [{\"code\": str, \"reason\": str}]}.")
        out = await self.generate_json(prompt, LLMOnlyAudit)
        if not out:
            return None
        return [i.code for i in out.issues if i.code in allowed_codes]
