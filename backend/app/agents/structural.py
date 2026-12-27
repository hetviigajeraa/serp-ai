"""A6 — Structural SEO Agent."""
from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlsplit

import networkx as nx

from app.agents.base import AgentContext, AgentResult, BaseAgent

REQUIRED_PROPS = {
    "Organization": [["name"], ["url"]],
    "WebSite": [["name"], ["url"]],
    "Article": [["headline"], ["datePublished"]],
    "BlogPosting": [["headline"], ["datePublished"]],
    "NewsArticle": [["headline"], ["datePublished"]],
    "Product": [["name"], ["offers", "review", "aggregateRating"]],
    "BreadcrumbList": [["itemListElement"]],
    "FAQPage": [["mainEntity"]],
    "LocalBusiness": [["name"], ["address"]],
    "Event": [["name"], ["startDate"], ["location"]],
    "Recipe": [["name"], ["image"]],
    "Person": [["name"]],
    "VideoObject": [["name"], ["thumbnailUrl"], ["uploadDate"]],
}


def validate_json_ld(item: dict) -> list[str]:
    errors = []
    if "_error" in item:
        return [item["_error"]]
    ctx = item.get("@context")
    if not ctx or "schema.org" not in str(ctx):
        errors.append("Missing or non-schema.org @context")
    types = item.get("@type")
    if not types:
        errors.append("Missing @type")
        return errors
    for t in types if isinstance(types, list) else [types]:
        for alternatives in REQUIRED_PROPS.get(str(t), []):
            if not any(item.get(a) not in (None, "", [], {}) for a in alternatives):
                errors.append(f"{t}: missing required property {' or '.join(alternatives)}")
    return errors


def _pagerank(G, damping: float = 0.85, iterations: int = 60, tol: float = 1e-9) -> dict:
    """Plain-Python PageRank (power iteration). networkx.pagerank needs SciPy, which is not a required dependency."""
    nodes = list(G.nodes)
    n = len(nodes)
    if n == 0:
        return {}
    if not G.number_of_edges():
        return {v: 1 / n for v in nodes}
    rank = {v: 1 / n for v in nodes}
    out_deg = {v: G.out_degree(v) for v in nodes}
    for _ in range(iterations):
        dangling = sum(rank[v] for v in nodes if out_deg[v] == 0)
        new = {v: (1 - damping) / n + damping * dangling / n for v in nodes}
        for v in nodes:
            if out_deg[v]:
                share = damping * rank[v] / out_deg[v]
                for w in G.successors(v):
                    new[w] += share
        diff = sum(abs(new[v] - rank[v]) for v in nodes)
        rank = new
        if diff < tol:
            break
    return rank


class StructuralSEOAgent(BaseAgent):
    code = "A6"
    name = "Structural SEO Agent"
    responsibility = "Internal link graph, site architecture, URLs and structured data"
    description = ("Builds the internal link graph with NetworkX to measure click depth, inlink distribution, "
                   "PageRank and orphan-page candidates; checks URL structure and validates JSON-LD structured data.")
    technologies = ["Python", "NetworkX", "BeautifulSoup", "schema.org validation rules"]

    async def analyze(self, ctx: AgentContext, result: AgentResult) -> None:
        crawl = ctx.crawl
        pages = crawl.html_pages
        verification = bool(ctx.options.get("verification"))
        G = nx.DiGraph()
        url_map = {}
        for p in pages:
            G.add_node(p.url)
            url_map[p.url] = p.url
            url_map[p.final_url] = p.url
        for p in pages:
            for link in p.internal_links:
                target = url_map.get(link["href"])
                if target and target != p.url:
                    G.add_edge(p.url, target)
        home = url_map.get(crawl.final_start_url) or url_map.get(crawl.start_url)

        depths = nx.single_source_shortest_path_length(G, home) if home in G else {}
        pagerank = _pagerank(G)
        in_deg = dict(G.in_degree())
        result.metrics.update({
            "nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
            "avg_inlinks": round(sum(in_deg.values()) / max(1, len(in_deg)), 2),
            "max_depth": max(depths.values()) if depths else None,
            "depth_distribution": {str(d): list(depths.values()).count(d) for d in sorted(set(depths.values()))},
            "top_pages_by_pagerank": sorted(({"url": u, "pagerank": round(s, 4), "inlinks": in_deg.get(u, 0)} for u, s in pagerank.items()),
                                            key=lambda x: x["pagerank"], reverse=True)[:10],
            "graph": {"nodes": [{"id": n, "depth": depths.get(n), "inlinks": in_deg.get(n, 0)} for n in list(G.nodes)[:300]],
                      "edges": [[a, b] for a, b in list(G.edges)[:1500]]},
        })

        sitemap_urls = set((crawl.sitemap or {}).get("urls") or [])
        for p in pages:
            url = p.url
            if not verification and G.number_of_nodes() > 2 and url != home and p.is_indexable:
                inl = in_deg.get(url, 0)
                if inl == 0:
                    result.findings.append(self.finding(
                        "ORPHAN_PAGE", url,
                        "No crawled page links to this URL" + (" (discovered via sitemap)." if url in sitemap_urls or p.from_sitemap else "."),
                        evidence={"inlinks": 0, "in_sitemap": url in sitemap_urls or p.from_sitemap,
                                  "pages_crawled": len(pages), "note": "Candidate — pages outside the crawl limit may link here."},
                        confidence=0.7 if crawl.skipped else 0.85))
                elif inl == 1 and len(pages) > 5:
                    result.findings.append(self.finding(
                        "LOW_INLINKS", url, "Only one crawled page links to this URL.",
                        evidence={"inlinks": 1, "linked_from": list(G.predecessors(url))}, confidence=0.75, metric=1))
                d = depths.get(url)
                if d is not None and d > 3:
                    result.findings.append(self.finding(
                        "DEEP_PAGE", url, f"The page is {d} clicks from the homepage.",
                        evidence={"click_depth": d, "path_from_home": nx.shortest_path(G, home, url)[:8]},
                        confidence=0.85, metric=d))

            parts = urlsplit(url)
            if len(url) > 100:
                result.findings.append(self.finding(
                    "URL_TOO_LONG", url, f"The URL is {len(url)} characters long.",
                    evidence={"length": len(url)}, confidence=0.9, metric=len(url)))
            problems = []
            if re.search(r"[A-Z]", parts.path):
                problems.append("uppercase characters")
            if "_" in parts.path:
                problems.append("underscores")
            if len(parse_qsl(parts.query)) > 2:
                problems.append(f"{len(parse_qsl(parts.query))} query parameters")
            if re.search(r"\.(php|aspx?|jsp)$", parts.path):
                problems.append("technology file extension")
            if problems:
                result.findings.append(self.finding(
                    "URL_UNFRIENDLY", url, f"URL contains {', '.join(problems)}.",
                    evidence={"path": parts.path, "query": parts.query, "problems": problems}, confidence=0.8))

            if p.is_indexable:
                if not p.json_ld and not p.microdata_types:
                    result.findings.append(self.finding(
                        "STRUCTURED_DATA_MISSING", url, "No JSON-LD or microdata structured data was found.",
                        evidence={"json_ld_blocks": 0, "microdata_types": []}, confidence=0.9))
                else:
                    errors = []
                    for item in p.json_ld:
                        for e in validate_json_ld(item):
                            errors.append({"type": item.get("@type"), "error": e})
                    if errors:
                        result.findings.append(self.finding(
                            "STRUCTURED_DATA_INVALID", url, f"{len(errors)} structured data problem(s): {errors[0]['error']}.",
                            evidence={"errors": errors[:15], "types": [i.get("@type") for i in p.json_ld]},
                            confidence=0.85, metric=len(errors)))
            result.tasks_completed += 1
