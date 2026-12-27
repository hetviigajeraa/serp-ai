"""AIService behaviour with a stubbed Gemini client (no network)."""
import asyncio
import json
from types import SimpleNamespace

from app.services.gemini import AIService


class _Models:
    def __init__(self, replies):
        self.replies = list(replies)

    def generate_content(self, model, contents, config):
        text = self.replies.pop(0)
        return SimpleNamespace(text=text, usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5, total_token_count=15))


def _service(replies):
    ai = AIService(api_key="")
    ai._client = SimpleNamespace(models=_Models(replies))
    ai._types = SimpleNamespace(GenerateContentConfig=lambda **kw: kw)
    return ai


def test_unconfigured_is_unavailable():
    ai = AIService(api_key="")
    assert not ai.available
    assert asyncio.run(ai.analyze_content("u", "t", [], [], "x")) is None


def test_explanations_validated_and_keys_filtered():
    issues = [{"key": "k1", "title": "Missing title", "url": "u", "severity": "HIGH", "description": "d",
               "evidence": {"a": 1}, "why_it_matters": "w"}]
    reply = json.dumps({"explanations": [
        {"key": "k1", "summary": "s", "why": "w", "evidence_summary": "e", "context": ""},
        {"key": "invented", "summary": "s", "why": "w", "evidence_summary": "e"}]})
    ai = _service([reply])
    out = asyncio.run(ai.explain_issues(issues))
    assert set(out) == {"k1"} and out["k1"]["source"] == "ai"
    assert ai.usage["total_tokens"] == 15


def test_invalid_output_retried_then_dropped():
    ai = _service(["not json", "{\"relevant\": \"maybe\"}", "```json\n{\"relevant\": true, \"reason\": \"ok\"}\n```"])
    out = asyncio.run(ai.review_title_relevance("t", "c", "u"))
    assert out["relevant"] is True
    ai2 = _service(["nope", "nope", "nope"])
    assert asyncio.run(ai2.review_title_relevance("t", "c", "u")) is None
    assert ai2.usage["failures"] == 1
