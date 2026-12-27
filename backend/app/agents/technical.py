"""A1 — Technical SEO Agent."""
from __future__ import annotations

from collections import defaultdict

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.core.security import url_key


def _is_error(status: dict | None) -> bool:
    if not status or status.get("unverified"):
        return False  # rate-limited / timed-out checks prove nothing about the link
    code = status.get("status")
    if status.get("error") and not str(status.get("error")).startswith("blocked"):
        return True
    return code is not None and code >= 400


class TechnicalSEOAgent(BaseAgent):
    code = "A1"
    name = "Technical SEO Agent"
    responsibility = "Crawlability, indexability and HTTP health"
    description = ("Checks HTTP status codes, broken links, redirect chains and loops, robots.txt, XML sitemaps, "
                   "canonical tags, noindex directives, duplicate URL variants and HTTPS configuration.")
    technologies = ["Python", "HTTPX", "BeautifulSoup", "urllib.robotparser", "lxml"]

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:
        crawl = ctx.crawl
        home = crawl.final_start_url
        verification = bool(ctx.options.get("verification"))

        # ---- site-level checks ----
        if not verification:
            robots = crawl.robots or {}
            if not robots.get("present"):
                result.findings.append(self.finding(
                    "ROBOTS_TXT_MISSING", robots.get("url", home),
                    f"robots.txt returned {robots.get('status') or robots.get('error') or 'no response'}.",
                    evidence={"robots_url": robots.get("url"), "status": robots.get("status"), "error": robots.get("error")},
                    confidence=0.95))
            elif robots.get("blocks_everything"):
                result.findings.append(self.finding(
                    "ROBOTS_BLOCKS_ALL", robots.get("url", home),
                    "robots.txt disallows the site root for all crawlers.",
                    evidence={"robots_txt_excerpt": robots.get("content", "")[:800]}, confidence=0.95))
            sm = crawl.sitemap or {}
            if ctx.options.get("use_sitemap", True) and not sm.get("found"):
                result.findings.append(self.finding(
                    "SITEMAP_MISSING", home,
                    "No valid XML sitemap was found in robots.txt or at /sitemap.xml.",
                    evidence={"checked": sm.get("checked", []), "errors": sm.get("errors", [])}, confidence=0.9))
            for sm_url in (sm.get("urls") or [])[:300]:
                status = crawl.status_of(sm_url)
                if status is None:
                    continue
                bad = _is_error(status) or bool(status.get("redirect_chain"))
                page = crawl.page_by_url(sm_url)
                if bad:
                    result.findings.append(self.finding(
                        "SITEMAP_INVALID_URL", sm_url,
                        f"Sitemap lists this URL but it returned {status.get('status') or status.get('error')}"
                        + (" after redirects" if status.get("redirect_chain") else "") + ".",
                        evidence={"status": status.get("status"), "redirect_chain": status.get("redirect_chain"),
                                  "final_url": status.get("final_url")}, confidence=0.9))
                elif page is not None and not page.is_indexable and page.status_code and page.status_code < 300:
                    result.findings.append(self.finding(
                        "NOINDEX_IN_SITEMAP", sm_url, "This URL is in the sitemap but carries a noindex directive.",
                        evidence={"meta_robots": page.meta_robots, "x_robots_tag": page.x_robots_tag,
                                  "element": page.snippets.get("meta_robots")},
                        html_element=page.snippets.get("meta_robots"), confidence=0.95))
            https = crawl.https or {}
            if https.get("start_scheme") == "http":
                result.findings.append(self.finding(
                    "HTTPS_NOT_USED", home, "The site's homepage is served over plain HTTP.",
                    evidence={"final_url": home}, confidence=0.95))
            elif https.get("redirects_to_https") is False:
                result.findings.append(self.finding(
                    "HTTP_NOT_REDIRECTED", https.get("http_url", home),
                    f"{https.get('http_url')} returned {https.get('http_status')} without redirecting to HTTPS.",
                    evidence=https, confidence=0.85))

            # duplicate URL variants
            groups: dict[str, list] = defaultdict(list)
            for p in crawl.pages:
                if p.status_code and p.status_code < 300 and p.is_html:
                    groups[url_key(p.final_url)].append(p)
            for key, pages in groups.items():
                urls = sorted({p.final_url for p in pages})
                if len(urls) > 1:
                    canon = {p.canonical for p in pages if p.canonical}
                    if len(canon) == 1 and all(p.canonical for p in pages):
                        continue  # properly canonicalized
                    result.findings.append(self.finding(
                        "DUPLICATE_URL_VARIANT", urls[0],
                        f"{len(urls)} URL variants serve the same address pattern without a consistent canonical.",
                        evidence={"variants": urls, "canonicals": sorted(c for c in canon if c)},
                        related_urls=urls[1:], confidence=0.8, metric=len(urls)))

        # ---- page-level checks ----
        for page in crawl.pages:
            url = page.url
            status = page.status_code
            if page.fetch_error == "redirect_loop":
                result.findings.append(self.finding(
                    "REDIRECT_LOOP", url, "The URL redirects in a loop and never resolves.",
                    evidence={"redirect_chain": page.redirect_chain}, confidence=0.98))
                continue
            if status is not None and status >= 500:
                result.findings.append(self.finding(
                    "HTTP_5XX_PAGE", url, f"The page returned HTTP {status}.",
                    evidence={"status": status, "linked_from": page.inlinks[:10] or ([page.parent] if page.parent else [])},
                    confidence=0.95))
            elif status is not None and status >= 400 and status != 429:
                result.findings.append(self.finding(
                    "HTTP_4XX_PAGE", url, f"The page returned HTTP {status}.",
                    evidence={"status": status, "linked_from": page.inlinks[:10] or ([page.parent] if page.parent else [])},
                    severity="CRITICAL" if url == crawl.start_url else None, confidence=0.95))
            if len(page.redirect_chain) >= 2:
                hops = page.redirect_chain + [{"url": page.final_url, "status": status}]
                result.findings.append(self.finding(
                    "REDIRECT_CHAIN", url, f"Reaching the final URL takes {len(page.redirect_chain)} redirects.",
                    evidence={"chain": hops}, confidence=0.95, metric=len(page.redirect_chain)))
            if not page.is_html or not status or status >= 300:
                continue
            if page.canonical_count == 0:
                result.findings.append(self.finding(
                    "CANONICAL_MISSING", url, "No <link rel=\"canonical\"> tag was found in the page.",
                    evidence={"canonical_count": 0}, confidence=0.95))
            elif page.canonical_count > 1:
                result.findings.append(self.finding(
                    "CANONICAL_MULTIPLE", url, f"{page.canonical_count} canonical tags were found.",
                    evidence={"canonical_count": page.canonical_count, "first": page.snippets.get("canonical")},
                    html_element=page.snippets.get("canonical"), confidence=0.95, metric=page.canonical_count))
            if page.canonical and page.canonical not in (page.url, page.final_url):
                cstat = crawl.status_of(page.canonical)
                if cstat and (_is_error(cstat) or cstat.get("redirect_chain")):
                    result.findings.append(self.finding(
                        "CANONICAL_BROKEN", url,
                        f"The canonical points to {page.canonical}, which returned {cstat.get('status') or cstat.get('error')}"
                        + (" via redirects" if cstat.get("redirect_chain") else "") + ".",
                        evidence={"canonical": page.canonical, "target_status": cstat.get("status"),
                                  "target_redirects": cstat.get("redirect_chain")},
                        html_element=page.snippets.get("canonical"), confidence=0.9))
            robots_text = f"{page.meta_robots or ''} {page.x_robots_tag or ''}".lower()
            if "noindex" in robots_text:
                result.findings.append(self.finding(
                    "NOINDEX_PAGE", url, "The page tells search engines not to index it (noindex).",
                    evidence={"meta_robots": page.meta_robots, "x_robots_tag": page.x_robots_tag},
                    html_element=page.snippets.get("meta_robots"),
                    severity="CRITICAL" if url in (crawl.start_url, crawl.final_start_url) else None, confidence=0.98))
            if page.mixed_content:
                result.findings.append(self.finding(
                    "MIXED_CONTENT", url, f"{len(page.mixed_content)} resource(s) are loaded over insecure HTTP.",
                    evidence={"resources": page.mixed_content[:20]}, confidence=0.95, metric=len(page.mixed_content)))
            if not page.viewport:
                result.findings.append(self.finding(
                    "MISSING_VIEWPORT", url, "No viewport meta tag was found.", evidence={"viewport": None}, confidence=0.95))
            if not page.lang:
                result.findings.append(self.finding(
                    "MISSING_LANG", url, "The <html> element has no lang attribute.",
                    evidence={"html_open_tag": page.snippets.get("html_open")},
                    html_element=page.snippets.get("html_open"), confidence=0.95))

            # broken links on this page
            for link in page.links:
                target = link["href"]
                if target == url:
                    continue
                tstat = crawl.status_of(target)
                if not _is_error(tstat):
                    continue
                code = "BROKEN_INTERNAL_LINK" if link["internal"] else "BROKEN_EXTERNAL_LINK"
                result.findings.append(self.finding(
                    code, url,
                    f"Link to {target} returned {tstat.get('status') or tstat.get('error')}.",
                    evidence={"target": target, "anchor_text": link["text"], "target_status": tstat.get("status"),
                              "target_error": tstat.get("error")},
                    html_element=link.get("html"), element_key=target,
                    confidence=0.95 if tstat.get("status") else 0.75))
            result.tasks_completed += 1
