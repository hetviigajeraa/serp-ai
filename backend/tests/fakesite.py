"""An in-memory website used by tests (no network access needed)."""
from __future__ import annotations

from urllib.parse import urljoin

from app.core.security import normalize_url
from app.crawler.models import FetchResult

LONG_TEXT = " ".join(
    f"Semi permanent tattoos last about two weeks and are applied with a gentle plant based ink. Sentence {i} explains care, application and removal steps for sensitive skin."
    for i in range(40))

HOME = f"""<!doctype html><html lang="en"><head><title>Ink Studio | Semi Permanent Tattoos</title>
<meta name="description" content="Plant-based semi permanent tattoos that last two weeks. Browse designs, learn how to apply them and read care tips.">
<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="canonical" href="https://example.com/">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"Ink Studio","url":"https://example.com/"}}</script>
</head><body><nav><a href="/designs">Designs</a><a href="/about">About</a><a href="/blog/care-guide">Care</a><a href="/old-page">Old</a></nav>
<main><h1>Semi Permanent Tattoos</h1><p>{LONG_TEXT}</p><h2>Why plant ink</h2><p>{LONG_TEXT}</p>
<img src="/img/hero-dragon-design.jpg" alt="Dragon design"><img src="/img/forearm_rose.png">
<a href="https://external.example.org/dead">source</a></main></body></html>"""

DESIGNS = """<!doctype html><html><head><title>Designs</title></head><body><h1>Designs</h1><h1>More designs</h1>
<h4>Skipped level</h4><p>Short page with few words about our tattoo designs collection here.</p>
<img src="/img/a.jpg"><img src="/img/b.jpg"><a href="/">Home</a></body></html>"""

ABOUT = f"""<!doctype html><html lang="en"><head><title>Designs</title><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width"></head><body><h1>About us</h1><p>{LONG_TEXT}</p><a href="/">Home</a></body></html>"""

CARE = f"""<!doctype html><html lang="en"><head><title>Tattoo care guide for semi permanent tattoos | Ink Studio</title>
<meta name="viewport" content="width=device-width"><link rel="canonical" href="https://example.com/blog/care-guide">
<meta name="description" content="Short.">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Article"}}</script></head>
<body><h1>Care guide</h1><p>{LONG_TEXT}</p><a href="/">Home</a><a href="/designs">Designs</a></body></html>"""

ORPHAN = f"""<!doctype html><html lang="en"><head><title>Hidden landing page for orphan testing purposes</title></head>
<body><h1>Hidden</h1><p>{LONG_TEXT}</p></body></html>"""

ROBOTS = "User-agent: *\nDisallow: /private\nSitemap: https://example.com/sitemap.xml\n"
SITEMAP = """<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://example.com/</loc></url><url><loc>https://example.com/about</loc></url>
<url><loc>https://example.com/hidden</loc></url><url><loc>https://example.com/gone</loc></url></urlset>"""


def default_site() -> dict:
    html = {"content-type": "text/html; charset=utf-8"}
    return {
        "https://example.com/": (200, html, HOME),
        "https://example.com/designs": (200, html, DESIGNS),
        "https://example.com/about": (200, html, ABOUT),
        "https://example.com/blog/care-guide": (200, html, CARE),
        "https://example.com/hidden": (200, html, ORPHAN),
        "https://example.com/old-page": (301, {"location": "/old-2"}, ""),
        "https://example.com/old-2": (301, {"location": "/missing"}, ""),
        "https://example.com/missing": (404, html, "<html><body>Not found</body></html>"),
        "https://example.com/gone": (410, html, ""),
        "https://example.com/robots.txt": (200, {"content-type": "text/plain"}, ROBOTS),
        "https://example.com/sitemap.xml": (200, {"content-type": "application/xml"}, SITEMAP),
        "http://example.com/": (301, {"location": "https://example.com/"}, ""),
        "https://external.example.org/dead": (404, html, ""),
    }


class FakeFetcher:
    def __init__(self, site: dict | None = None):
        self.site = site if site is not None else default_site()
        self.requests: list[tuple[str, str]] = []

    async def fetch(self, url, *, method="GET", retries=2, max_bytes=None):
        current = normalize_url(url)
        chain, seen = [], set()
        for _ in range(10):
            self.requests.append((method, current))
            if current in seen:
                return FetchResult(url, current, redirect_chain=chain, error="redirect_loop")
            seen.add(current)
            entry = self.site.get(current)
            if entry is None:
                return FetchResult(url, current, status_code=404, headers={"content-type": "text/html"}, content=b"", redirect_chain=chain)
            status, headers, body = entry
            if status in (301, 302, 307, 308) and "location" in headers:
                chain.append({"url": current, "status": status})
                current = normalize_url(urljoin(current, headers["location"]))
                continue
            return FetchResult(url, current, status_code=status, headers=dict(headers),
                               content=b"" if method == "HEAD" else body.encode(), redirect_chain=chain)
        return FetchResult(url, current, redirect_chain=chain, error="too_many_redirects")

    async def head_or_get(self, url):
        return await self.fetch(url, method="HEAD")

    async def aclose(self):
        pass
