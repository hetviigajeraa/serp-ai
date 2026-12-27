"""A3 — Content Analysis Agent."""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.analysis.text import content_hash, jaccard, semantic_similarity_matrix, shingles, tokenize

THIN_WORDS = 300
UTILITY_PATH = re.compile(r"/(contact|login|log-in|signin|sign-in|register|signup|cart|checkout|account|privacy|terms|cookie|legal|search|thank|404)", re.I)


def _parse_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(raw.replace("Z", "+0000") if fmt != "%Y-%m-%d" else raw[:10], fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class ContentAnalysisAgent(BaseAgent):
    code = "A3"
    name = "Content Analysis Agent"
    responsibility = "Content quality, duplication, structure and intent alignment"
    description = ("Measures thin content, exact and near-duplicate content (sentence embeddings or TF-IDF cosine), "
                   "keyword stuffing, structure and freshness. Content gaps and search-intent alignment are "
                   "AI-assisted (Gemini) and labeled as subjective assessments.")
    technologies = ["Python", "NLP", "Hugging Face sentence-transformers (optional)", "TF-IDF cosine", "Gemini (optional)"]

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:
        pages = [p for p in ctx.crawl.html_pages if p.is_indexable]
        now = datetime.now(timezone.utc)
        hashes: dict[str, list[str]] = {}
        for page in pages:
            url = page.url
            utility = bool(UTILITY_PATH.search(url))
            if page.word_count < THIN_WORDS and not utility and not page.render_note:
                result.findings.append(self.finding(
                    "THIN_CONTENT", url, f"The main content contains about {page.word_count} words (threshold {THIN_WORDS}).",
                    evidence={"word_count": page.word_count, "threshold": THIN_WORDS,
                              "excerpt": page.content_text[:300]},
                    confidence=0.75 if page.word_count >= 100 else 0.85, metric=page.word_count))
            if page.word_count >= 80:
                hashes.setdefault(content_hash(page.content_text), []).append(url)

            tokens = tokenize(page.content_text)
            if page.word_count >= 200 and tokens:
                term, count = Counter(tokens).most_common(1)[0]
                density = count / max(1, page.word_count)
                if density > 0.04 and count >= 15:
                    result.findings.append(self.finding(
                        "KEYWORD_STUFFING", url, f"'{term}' appears {count} times ({density:.1%} of all words).",
                        evidence={"term": term, "count": count, "density": round(density, 4), "word_count": page.word_count},
                        confidence=0.6, method="nlp", metric=round(density * 100, 2)))

            subheads = [h for h in page.headings if h["level"] >= 2]
            longest_para = max((len(p.split()) for p in page.paragraphs), default=0)
            if (page.word_count >= 600 and len(subheads) < 2) or longest_para > 250:
                result.findings.append(self.finding(
                    "POOR_CONTENT_STRUCTURE", url,
                    f"{page.word_count} words with {len(subheads)} subheading(s); longest paragraph {longest_para} words.",
                    evidence={"word_count": page.word_count, "subheadings": len(subheads), "longest_paragraph_words": longest_para},
                    confidence=0.7, metric=len(subheads)))

            modified = _parse_date(page.modified_date)
            if modified and (now - modified).days > 730:
                result.findings.append(self.finding(
                    "STALE_CONTENT", url, f"Declared modification date {modified.date()} is {(now - modified).days} days old.",
                    evidence={"declared_modified": page.modified_date, "age_days": (now - modified).days},
                    confidence=0.6, metric=(now - modified).days))
            result.tasks_completed += 1

        dup_urls: set[str] = set()
        for h, urls in hashes.items():
            if len(urls) > 1:
                for u in urls:
                    dup_urls.add(u)
                    result.findings.append(self.finding(
                        "DUPLICATE_CONTENT", u, f"The main content is identical to {len(urls) - 1} other page(s).",
                        evidence={"fingerprint": h[:16], "pages": urls}, related_urls=[x for x in urls if x != u],
                        confidence=0.95, metric=len(urls)))

        docs = {p.url: p.content_text for p in pages if p.word_count >= 100 and p.url not in dup_urls}
        if len(docs) > 1:
            sims, method = semantic_similarity_matrix(docs)
            result.metrics["similarity_method"] = method
            threshold = 0.92 if method.startswith("embeddings") else 0.85
            for (a, b), score in sims.items():
                if score < threshold:
                    continue
                jac = jaccard(shingles(docs[a]), shingles(docs[b]))
                if jac < 0.5 and score < 0.97:
                    continue
                for src, other in ((a, b), (b, a)):
                    result.findings.append(self.finding(
                        "NEAR_DUPLICATE_CONTENT", src, f"Content is {score:.0%} similar to {other}.",
                        evidence={"similar_to": other, "similarity": round(score, 3), "shingle_jaccard": round(jac, 3),
                                  "method": method}, related_urls=[other], element_key=other,
                        confidence=0.8, method="nlp", metric=round(score * 100, 1)))

        # AI-assisted subjective assessments
        ai = ctx.ai
        if ai is not None and getattr(ai, "available", False) and ctx.options.get("ai_enabled", True):
            limit = int(ctx.options.get("ai_content_pages", 5))
            candidates = sorted([p for p in pages if p.word_count >= 120], key=lambda p: (p.depth, -len(p.inlinks)))[:limit]
            for page in candidates:
                analysis = await ai.analyze_content(page.url, page.title, page.h1, [h["text"] for h in page.headings[:25]],
                                                    page.content_text[:6000])
                if not analysis:
                    continue
                result.metrics.setdefault("ai_content", {})[page.url] = analysis
                gaps = [g for g in analysis.get("missing_subtopics", []) if isinstance(g, str)][:8]
                if gaps:
                    result.findings.append(self.finding(
                        "CONTENT_GAP", page.url, f"AI review suggests {len(gaps)} subtopic(s) users may expect are not covered.",
                        evidence={"missing_subtopics": gaps, "ai_model": ai.model, "headings_reviewed": [h["text"] for h in page.headings[:15]],
                                  "note": "AI-assisted subjective assessment"},
                        confidence=0.55, method="ai", metric=len(gaps)))
                if analysis.get("intent_matches") is False:
                    result.findings.append(self.finding(
                        "INTENT_MISALIGNMENT", page.url,
                        f"AI review: likely intent is '{analysis.get('search_intent')}' but the page format may not match it.",
                        evidence={"likely_intent": analysis.get("search_intent"), "reason": analysis.get("intent_reason"),
                                  "ai_model": ai.model, "note": "AI-assisted subjective assessment"},
                        confidence=0.5, method="ai"))
        else:
            result.notes.append("AI-assisted content gap and intent checks skipped (Gemini not configured or disabled).")
