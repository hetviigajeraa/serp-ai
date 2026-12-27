"""Evidence-grounded recommendation generation.

Every recommendation carries original state, proposed state, reason, related
finding, confidence, approval requirement and verification method. Proposed
copy is derived from the page's own content (optionally refined by Gemini).
"""
from __future__ import annotations

import difflib
import json
import re
from typing import Any
from urllib.parse import unquote, urlsplit

from app.crawler.models import CrawlResult, PageData
from app.diagnosis.catalog import ISSUES


def _trim(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:-–— ")
    return cut + "…" if not cut.endswith((".", "!", "?")) else cut


def site_name(crawl: CrawlResult) -> str:
    home = crawl.page_by_url(crawl.final_start_url) or crawl.page_by_url(crawl.start_url)
    if home is not None:
        if home.og.get("og:site_name"):
            return home.og["og:site_name"]
        if home.title:
            parts = re.split(r"\s[|\-–—:]\s", home.title)
            return (parts[-1] if len(parts) > 1 else parts[0]).strip()[:40]
    host = urlsplit(crawl.final_start_url).hostname or ""
    return host.removeprefix("www.").split(".")[0].capitalize()


def propose_title(page: PageData, crawl: CrawlResult, primary_kw: str | None) -> str:
    brand = site_name(crawl)
    base = (page.h1[0] if page.h1 else "") or (page.title or "")
    if not base and primary_kw:
        base = primary_kw.title()
    if not base:
        path = unquote(urlsplit(page.url).path.strip("/").split("/")[-1] or "Home")
        base = re.sub(r"[-_]+", " ", path).title()
    if primary_kw and primary_kw.lower() not in base.lower() and len(base) + len(primary_kw) < 45:
        base = f"{primary_kw.title()} – {base}"
    if brand and brand.lower() not in base.lower() and len(base) + len(brand) + 3 <= 60:
        base = f"{base} | {brand}"
    return _trim(base, 60)


def propose_description(page: PageData) -> str:
    candidates = [p for p in page.paragraphs if 12 <= len(p.split()) <= 80]
    source = candidates[0] if candidates else (page.content_text or "")
    sentences = re.split(r"(?<=[.!?])\s+", source)
    out = ""
    for s in sentences:
        if len(out) + len(s) + 1 > 155:
            break
        out = f"{out} {s}".strip()
    return out if len(out) >= 70 else _trim(source, 155)


def alt_from_image(img: dict) -> tuple[str, str]:
    """Derive an alt text candidate from filename/caption/title. Never describes pixels."""
    if img.get("caption"):
        return _trim(img["caption"], 120), "figure caption"
    if img.get("title"):
        return _trim(img["title"], 120), "title attribute"
    name = unquote((img.get("src") or "").split("?")[0].rsplit("/", 1)[-1])
    name = re.sub(r"\.[a-z0-9]{2,5}$", "", name, flags=re.I)
    name = re.sub(r"[-_]+|\d{3,}|@\dx", " ", name).strip()
    if len(name) >= 3 and not re.fullmatch(r"(img|image|photo|dsc|pic)?\s*\d*", name, re.I):
        return name[:1].upper() + name[1:], "file name"
    return "", "none"


def json_ld_for(page: PageData, crawl: CrawlResult) -> dict:
    brand = site_name(crawl)
    is_home = page.url in (crawl.start_url, crawl.final_start_url)
    if is_home:
        return {"@context": "https://schema.org", "@graph": [
            {"@type": "Organization", "name": brand, "url": crawl.final_start_url},
            {"@type": "WebSite", "name": brand, "url": crawl.final_start_url}]}
    article_like = page.modified_date or re.search(r"/(blog|news|article|post)s?/", page.url)
    data = {"@context": "https://schema.org", "@type": "Article" if article_like else "WebPage",
            "url": page.final_url}
    if article_like:
        data["headline"] = _trim(page.h1[0] if page.h1 else (page.title or ""), 110)
        if page.modified_date:
            data["dateModified"] = page.modified_date
        data["publisher"] = {"@type": "Organization", "name": brand}
        data["_note"] = "Add datePublished and author from your CMS before publishing."
    else:
        data["name"] = page.title or (page.h1[0] if page.h1 else "")
        if page.meta_description:
            data["description"] = page.meta_description
    return data


def _patch(operation: str, **kw) -> dict:
    return {"operation": operation, **kw}


def generate_recommendation(issue: dict, crawl: CrawlResult, keywords: dict[str, Any] | None = None) -> dict[str, Any]:
    code = issue["code"]
    it = ISSUES[code]
    page = crawl.page_by_url(issue["url"])
    kw = ((keywords or {}).get(issue["url"]) or {})
    primary = kw.get("primary_keyword")
    ev = issue["evidence"]
    rec: dict[str, Any] = {
        "issue_key": issue["key"], "code": code, "url": issue["url"], "title": f"Fix: {it.title}",
        "original_state": None, "proposed_state": None, "proposal_type": "guidance", "patch": None,
        "reason": it.why, "confidence": issue["confidence"], "approval_required": True,
        "verification_method": it.verification, "source": "rule", "notes": [],
    }

    if code in ("TITLE_MISSING", "TITLE_TOO_SHORT", "TITLE_TOO_LONG", "TITLE_DUPLICATE", "PRIMARY_KEYWORD_NOT_IN_TITLE", "TITLE_CONTENT_MISMATCH") and page:
        new = propose_title(page, crawl, primary)
        rec.update(original_state=page.snippets.get("title") or "(no <title> element)",
                   proposed_state=f"<title>{new}</title>", proposal_type="html_patch",
                   patch=_patch("set_title", value=new),
                   reason=f"{it.why} Proposed from the page's H1/title" + (f" and its estimated main topic '{primary}'." if primary else "."),
                   confidence=min(issue["confidence"], 0.75))
    elif code in ("META_DESC_MISSING", "META_DESC_DUPLICATE", "META_DESC_LENGTH") and page:
        new = propose_description(page)
        if new:
            rec.update(original_state=page.snippets.get("meta_description") or "(no meta description)",
                       proposed_state=f'<meta name="description" content="{new}">', proposal_type="html_patch",
                       patch=_patch("set_meta_description", value=new),
                       reason=f"{it.why} Proposed text is taken from the page's own opening content.",
                       confidence=0.7)
        else:
            rec["notes"].append("The page has too little text to derive a description automatically.")
    elif code == "IMG_ALT_MISSING" and page:
        items = []
        for img in ev.get("images", [])[:25]:
            full = next((i for i in page.images if i["src"] == img["src"]), img)
            alt, basis = alt_from_image(full)
            items.append({"src": img["src"], "original": img.get("html"), "proposed_alt": alt, "basis": basis})
        rec.update(original_state="\n".join(i["original"] or "" for i in items[:5]),
                   proposed_state=json.dumps(items, indent=2), proposal_type="html_patch",
                   patch=_patch("set_image_alts", images=[{"src": i["src"], "alt": i["proposed_alt"]} for i in items if i["proposed_alt"]]),
                   confidence=0.5)
        rec["notes"].append("Alt suggestions are derived from file names/captions, not from the image pixels. Review each one; "
                            "use alt=\"\" for purely decorative images.")
    elif code == "BROKEN_INTERNAL_LINK" and page:
        target = ev.get("target", "")
        anchor = ev.get("anchor_text", "")
        candidates = []
        for p in crawl.html_pages:
            if p.url == target:
                continue
            score = max(difflib.SequenceMatcher(None, urlsplit(target).path, urlsplit(p.url).path).ratio(),
                        difflib.SequenceMatcher(None, anchor.lower(), (p.title or "").lower()).ratio() if anchor else 0)
            candidates.append((score, p.url))
        candidates.sort(reverse=True)
        if candidates and candidates[0][0] >= 0.6:
            best = candidates[0][1]
            rec.update(original_state=issue.get("html_element"), proposal_type="html_patch",
                       proposed_state=f'Replace href="{target}" with href="{best}" (verified 200 during this crawl)',
                       patch=_patch("replace_link", old=ev.get("target"), new=best), confidence=round(min(0.8, candidates[0][0]), 2))
        else:
            rec.update(original_state=issue.get("html_element"),
                       proposed_state=f"Remove the link or point it to a working page; no verified replacement for {target} was found.")
    elif code == "H1_MISSING" and page:
        new = page.title.split(" | ")[0] if page.title else (primary or "").title()
        if new:
            rec.update(original_state="(no <h1> element)", proposed_state=f"<h1>{new}</h1>", proposal_type="html_patch",
                       patch=_patch("insert_h1", value=new), confidence=0.6)
    elif code == "H1_MULTIPLE" and page:
        rec.update(original_state="\n".join(f"<h1>{h}</h1>" for h in page.h1[:5]),
                   proposed_state=f"<h1>{page.h1[0]}</h1>\n" + "\n".join(f"<h2>{h}</h2>" for h in page.h1[1:5]))
    elif code == "HEADING_SKIP" and page:
        outline, prev = [], 0
        for h in page.headings[:30]:
            lvl = h["level"] if not prev else min(h["level"], prev + 1)
            outline.append(f"{'  ' * (lvl - 1)}H{lvl}: {h['text'][:80]}")
            prev = lvl
        rec.update(original_state="\n".join(ev.get("outline", [])), proposed_state="\n".join(outline))
    elif code in ("CANONICAL_MISSING", "CANONICAL_BROKEN") and page:
        target = page.final_url
        rec.update(original_state=page.snippets.get("canonical") or "(no canonical tag)",
                   proposed_state=f'<link rel="canonical" href="{target}">', proposal_type="html_patch",
                   patch=_patch("set_canonical", value=target), confidence=0.8)
    elif code == "MISSING_VIEWPORT":
        rec.update(original_state="(no viewport meta tag)", proposal_type="html_patch",
                   proposed_state='<meta name="viewport" content="width=device-width, initial-scale=1">',
                   patch=_patch("insert_viewport"), confidence=0.9)
    elif code == "MISSING_LANG" and page:
        rec.update(original_state=page.snippets.get("html_open"), proposal_type="html_patch",
                   proposed_state='<html lang="en">  (replace "en" with the page language)',
                   patch=_patch("set_lang", value="en"), confidence=0.6)
        rec["notes"].append("Confirm the language code before applying.")
    elif code == "STRUCTURED_DATA_MISSING" and page:
        data = json_ld_for(page, crawl)
        clean = {k: v for k, v in data.items() if not k.startswith("_")}
        block = json.dumps(clean, indent=2)
        rec.update(original_state="(no structured data)", proposal_type="json_ld",
                   proposed_state=f'<script type="application/ld+json">\n{block}\n</script>',
                   patch=_patch("insert_json_ld", value=clean), confidence=0.65)
        if data.get("_note"):
            rec["notes"].append(data["_note"])
    elif code == "LARGE_IMAGE":
        src = ev.get("image", "")
        stem = re.sub(r"\.(jpe?g|png|gif|bmp)$", "", src.split("?")[0], flags=re.I)
        rec.update(original_state=f"{src} ({ev.get('bytes', 0) / 1024:.0f} KB)",
                   proposed_state=(f'<picture>\n  <source srcset="{stem}.avif" type="image/avif">\n  <source srcset="{stem}.webp" type="image/webp">\n'
                                   f'  <img src="{src}" loading="lazy" decoding="async" width="…" height="…" alt="…">\n</picture>'),
                   proposal_type="code")
        rec["notes"].append("Compress the image (target well under 200 KB), generate WebP/AVIF versions and responsive sizes.")
    elif code == "NOINDEX_PAGE":
        rec.update(original_state=issue.get("html_element") or ev.get("x_robots_tag"),
                   proposed_state='<meta name="robots" content="index, follow">  (only if this page should rank)')
        rec["notes"].append("Requires a business decision: some pages are intentionally noindex.")
    elif code == "THIN_CONTENT" and page:
        topics = kw.get("related_keyword_suggestions") or []
        rec.update(original_state=f"{page.word_count} words of main content",
                   proposed_state="Expand the page with sections on: " + (", ".join(topics) if topics else
                                   "the questions your visitors ask about this topic (no data-driven subtopics available)."))
    elif code == "CONTENT_GAP":
        rec.update(original_state="Current headings: " + "; ".join(ev.get("headings_reviewed", [])[:8]),
                   proposed_state="Add sections covering: " + "; ".join(ev.get("missing_subtopics", [])), source="ai")
    elif code == "REDIRECT_CHAIN":
        chain = ev.get("chain", [])
        rec.update(original_state=" → ".join(f"{h['url']} ({h.get('status')})" for h in chain),
                   proposed_state=f"Link/redirect directly to {chain[-1]['url'] if chain else 'the final URL'}")
    elif code == "STRUCTURED_DATA_INVALID":
        rec.update(original_state=json.dumps(ev.get("errors", [])[:5], indent=2),
                   proposed_state="Add the missing properties / fix syntax listed above, then validate with the Rich Results Test.")
    else:
        rec.update(original_state=issue.get("html_element") or issue["description"], proposed_state=it.fix)
    if rec["proposed_state"] is None:
        rec["proposed_state"] = it.fix
    return rec


async def refine_with_ai(rec: dict, issue: dict, crawl: CrawlResult, ai, keywords: dict | None) -> dict:
    """Optionally ask Gemini for better copy, keeping the deterministic proposal on failure."""
    if ai is None or not getattr(ai, "available", False) or rec.get("patch") is None:
        return rec
    page = crawl.page_by_url(issue["url"])
    if page is None:
        return rec
    primary = ((keywords or {}).get(issue["url"]) or {}).get("primary_keyword")
    op = rec["patch"]["operation"]
    if op == "set_title":
        out = await ai.suggest_copy("SEO title (30-60 characters, unique, no clickbait)", url=page.url, title=page.title,
                                    h1=page.h1, content=page.content_text, primary_keyword=primary, constraints="30-60 characters")
        if out and 15 <= len(out["text"]) <= 70:
            rec["patch"]["value"] = out["text"].strip()
            rec["proposed_state"] = f"<title>{out['text'].strip()}</title>"
            rec["source"] = "ai"
            rec["ai_rationale"] = out["rationale"]
            rec["ai_evidence"] = out.get("evidence_used", [])
    elif op == "set_meta_description":
        out = await ai.suggest_copy("meta description (70-160 characters)", url=page.url, title=page.title, h1=page.h1,
                                    content=page.content_text, primary_keyword=primary, constraints="70-160 characters, factual")
        if out and 50 <= len(out["text"]) <= 170:
            rec["patch"]["value"] = out["text"].strip()
            rec["proposed_state"] = f'<meta name="description" content="{out["text"].strip()}">'
            rec["source"] = "ai"
            rec["ai_rationale"] = out["rationale"]
            rec["ai_evidence"] = out.get("evidence_used", [])
    return rec
