"""A2 — On-Page SEO Agent."""
from __future__ import annotations

from collections import defaultdict

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.analysis.text import tokenize

TITLE_MIN, TITLE_MAX = 30, 60
DESC_MIN, DESC_MAX = 70, 160


class OnPageSEOAgent(BaseAgent):
    code = "A2"
    name = "On-Page SEO Agent"
    responsibility = "Titles, meta descriptions, headings, images and on-page linking"
    description = ("Validates title tags, meta descriptions, heading hierarchy, H1 usage, image alt attributes, "
                   "internal linking and title-to-content relevance (NLP term overlap, optionally reviewed by Gemini).")
    technologies = ["Python", "BeautifulSoup", "NLP term overlap", "Gemini (optional)"]

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:
        pages = ctx.crawl.html_pages
        titles: dict[str, list[str]] = defaultdict(list)
        descs: dict[str, list[str]] = defaultdict(list)
        mismatch_candidates = []
        for page in pages:
            url = page.url
            if page.is_indexable:
                if page.title:
                    titles[page.title.strip().lower()].append(url)
                if page.meta_description:
                    descs[page.meta_description.strip().lower()].append(url)

            if not page.title:
                result.findings.append(self.finding(
                    "TITLE_MISSING", url, "The page has no title tag or the title is empty.",
                    evidence={"title_count": page.title_count, "element": page.snippets.get("title")},
                    html_element=page.snippets.get("title"), confidence=0.98))
            else:
                n = len(page.title)
                if n < TITLE_MIN:
                    result.findings.append(self.finding(
                        "TITLE_TOO_SHORT", url, f"The title is {n} characters (recommended ~{TITLE_MIN}-{TITLE_MAX}).",
                        evidence={"title": page.title, "length": n}, html_element=page.snippets.get("title"), confidence=0.9, metric=n))
                elif n > TITLE_MAX:
                    result.findings.append(self.finding(
                        "TITLE_TOO_LONG", url, f"The title is {n} characters and is likely to be truncated.",
                        evidence={"title": page.title, "length": n}, html_element=page.snippets.get("title"), confidence=0.85, metric=n))
            if page.title_count > 1:
                result.findings.append(self.finding(
                    "MULTIPLE_TITLE_TAGS", url, f"{page.title_count} <title> elements were found.",
                    evidence={"title_count": page.title_count}, confidence=0.95, metric=page.title_count))

            if not page.meta_description:
                result.findings.append(self.finding(
                    "META_DESC_MISSING", url, "No meta description was found.",
                    evidence={"meta_description_count": page.meta_description_count}, confidence=0.97))
            else:
                n = len(page.meta_description)
                if n < DESC_MIN or n > DESC_MAX:
                    result.findings.append(self.finding(
                        "META_DESC_LENGTH", url, f"The meta description is {n} characters (recommended ~{DESC_MIN}-{DESC_MAX}).",
                        evidence={"meta_description": page.meta_description, "length": n},
                        html_element=page.snippets.get("meta_description"), confidence=0.85, metric=n))

            if not page.h1:
                result.findings.append(self.finding(
                    "H1_MISSING", url, "The page has no H1 heading.",
                    evidence={"headings": [h["text"] for h in page.headings[:8]]}, confidence=0.95))
            elif len(page.h1) > 1:
                result.findings.append(self.finding(
                    "H1_MULTIPLE", url, f"The page has {len(page.h1)} H1 headings.",
                    evidence={"h1": page.h1[:10]}, confidence=0.9, metric=len(page.h1)))

            skips = []
            prev = 0
            for h in page.headings:
                if prev and h["level"] > prev + 1:
                    skips.append({"from": f"H{prev}", "to": f"H{h['level']}", "heading": h["text"][:120], "html": h["html"]})
                prev = h["level"]
            if skips:
                result.findings.append(self.finding(
                    "HEADING_SKIP", url, f"Heading levels are skipped {len(skips)} time(s), e.g. {skips[0]['from']} → {skips[0]['to']}.",
                    evidence={"skips": skips[:10], "outline": [f"H{h['level']}: {h['text'][:80]}" for h in page.headings[:30]]},
                    html_element=skips[0]["html"], confidence=0.9, metric=len(skips)))

            missing_alt = [img for img in page.images if not img["has_alt_attr"]]
            if missing_alt:
                result.findings.append(self.finding(
                    "IMG_ALT_MISSING", url, f"{len(missing_alt)} of {len(page.images)} images have no alt attribute.",
                    evidence={"images": [{"src": i["src"], "html": i["html"], "caption": i.get("caption")} for i in missing_alt[:25]],
                              "total_images": len(page.images)},
                    html_element=missing_alt[0]["html"], confidence=0.97, metric=len(missing_alt)))

            internal_targets = {l["href"] for l in page.internal_links if l["href"] != url}
            if len(internal_targets) < 3:
                result.findings.append(self.finding(
                    "FEW_INTERNAL_LINKS", url, f"The page links to only {len(internal_targets)} other internal page(s).",
                    evidence={"internal_links": sorted(internal_targets)[:10]}, confidence=0.8, metric=len(internal_targets)))

            if not any(k in page.og for k in ("og:title", "og:description")):
                result.findings.append(self.finding(
                    "OG_TAGS_MISSING", url, "No og:title or og:description tags were found.",
                    evidence={"og": page.og}, confidence=0.9))

            if page.title and page.word_count >= 150:
                t_tokens = set(tokenize(page.title))
                c_tokens = set(tokenize(page.content_text))
                if len(t_tokens) >= 2:
                    overlap = len(t_tokens & c_tokens) / len(t_tokens)
                    if overlap < 0.34:
                        mismatch_candidates.append((page, overlap, sorted(t_tokens - c_tokens)))
            result.tasks_completed += 1

        for title, urls in titles.items():
            if len(urls) > 1:
                for u in urls:
                    result.findings.append(self.finding(
                        "TITLE_DUPLICATE", u, f"This title is shared by {len(urls)} pages.",
                        evidence={"title": title, "pages": urls[:20]}, related_urls=[x for x in urls if x != u][:20],
                        confidence=0.95, metric=len(urls)))
        for desc, urls in descs.items():
            if len(urls) > 1:
                for u in urls:
                    result.findings.append(self.finding(
                        "META_DESC_DUPLICATE", u, f"This meta description is shared by {len(urls)} pages.",
                        evidence={"meta_description": desc[:300], "pages": urls[:20]},
                        related_urls=[x for x in urls if x != u][:20], confidence=0.95, metric=len(urls)))

        for page, overlap, missing in mismatch_candidates:
            evidence = {"title": page.title, "term_overlap": round(overlap, 2), "title_terms_absent_from_content": missing[:10],
                        "method_note": "Share of title terms that appear in the main content (NLP)."}
            method, confidence = "nlp", 0.6
            if ctx.ai is not None and getattr(ctx.ai, "available", False) and ctx.options.get("ai_enabled", True):
                review = await ctx.ai.review_title_relevance(page.title, page.content_text[:3000], page.url)
                if review:
                    evidence["ai_assessment"] = review
                    if review.get("relevant") is True:
                        continue
                    confidence = 0.7
            result.findings.append(self.finding(
                "TITLE_CONTENT_MISMATCH", page.url,
                f"Only {int(overlap * 100)}% of the title's terms appear in the page content.",
                evidence=evidence, html_element=page.snippets.get("title"), confidence=confidence, method=method))
