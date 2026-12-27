"""Data structures produced by the SERP AI crawler."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


TRANSIENT_STATUSES = {408, 425, 429, 502, 503, 504}


def is_transient(status, error) -> bool:
    """True when a check failed for a reason that says nothing about the link itself (rate limiting, timeouts)."""
    if status is not None:
        return status in TRANSIENT_STATUSES
    return bool(error) and str(error).startswith("request_failed")


@dataclass
class FetchResult:
    requested_url: str
    final_url: str
    status_code: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    content: bytes = b""
    redirect_chain: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    elapsed_ms: int = 0
    truncated: bool = False

    @property
    def content_type(self) -> str:
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    @property
    def is_html(self) -> bool:
        ct = self.content_type
        return ct in {"text/html", "application/xhtml+xml"} or (not ct and self.content[:200].lower().lstrip().startswith((b"<!doctype html", b"<html")))

    @property
    def text(self) -> str:
        charset = "utf-8"
        ct = self.headers.get("content-type", "")
        if "charset=" in ct:
            charset = ct.split("charset=")[-1].split(";")[0].strip() or "utf-8"
        try:
            return self.content.decode(charset, errors="replace")
        except LookupError:
            return self.content.decode("utf-8", errors="replace")

    @property
    def ok(self) -> bool:
        return self.error is None and self.status_code is not None and 200 <= self.status_code < 300


@dataclass
class PageData:
    url: str
    final_url: str
    status_code: int | None
    depth: int = 0
    content_type: str = ""
    redirect_chain: list[dict[str, Any]] = field(default_factory=list)
    fetch_error: str | None = None
    response_ms: int = 0
    html_size: int = 0
    truncated: bool = False
    is_html: bool = False

    title: str | None = None
    title_count: int = 0
    meta_description: str | None = None
    meta_description_count: int = 0
    meta_robots: str | None = None
    x_robots_tag: str | None = None
    canonical: str | None = None
    canonical_count: int = 0
    lang: str | None = None
    viewport: str | None = None
    charset: str | None = None
    headings: list[dict[str, Any]] = field(default_factory=list)
    h1: list[str] = field(default_factory=list)
    og: dict[str, str] = field(default_factory=dict)
    links: list[dict[str, Any]] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)
    head_blocking_scripts: list[str] = field(default_factory=list)
    stylesheets: list[str] = field(default_factory=list)
    mixed_content: list[str] = field(default_factory=list)
    json_ld: list[dict[str, Any]] = field(default_factory=list)
    microdata_types: list[str] = field(default_factory=list)
    text: str = ""
    content_text: str = ""
    paragraphs: list[str] = field(default_factory=list)
    word_count: int = 0
    modified_date: str | None = None
    snippets: dict[str, str] = field(default_factory=dict)
    render_note: str | None = None
    html: str = ""

    inlinks: list[str] = field(default_factory=list)
    parent: str | None = None
    from_sitemap: bool = False

    @property
    def is_indexable(self) -> bool:
        robots = f"{self.meta_robots or ''},{self.x_robots_tag or ''}".lower()
        return (
            self.status_code is not None
            and 200 <= self.status_code < 300
            and "noindex" not in robots
        )

    @property
    def internal_links(self) -> list[dict[str, Any]]:
        return [link for link in self.links if link.get("internal")]

    @property
    def external_links(self) -> list[dict[str, Any]]:
        return [link for link in self.links if not link.get("internal")]

    def to_dict(self, include_html: bool = False) -> dict[str, Any]:
        data = asdict(self)
        if not include_html:
            data.pop("html", None)
        data["text"] = self.text[:20000]
        data["content_text"] = self.content_text[:20000]
        return data


@dataclass
class CrawlResult:
    start_url: str
    final_start_url: str
    root_host: str
    pages: list[PageData] = field(default_factory=list)
    robots: dict[str, Any] = field(default_factory=dict)
    sitemap: dict[str, Any] = field(default_factory=dict)
    link_status: dict[str, dict[str, Any]] = field(default_factory=dict)
    https: dict[str, Any] = field(default_factory=dict)
    blocked_by_robots: list[str] = field(default_factory=list)
    skipped: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    cancelled: bool = False
    duration_ms: int = 0

    def page_by_url(self, url: str) -> PageData | None:
        for page in self.pages:
            if page.url == url or page.final_url == url:
                return page
        return None

    def status_of(self, url: str) -> dict[str, Any] | None:
        page = self.page_by_url(url)
        if page is not None:
            return {
                "status": page.status_code,
                "error": page.fetch_error,
                "final_url": page.final_url,
                "redirect_chain": page.redirect_chain,
                "unverified": is_transient(page.status_code, page.fetch_error),
            }
        return self.link_status.get(url)

    @property
    def html_pages(self) -> list[PageData]:
        return [p for p in self.pages if p.is_html and p.status_code and 200 <= p.status_code < 300]
