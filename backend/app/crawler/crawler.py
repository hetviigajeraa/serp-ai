"""Bounded, polite, SSRF-safe website crawler."""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Protocol
from urllib.parse import urlsplit, urlunsplit

from app.core.security import UnsafeURLError, normalize_url, same_site
from app.crawler.models import CrawlResult, FetchResult, PageData, is_transient
from app.crawler.parser import parse_page
from app.crawler.robots import RobotsPolicy, robots_url_for
from app.crawler.sitemap import MAX_SITEMAP_FILES, parse_sitemap

ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]
NON_HTML_EXT = re.compile(r"\.(jpg|jpeg|png|gif|webp|avif|svg|ico|pdf|zip|gz|rar|mp4|mp3|webm|mov|avi|css|js|json|xml|txt|woff2?|ttf|eot|docx?|xlsx?|pptx?)$", re.I)


class Fetcher(Protocol):
    async def fetch(self, url: str, *, method: str = "GET", retries: int = 2, max_bytes: int | None = None) -> FetchResult: ...
    async def head_or_get(self, url: str) -> FetchResult: ...


@dataclass
class CrawlConfig:
    start_url: str
    max_pages: int = 50
    max_depth: int = 3
    include_patterns: list[str] = field(default_factory=list)
    exclude_patterns: list[str] = field(default_factory=list)
    respect_robots: bool = True
    rate_limit: float = 0.3
    concurrency: int = 4
    check_links: bool = True
    max_link_checks: int = 150
    use_sitemap: bool = True
    seed_urls: list[str] = field(default_factory=list)  # verification mode: crawl exactly these
    user_agent: str = "SERP-AI-Bot/1.0"
    check_https_redirect: bool = True


class Crawler:
    def __init__(self, fetcher: Fetcher, config: CrawlConfig, *, progress: ProgressCallback | None = None,
                 cancel_event: asyncio.Event | None = None):
        self.fetcher = fetcher
        self.config = config
        self.progress = progress
        self.cancel_event = cancel_event or asyncio.Event()
        self._include = [re.compile(p) for p in config.include_patterns if p.strip()]
        self._exclude = [re.compile(p) for p in config.exclude_patterns if p.strip()]
        self._last_request = 0.0
        self._rate_lock = asyncio.Lock()
        self._slow = 1.0  # grows when the site answers 429 (Too Many Requests)

    async def _emit(self, event: dict[str, Any]) -> None:
        if self.progress:
            try:
                await self.progress(event)
            except Exception:  # progress reporting must never break crawling
                pass

    async def _polite(self) -> None:
        async with self._rate_lock:
            wait = self.config.rate_limit * self._slow - (time.monotonic() - self._last_request)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request = time.monotonic()

    def _in_scope(self, url: str, root_host: str) -> bool:
        if not same_site(url, root_host):
            return False
        path = urlsplit(url).path
        if NON_HTML_EXT.search(path):
            return False
        if self._include and not any(p.search(url) for p in self._include):
            return False
        if any(p.search(url) for p in self._exclude):
            return False
        return True

    async def crawl(self) -> CrawlResult:
        started = time.perf_counter()
        cfg = self.config
        start = normalize_url(cfg.start_url)
        await self._emit({"type": "crawl_started", "url": start})

        first = await self.fetcher.fetch(start)
        if first.error and first.error.startswith(("blocked", "invalid_url")):
            raise UnsafeURLError(first.error)
        final_start = first.final_url if not first.error else start
        root_host = (urlsplit(final_start).hostname or "").lower()
        result = CrawlResult(start_url=start, final_start_url=final_start, root_host=root_host)

        # robots.txt
        robots_res = await self.fetcher.fetch(robots_url_for(final_start), retries=1, max_bytes=500_000)
        robots = RobotsPolicy(robots_res.text if robots_res.ok else None,
                              robots_res.status_code if not robots_res.error else None, cfg.user_agent)
        result.robots = robots.to_dict()
        result.robots["error"] = robots_res.error
        result.robots["url"] = robots_url_for(final_start)
        await self._emit({"type": "robots", "present": robots.present, "status": robots_res.status_code})

        # Sitemaps
        sitemap_urls: list[str] = []
        sitemap_info: dict[str, Any] = {"checked": [], "found": False, "urls": [], "errors": [], "lastmod": {}}
        if cfg.use_sitemap and not cfg.seed_urls:
            candidates = list(dict.fromkeys(robots.sitemaps + [urlunsplit((urlsplit(final_start).scheme, urlsplit(final_start).netloc, "/sitemap.xml", "", ""))]))
            processed = 0
            while candidates and processed < MAX_SITEMAP_FILES and not self.cancel_event.is_set():
                sm_url = candidates.pop(0)
                processed += 1
                res = await self.fetcher.fetch(sm_url, retries=1, max_bytes=10_000_000)
                entry = {"url": sm_url, "status": res.status_code, "error": res.error}
                if res.ok:
                    parsed = parse_sitemap(res.content, sm_url)
                    entry["type"] = parsed["type"]
                    if parsed["type"] == "index":
                        candidates.extend(parsed["sitemaps"])
                        sitemap_info["found"] = True
                    elif parsed["type"] == "urlset":
                        sitemap_info["found"] = True
                        for u in parsed["urls"]:
                            try:
                                sitemap_urls.append(normalize_url(u))
                            except UnsafeURLError:
                                sitemap_info["errors"].append(f"Invalid URL in sitemap: {u[:200]}")
                        sitemap_info["lastmod"].update(parsed["lastmod"])
                    else:
                        sitemap_info["errors"].append(f"{sm_url}: {parsed.get('error')}")
                sitemap_info["checked"].append(entry)
            sitemap_urls = list(dict.fromkeys(sitemap_urls))
            sitemap_info["urls"] = sitemap_urls
        result.sitemap = sitemap_info
        await self._emit({"type": "sitemap", "found": sitemap_info["found"], "urls": len(sitemap_urls)})

        # BFS
        queue: list[tuple[str, int, str | None]] = []
        enqueued: set[str] = set()
        sitemap_set = set(sitemap_urls)

        def enqueue(url: str, depth: int, parent: str | None) -> None:
            if url in enqueued:
                return
            enqueued.add(url)
            queue.append((url, depth, parent))

        if cfg.seed_urls:
            for s in cfg.seed_urls:
                enqueue(normalize_url(s), 0, None)
            max_depth = 0
        else:
            enqueue(start, 0, None)
            max_depth = cfg.max_depth
            # sitemap URLs are enqueued once link discovery is exhausted (link structure first)
        first_fetch_cache = {start: first}
        pages: list[PageData] = []
        sem = asyncio.Semaphore(max(1, cfg.concurrency))
        max_pages = len(cfg.seed_urls) if cfg.seed_urls else cfg.max_pages
        sitemap_added = False

        async def process(url: str, depth: int, parent: str | None) -> PageData | None:
            if self.cancel_event.is_set():
                return None
            if cfg.respect_robots and not robots.allowed(url) and not cfg.seed_urls:
                result.blocked_by_robots.append(url)
                return None
            async with sem:
                fetched = first_fetch_cache.pop(url, None)
                if fetched is None:
                    await self._polite()
                    fetched = await self.fetcher.fetch(url)
            page = parse_page(fetched, depth=depth, root_host=root_host)
            page.parent = parent
            page.from_sitemap = url in sitemap_set or page.final_url in sitemap_set
            return page

        while queue and len(pages) < max_pages and not self.cancel_event.is_set():
            remaining = max_pages - len(pages)
            batch = queue[:remaining]
            del queue[:remaining]
            results = await asyncio.gather(*(process(u, d, p) for u, d, p in batch))
            for page in results:
                if page is None:
                    continue
                pages.append(page)
                await self._emit({"type": "page_crawled", "url": page.url, "status": page.status_code,
                                  "depth": page.depth, "processed": len(pages), "discovered": len(enqueued),
                                  "title": page.title})
                if page.depth < max_depth and page.is_html:
                    for link in page.internal_links:
                        if self._in_scope(link["href"], root_host):
                            enqueue(link["href"], page.depth + 1, page.url)
            if not queue and not sitemap_added and not cfg.seed_urls:
                sitemap_added = True
                for u in sitemap_urls:
                    if self._in_scope(u, root_host):
                        enqueue(u, 1, None)

        for url, depth, _ in queue:
            result.skipped.append({"url": url, "depth": depth, "reason": "max_pages_reached"})
        result.cancelled = self.cancel_event.is_set()

        # Inlinks graph
        by_url = {p.url: p for p in pages}
        by_url.update({p.final_url: p for p in pages})
        for p in pages:
            for link in p.internal_links:
                target = by_url.get(link["href"])
                if target is not None and target is not p and p.url not in target.inlinks:
                    target.inlinks.append(p.url)
        result.pages = pages

        # Link status checks for targets not crawled
        if cfg.check_links and not self.cancel_event.is_set():
            to_check: list[str] = []
            for p in pages:
                for link in p.links:
                    href = link["href"]
                    if href in by_url or href in to_check:
                        continue
                    if link["internal"] and cfg.respect_robots and not robots.allowed(href):
                        continue
                    to_check.append(href)
            # sitemap URLs that were not crawled are also validated (sitemap health)
            for u in sitemap_urls[:50]:
                if u not in by_url and u not in to_check:
                    to_check.append(u)
            internal_first = sorted(to_check, key=lambda u: 0 if same_site(u, root_host) else 1)[: cfg.max_link_checks]
            await self._emit({"type": "link_check_started", "count": len(internal_first)})

            async def check(u: str) -> None:
                res = None
                for attempt in range(3):
                    async with sem:
                        await self._polite()
                        res = await self.fetcher.head_or_get(u)
                    if not is_transient(res.status_code, res.error):
                        break
                    if res.status_code == 429:  # the site asked us to slow down - do so for everything that follows
                        self._slow = min(self._slow * 2, 10.0)
                    await asyncio.sleep(min(1.5 * (attempt + 1) * self._slow, 12.0))
                unverified = is_transient(res.status_code, res.error)
                result.link_status[u] = {"status": res.status_code, "error": res.error, "final_url": res.final_url,
                                         "redirect_chain": res.redirect_chain, "unverified": unverified}
            await asyncio.gather(*(check(u) for u in internal_first))

        # HTTPS checks
        result.https = {"start_scheme": urlsplit(final_start).scheme}
        if cfg.check_https_redirect and not cfg.seed_urls and final_start.startswith("https://"):
            http_url = "http://" + final_start[len("https://"):]
            res = await self.fetcher.fetch(http_url, method="HEAD", retries=1)
            result.https.update({"http_url": http_url, "http_status": res.status_code,
                                 "http_final_url": res.final_url, "http_error": res.error,
                                 "redirects_to_https": res.final_url.startswith("https://") if not res.error else None})

        result.duration_ms = int((time.perf_counter() - started) * 1000)
        await self._emit({"type": "crawl_finished", "pages": len(pages), "duration_ms": result.duration_ms,
                          "cancelled": result.cancelled})
        return result
