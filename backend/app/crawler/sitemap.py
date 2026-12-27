"""XML sitemap discovery and parsing (with safe XML parsing)."""
from __future__ import annotations

import gzip
import io

from lxml import etree

MAX_SITEMAP_URLS = 2000
MAX_SITEMAP_FILES = 10
MAX_DECOMPRESSED = 20_000_000


def _safe_parser() -> etree.XMLParser:
    return etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False, recover=True)


def decode_sitemap_bytes(content: bytes, url: str = "") -> bytes:
    if content[:2] == b"\x1f\x8b" or url.endswith(".gz"):
        with gzip.GzipFile(fileobj=io.BytesIO(content)) as gz:
            return gz.read(MAX_DECOMPRESSED)
    return content


def parse_sitemap(content: bytes, url: str = "") -> dict:
    """Return {"type": "urlset"|"index"|"invalid", "urls": [...], "sitemaps": [...], "lastmod": {url: date}}."""
    try:
        data = decode_sitemap_bytes(content, url)
        root = etree.fromstring(data, parser=_safe_parser())
    except Exception as exc:
        return {"type": "invalid", "urls": [], "sitemaps": [], "lastmod": {}, "error": str(exc)[:200]}
    if root is None:
        return {"type": "invalid", "urls": [], "sitemaps": [], "lastmod": {}, "error": "empty document"}
    tag = etree.QName(root).localname.lower()
    urls, sitemaps, lastmod = [], [], {}
    if tag == "sitemapindex":
        for loc in root.iter("{*}loc"):
            if loc.text and loc.text.strip():
                sitemaps.append(loc.text.strip())
        return {"type": "index", "urls": [], "sitemaps": sitemaps[:MAX_SITEMAP_FILES * 5], "lastmod": {}}
    if tag == "urlset":
        for url_el in root.iter("{*}url"):
            loc = url_el.find("{*}loc")
            if loc is not None and loc.text and loc.text.strip():
                u = loc.text.strip()
                urls.append(u)
                lm = url_el.find("{*}lastmod")
                if lm is not None and lm.text:
                    lastmod[u] = lm.text.strip()
            if len(urls) >= MAX_SITEMAP_URLS:
                break
        return {"type": "urlset", "urls": urls, "sitemaps": [], "lastmod": lastmod}
    return {"type": "invalid", "urls": [], "sitemaps": [], "lastmod": {}, "error": f"Unexpected root element <{tag}>"}
