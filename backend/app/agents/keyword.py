"""A4 — Keyword Intelligence Agent.

All keywords are *estimated from the site's own text*. No search volumes,
rankings or Google keyword data are produced or implied.
"""
from __future__ import annotations

from collections import Counter

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.analysis.text import BM25, candidate_terms, classify_intent, dict_cosine, tfidf_keywords, tfidf_vectors, tokenize


def _cluster(vectors: dict[str, dict[str, float]], threshold: float = 0.35) -> list[list[str]]:
    """Greedy single-pass clustering by cosine similarity to cluster centroids."""
    clusters: list[dict] = []
    for doc_id, vec in vectors.items():
        best, best_score = None, 0.0
        for c in clusters:
            s = dict_cosine(vec, c["centroid"])
            if s > best_score:
                best, best_score = c, s
        if best is not None and best_score >= threshold:
            best["members"].append(doc_id)
            for t, v in vec.items():
                best["centroid"][t] = best["centroid"].get(t, 0.0) + v
        else:
            clusters.append({"members": [doc_id], "centroid": dict(vec)})
    return [c["members"] for c in clusters]


class KeywordIntelligenceAgent(BaseAgent):
    code = "A4"
    name = "Keyword Intelligence Agent"
    responsibility = "Keyword extraction, intent, topic clusters and cannibalization"
    description = ("Extracts primary and secondary keywords with TF-IDF, scores pages with BM25, classifies search "
                   "intent, clusters topics and flags cannibalization candidates. Keywords are estimates from on-page "
                   "text only — no search volume or ranking data is fabricated.")
    technologies = ["Python", "TF-IDF", "BM25", "Topic clustering", "Gemini (optional intent)"]

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:
        pages = [p for p in ctx.crawl.html_pages if p.is_indexable and p.word_count >= 50]
        if not pages:
            result.notes.append("No indexable pages with enough text for keyword analysis.")
            return
        weighted = {}
        for p in pages:
            head = " ".join([p.title or "", " ".join(p.h1)] * 3 + [h["text"] for h in p.headings])
            weighted[p.url] = f"{head} {p.content_text[:20000]}"
        keywords = tfidf_keywords(weighted, top_k=12)
        corpus_tokens = {p.url: tokenize(weighted[p.url]) for p in pages}
        bm25 = BM25(corpus_tokens)
        vectors = tfidf_vectors({p.url: p.content_text for p in pages})
        clusters = _cluster(vectors)

        per_page = {}
        primary_of = {}
        for p in pages:
            kws = keywords.get(p.url, [])
            if not kws:
                continue
            primary = kws[0][0]
            primary_of[p.url] = primary
            intent = classify_intent(f"{p.title or ''} {' '.join(p.h1)} {p.content_text[:4000]}")
            per_page[p.url] = {
                "primary_keyword": primary,
                "secondary_keywords": [k for k, _ in kws[1:6]],
                "semantic_keywords": [k for k, _ in kws[6:12]],
                "scores": {k: s for k, s in kws},
                "intent": intent,
                "estimated": True,
            }
            title_l = (p.title or "").lower()
            h1_l = " ".join(p.h1).lower()
            primary_tokens = primary.split()
            if p.title and not all(t in title_l for t in primary_tokens):
                result.findings.append(self.finding(
                    "PRIMARY_KEYWORD_NOT_IN_TITLE", p.url,
                    f"The estimated primary topic term '{primary}' does not appear in the title.",
                    evidence={"primary_keyword": primary, "title": p.title, "estimated": True,
                              "top_terms": [k for k, _ in kws[:5]]},
                    html_element=p.snippets.get("title"), confidence=0.55, method="nlp"))
            if p.h1 and not all(t in h1_l for t in primary_tokens):
                result.findings.append(self.finding(
                    "PRIMARY_KEYWORD_NOT_IN_H1", p.url,
                    f"The estimated primary topic term '{primary}' does not appear in the H1.",
                    evidence={"primary_keyword": primary, "h1": p.h1[:3], "estimated": True},
                    html_element=p.snippets.get("h1"), confidence=0.5, method="nlp"))
            result.tasks_completed += 1

        # Cannibalization: same primary keyword, BM25 ranks both near the top, content fairly similar
        by_primary: dict[str, list[str]] = {}
        for url, kw in primary_of.items():
            by_primary.setdefault(kw, []).append(url)
        flagged = set()
        for kw, urls in by_primary.items():
            if len(urls) < 2:
                continue
            ranking = bm25.rank(tokenize(kw))
            top = [d for d, s in ranking if s > 0][: max(3, len(urls))]
            competing = [u for u in urls if u in top]
            if len(competing) < 2:
                continue
            for u in competing:
                others = [o for o in competing if o != u]
                sim = max(dict_cosine(vectors.get(u, {}), vectors.get(o, {})) for o in others)
                if sim < 0.3 or (u, kw) in flagged:
                    continue
                flagged.add((u, kw))
                result.findings.append(self.finding(
                    "KEYWORD_CANNIBALIZATION", u,
                    f"{len(competing)} pages appear to target '{kw}' (estimated from on-page text).",
                    evidence={"keyword": kw, "competing_pages": competing,
                              "bm25_scores": {d: round(s, 3) for d, s in ranking if d in competing},
                              "max_content_similarity": round(sim, 3), "estimated": True},
                    related_urls=others, element_key=kw, confidence=0.55, method="nlp"))

        # Topic coverage opportunities: terms common in a cluster but absent from a member page
        opportunities = {}
        for members in clusters:
            if len(members) < 2:
                continue
            cluster_terms = Counter()
            for m in members:
                cluster_terms.update(set(k for k, _ in keywords.get(m, [])))
            for m in members:
                own = set(candidate_terms(weighted[m]))
                missing = [t for t, c in cluster_terms.most_common(20) if c >= 2 and t not in own][:6]
                if missing:
                    opportunities[m] = missing
                    if m in per_page:
                        per_page[m]["related_keyword_suggestions"] = missing

        result.metrics.update({
            "keywords": per_page,
            "clusters": [{"id": i, "pages": c, "label": primary_of.get(c[0], "")} for i, c in enumerate(clusters)],
            "topic_opportunities": opportunities,
            "disclaimer": "Keywords are estimated from on-page text using TF-IDF/BM25. No search volume or ranking data.",
        })
        ctx.shared["keywords"] = per_page
