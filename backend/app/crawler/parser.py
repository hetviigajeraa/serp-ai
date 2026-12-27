"""HTML feature extraction for SEO analysis."""
from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Comment

from app.core.security import normalize_link, same_site
from app.crawler.models import FetchResult, PageData

WS = re.compile(r"\s+")
SNIPPET_LIMIT = 400


def _clean(text: str | None) -> str:
    return WS.sub(" ", text or "").strip()


def _snippet(tag) -> str:
    if tag is None:
        return ""
    html = str(tag)
    return html if len(html) <= SNIPPET_LIMIT else html[:SNIPPET_LIMIT] + "…"


def _make_soup(html: str) -> BeautifulSoup:
    try:
        return BeautifulSoup(html, "lxml")
    except Exception:  # pragma: no cover - lxml missing
        return BeautifulSoup(html, "html.parser")


def parse_page(fetch: FetchResult, *, depth: int = 0, root_host: str | None = None, keep_html_bytes: int = 600_000) -> PageData:
    page = PageData(
        url=fetch.requested_url,
        final_url=fetch.final_url,
        status_code=fetch.status_code,
        depth=depth,
        content_type=fetch.content_type,
        redirect_chain=fetch.redirect_chain,
        fetch_error=fetch.error,
        response_ms=fetch.elapsed_ms,
        html_size=len(fetch.content),
        truncated=fetch.truncated,
        is_html=fetch.is_html,
        x_robots_tag=fetch.headers.get("x-robots-tag"),
    )
    if fetch.error or not fetch.is_html or not fetch.content:
        return page
    html = fetch.text
    page.html = html[:keep_html_bytes]
    host = root_host or (urlsplit(fetch.final_url).hostname or "")
    extract_features(page, html, base_url=fetch.final_url, root_host=host)
    return page


def extract_features(page: PageData, html: str, *, base_url: str, root_host: str) -> PageData:
    soup = _make_soup(html)
    head = soup.head or soup

    base_tag = soup.find("base", href=True)
    if base_tag:
        resolved = normalize_link(base_url, base_tag["href"])
        if resolved:
            base_url = resolved

    titles = soup.find_all("title")
    page.title_count = len(titles)
    if titles:
        page.title = _clean(titles[0].get_text()) or None
        page.snippets["title"] = _snippet(titles[0])

    descs = soup.find_all("meta", attrs={"name": re.compile(r"^description$", re.I)})
    page.meta_description_count = len(descs)
    if descs:
        page.meta_description = _clean(descs[0].get("content")) or None
        page.snippets["meta_description"] = _snippet(descs[0])

    robots = soup.find("meta", attrs={"name": re.compile(r"^(robots|googlebot)$", re.I)})
    if robots:
        page.meta_robots = _clean(robots.get("content")).lower()
        page.snippets["meta_robots"] = _snippet(robots)

    canonicals = [l for l in soup.find_all("link", href=True) if "canonical" in [r.lower() for r in (l.get("rel") or [])]]
    page.canonical_count = len(canonicals)
    if canonicals:
        page.canonical = normalize_link(base_url, canonicals[0]["href"])
        page.snippets["canonical"] = _snippet(canonicals[0])

    html_tag = soup.find("html")
    if html_tag is not None:
        page.lang = (html_tag.get("lang") or "").strip() or None
        page.snippets["html_open"] = re.sub(r">.*", ">", str(html_tag), count=1, flags=re.S)[:200]
    viewport = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    if viewport:
        page.viewport = viewport.get("content")
    charset = soup.find("meta", charset=True)
    if charset:
        page.charset = charset.get("charset")
    else:
        ct = soup.find("meta", attrs={"http-equiv": re.compile("content-type", re.I)})
        if ct and "charset=" in (ct.get("content") or ""):
            page.charset = ct["content"].split("charset=")[-1]

    for meta in soup.find_all("meta", attrs={"property": re.compile(r"^og:", re.I)}):
        page.og[meta["property"].lower()] = _clean(meta.get("content"))
    for key in ("article:modified_time", "og:updated_time"):
        meta = soup.find("meta", attrs={"property": key})
        if meta and meta.get("content"):
            page.modified_date = meta["content"]

    # Structured data
    for script in soup.find_all("script", attrs={"type": re.compile(r"application/ld\+json", re.I)}):
        raw = script.string or script.get_text() or ""
        try:
            data = json.loads(raw)
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict) and "@graph" in item and isinstance(item["@graph"], list):
                    for g in item["@graph"]:
                        if isinstance(g, dict):
                            g.setdefault("@context", item.get("@context"))
                            page.json_ld.append(g)
                elif isinstance(item, dict):
                    page.json_ld.append(item)
        except (json.JSONDecodeError, TypeError) as exc:
            page.json_ld.append({"_error": f"Invalid JSON-LD: {exc}", "_raw": raw[:300]})
    for item in page.json_ld:
        if not page.modified_date and isinstance(item, dict) and item.get("dateModified"):
            page.modified_date = str(item["dateModified"])
    page.microdata_types = sorted({t.get("itemtype") for t in soup.find_all(attrs={"itemtype": True})})

    # Head resources
    for script in head.find_all("script", src=True) if soup.head else []:
        if not script.has_attr("async") and not script.has_attr("defer") and (script.get("type") or "text/javascript") in ("text/javascript", "application/javascript", ""):
            resolved = normalize_link(base_url, script["src"])
            if resolved:
                page.head_blocking_scripts.append(resolved)
    for link in soup.find_all("link", href=True):
        if "stylesheet" in [r.lower() for r in (link.get("rel") or [])]:
            resolved = normalize_link(base_url, link["href"])
            if resolved:
                page.stylesheets.append(resolved)

    # Headings
    for tag in soup.find_all(re.compile(r"^h[1-6]$")):
        text = _clean(tag.get_text())
        level = int(tag.name[1])
        page.headings.append({"level": level, "text": text[:300], "html": _snippet(tag)})
        if level == 1:
            page.h1.append(text)
    first_h1 = soup.find("h1")
    if first_h1:
        page.snippets["h1"] = _snippet(first_h1)

    # Links
    seen = set()
    for a in soup.find_all("a", href=True):
        resolved = normalize_link(base_url, a["href"])
        if not resolved:
            continue
        rel = [r.lower() for r in (a.get("rel") or [])]
        key = (resolved, _clean(a.get_text())[:120])
        if key in seen:
            continue
        seen.add(key)
        page.links.append({
            "href": resolved,
            "raw_href": a["href"][:500],
            "text": _clean(a.get_text())[:200],
            "internal": same_site(resolved, root_host),
            "nofollow": "nofollow" in rel,
            "html": _snippet(a),
        })

    # Images
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        resolved = normalize_link(base_url, src) if src else None
        figure = img.find_parent("figure")
        caption = _clean(figure.find("figcaption").get_text()) if figure and figure.find("figcaption") else None
        page.images.append({
            "src": resolved or src,
            "raw_src": src[:500],
            "alt": img.get("alt") if img.has_attr("alt") else None,
            "has_alt_attr": img.has_attr("alt"),
            "title": img.get("title"),
            "width": img.get("width"),
            "height": img.get("height"),
            "loading": img.get("loading"),
            "srcset": bool(img.get("srcset")),
            "caption": caption,
            "html": _snippet(img),
        })

    # Mixed content
    if base_url.startswith("https://"):
        for tag, attr in (("img", "src"), ("script", "src"), ("link", "href"), ("iframe", "src")):
            for el in soup.find_all(tag, **{attr: True}):
                val = el.get(attr) or ""
                if val.startswith("http://") and (tag != "link" or "stylesheet" in (el.get("rel") or [])):
                    page.mixed_content.append(val[:300])

    # Text content
    for el in soup(["script", "style", "noscript", "template", "svg"]):
        el.decompose()
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    body = soup.body or soup
    page.text = _clean(body.get_text(" "))
    main = body.find("main") or body.find("article") or body.find(attrs={"role": "main"})
    container = main or body
    for el in container.find_all(["nav", "header", "footer", "aside", "form"]):
        el.decompose()
    page.paragraphs = [p for p in (_clean(x.get_text(" ")) for x in container.find_all(["p", "li"])) if len(p.split()) >= 5][:300]
    page.content_text = _clean(container.get_text(" "))
    page.word_count = len(re.findall(r"\b[\w'-]+\b", page.content_text))

    if page.word_count < 30 and soup.find(id=re.compile(r"^(root|app|__next|__nuxt)$")):
        page.render_note = ("Very little server-rendered text was found and a JavaScript app container exists. "
                            "This page is probably rendered client-side; content-based findings may be incomplete.")
    return page
