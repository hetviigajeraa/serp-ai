"""End-to-end tests of crawler, agents, orchestration, recommendations and verification on a fake site."""
import asyncio

import pytest

from app.agents import KeywordIntelligenceAgent, OnPageSEOAgent, StructuralSEOAgent, TechnicalSEOAgent
from app.agents.base import AgentContext, Finding
from app.crawler.crawler import CrawlConfig, Crawler
from app.diagnosis.engine import deduplicate, diagnose
from app.knowledge.mapping import ISSUE_DOCS
from app.optimization.patcher import apply_operation, build_patch_bundle
from app.orchestrator.graph import Runtime, run_audit_graph
from app.verification.engine import verify_issue
from tests.fakesite import FakeFetcher, default_site


def run(coro):
    return asyncio.run(coro)


def crawl_site(fetcher=None, **kw):
    fetcher = fetcher or FakeFetcher()
    cfg = CrawlConfig(start_url="https://example.com/", rate_limit=0, **kw)
    return run(Crawler(fetcher, cfg).crawl())


def codes(result):
    return {(f.code, f.url) for f in result.findings}


class TestCrawler:
    def test_discovers_pages_robots_sitemap(self):
        crawl = crawl_site()
        urls = {p.url for p in crawl.pages}
        assert {"https://example.com/", "https://example.com/designs", "https://example.com/about",
                "https://example.com/blog/care-guide", "https://example.com/hidden"} <= urls
        assert crawl.robots["present"] and crawl.sitemap["found"]
        home = crawl.page_by_url("https://example.com/")
        assert home.title.startswith("Ink Studio") and home.h1 == ["Semi Permanent Tattoos"]
        assert home.canonical == "https://example.com/"
        assert crawl.page_by_url("https://example.com/hidden").from_sitemap
        assert crawl.https["redirects_to_https"] is True

    def test_redirect_chain_recorded(self):
        crawl = crawl_site()
        old = crawl.page_by_url("https://example.com/old-page")
        assert old.status_code == 404 and len(old.redirect_chain) == 2

    def test_max_pages_and_robots(self):
        site = default_site()
        site["https://example.com/"] = (200, {"content-type": "text/html"},
                                        site["https://example.com/"][2].replace('href="/about"', 'href="/private/x"'))
        crawl = crawl_site(FakeFetcher(site), max_pages=2)
        assert len(crawl.pages) == 2
        crawl2 = crawl_site(FakeFetcher(site))
        assert "https://example.com/private/x" in crawl2.blocked_by_robots

    def test_cancellation(self):
        ev = asyncio.Event()
        ev.set()
        fetcher = FakeFetcher()
        crawl = run(Crawler(fetcher, CrawlConfig(start_url="https://example.com/", rate_limit=0), cancel_event=ev).crawl())
        assert crawl.cancelled and crawl.pages == []


class TestAgents:
    def setup_method(self):
        self.crawl = crawl_site()
        self.ctx = AgentContext(crawl=self.crawl, fetcher=FakeFetcher(), options={})

    def test_technical(self):
        res = run(TechnicalSEOAgent().run(self.ctx))
        c = codes(res)
        assert res.status == "completed"
        assert ("HTTP_4XX_PAGE", "https://example.com/old-page") in c
        assert ("REDIRECT_CHAIN", "https://example.com/old-page") in c
        assert ("BROKEN_INTERNAL_LINK", "https://example.com/") in c
        assert ("BROKEN_EXTERNAL_LINK", "https://example.com/") in c
        assert ("NOINDEX_PAGE", "https://example.com/about") in c
        assert ("NOINDEX_IN_SITEMAP", "https://example.com/about") in c
        assert ("SITEMAP_INVALID_URL", "https://example.com/gone") in c
        assert ("MISSING_VIEWPORT", "https://example.com/designs") in c
        assert ("CANONICAL_MISSING", "https://example.com/designs") in c
        assert not any(code == "MISSING_LANG" and url == "https://example.com/" for code, url in c)

    def test_onpage(self):
        res = run(OnPageSEOAgent().run(self.ctx))
        c = codes(res)
        assert ("H1_MULTIPLE", "https://example.com/designs") in c
        assert ("HEADING_SKIP", "https://example.com/designs") in c
        assert ("IMG_ALT_MISSING", "https://example.com/") in c
        assert ("META_DESC_MISSING", "https://example.com/designs") in c
        assert ("META_DESC_LENGTH", "https://example.com/blog/care-guide") in c
        assert ("TITLE_TOO_SHORT", "https://example.com/designs") in c
        img = next(f for f in res.findings if f.code == "IMG_ALT_MISSING" and f.url == "https://example.com/")
        assert img.metric == 1 and "forearm_rose" in img.evidence["images"][0]["src"]
        # noindex page excluded from duplicate title comparison
        assert not any(f.code == "TITLE_DUPLICATE" for f in res.findings)

    def test_structural(self):
        res = run(StructuralSEOAgent().run(self.ctx))
        c = codes(res)
        assert ("ORPHAN_PAGE", "https://example.com/hidden") in c
        assert ("STRUCTURED_DATA_INVALID", "https://example.com/blog/care-guide") in c
        assert ("STRUCTURED_DATA_MISSING", "https://example.com/designs") in c
        assert res.metrics["nodes"] >= 4

    def test_keyword_no_fabricated_data(self):
        res = run(KeywordIntelligenceAgent().run(self.ctx))
        kws = res.metrics["keywords"]
        assert kws and all(v["estimated"] for v in kws.values())
        assert all("volume" not in str(v).lower() for v in kws.values())


class TestDiagnosis:
    def test_dedup_and_priority(self):
        f = Finding(code="TITLE_MISSING", agent="A2", category="on_page", title="t", description="d", url="https://example.com/", confidence=0.8)
        g = f.model_copy(update={"agent": "A1", "confidence": 0.9})
        merged = deduplicate([f, g])
        assert len(merged) == 1 and merged[0].confidence == 0.9 and merged[0].evidence["_detected_by"] == ["A1", "A2"]

    def test_full_pipeline_fallback_graph(self):
        events = []

        async def emit(e):
            events.append(e)

        rt = Runtime(fetcher=FakeFetcher(), emit=emit, allow_private=True)
        state, engine = run(run_audit_graph({"url": "https://example.com/", "max_pages": 20, "rate_limit": 0}, rt))
        diag = state["diagnosis"]
        issues = diag.metrics["issues"]
        recs = diag.metrics["recommendations"]
        assert len(state["agent_results"]) == 6
        assert issues and len(recs) == len(issues)
        scores = [i["priority_score"] for i in issues]
        assert scores == sorted(scores, reverse=True)
        for i in issues:
            p = i["priority"]
            w = p["weights"]
            assert p["score"] == pytest.approx(w["severity"] * p["severity"] + w["impact"] * p["impact"]
                                               + w["frequency"] * p["frequency"] + w["confidence"] * p["confidence"], abs=0.01)
            assert i["explanation"]["source"] == "rule"
            refs = i["explanation"].get("references", [])
            if ISSUE_DOCS.get(i["code"]):
                assert refs, f"{i['code']} should carry guideline references"
            assert all(r["source_url"].startswith("http") and r["passage"] for r in refs)
        assert diag.metrics["relations"], "related issues should be linked"
        assert 0 <= diag.metrics["health_score"] <= 100
        stages = [e.get("stage") for e in events if e["type"] == "stage"]
        assert stages[:4] == ["start", "validate", "crawl", "plan"] and "diagnose" in stages
        assert {e["agent"] for e in events if e["type"] == "agent"} >= {"A1", "A2", "A3", "A4", "A5", "A6", "A7"}
        # performance is reported unavailable, never invented
        a5 = next(r for r in state["agent_results"] if r.agent_code == "A5")
        assert all(not m["available"] for m in a5.metrics["measurements"].values())

    def test_ablation_variants(self):
        for variant in ("no_keyword_content", "no_orchestration", "no_explainability", "rule_based"):
            rt = Runtime(fetcher=FakeFetcher(), allow_private=True)
            state, _ = run(run_audit_graph({"url": "https://example.com/", "max_pages": 20, "rate_limit": 0, "variant": variant}, rt))
            statuses = {r.agent_code: r.status for r in state["agent_results"]}
            if variant == "no_keyword_content":
                assert statuses["A3"] == "skipped" and statuses["A4"] == "skipped"
            if variant == "no_explainability":
                assert all(i["explanation"]["source"] == "none" for i in state["diagnosis"].metrics["issues"])

    def test_cancel(self):
        rt = Runtime(fetcher=FakeFetcher(), allow_private=True)
        rt.cancel_event.set()
        from app.orchestrator.graph import Cancelled
        with pytest.raises(Cancelled):
            run(run_audit_graph({"url": "https://example.com/", "rate_limit": 0}, rt))


class TestRecommendationsAndVerification:
    def _audit(self, fetcher):
        rt = Runtime(fetcher=fetcher, allow_private=True)
        state, _ = run(run_audit_graph({"url": "https://example.com/", "max_pages": 20, "rate_limit": 0}, rt))
        return state

    def test_recommendations_grounded(self):
        state = self._audit(FakeFetcher())
        recs = {(r["code"], r["url"]): r for r in state["diagnosis"].metrics["recommendations"]}
        desc = recs[("META_DESC_MISSING", "https://example.com/designs")]
        assert desc["patch"]["operation"] == "set_meta_description" and desc["approval_required"]
        alt = recs[("IMG_ALT_MISSING", "https://example.com/")]
        assert alt["patch"]["images"][0]["alt"] == "Forearm rose"
        assert any("not from the image pixels" in n for n in alt["notes"])
        broken = recs[("BROKEN_INTERNAL_LINK", "https://example.com/")]
        assert "verified" in broken["proposed_state"] or "no verified replacement" in broken["proposed_state"]

    def test_verification_resolved_and_unresolved(self):
        fetcher = FakeFetcher()
        state = self._audit(fetcher)
        issues = {(i["code"], i["url"]): i for i in state["diagnosis"].metrics["issues"]}
        recs = {(r["code"], r["url"]): r for r in state["diagnosis"].metrics["recommendations"]}
        issue = issues[("META_DESC_MISSING", "https://example.com/designs")]
        out = run(verify_issue(issue, fetcher))
        assert out["status"] == "unresolved"
        # apply the approved correction to the fake site, then verify again
        status, headers, html = fetcher.site["https://example.com/designs"]
        fetcher.site["https://example.com/designs"] = (status, headers, apply_operation(html, recs[("META_DESC_MISSING", "https://example.com/designs")]["patch"]))
        out = run(verify_issue(issue, fetcher))
        assert out["status"] == "resolved"

    def test_verification_partial(self):
        fetcher = FakeFetcher()
        state = self._audit(fetcher)
        issue = next(i for i in state["diagnosis"].metrics["issues"] if i["code"] == "IMG_ALT_MISSING" and i["url"].endswith("/designs"))
        assert issue["metric"] == 2
        status, headers, html = fetcher.site["https://example.com/designs"]
        fetcher.site["https://example.com/designs"] = (status, headers, html.replace('<img src="/img/a.jpg">', '<img src="/img/a.jpg" alt="A">'))
        out = run(verify_issue(issue, fetcher))
        assert out["status"] == "partially_resolved"

    def test_patch_bundle(self):
        rec = {"code": "STRUCTURED_DATA_MISSING", "title": "x", "url": "u",
               "patch": {"operation": "insert_json_ld", "value": {"@context": "https://schema.org", "@type": "WebPage"}}}
        files = build_patch_bundle(rec, "<html><head><title>a</title></head><body></body></html>")
        assert any(n.endswith(".jsonld") for n in files) and any(n.endswith(".diff") for n in files)



class TestRateLimiting:
    """A site answering 429 must never be reported as having broken links."""

    def _site_with_limited_link(self):
        site = default_site()
        site["https://example.com/limited"] = (429, {"content-type": "text/html", "retry-after": "0"}, "")
        home_status, home_headers, home_body = site["https://example.com/"]
        site["https://example.com/"] = (home_status, home_headers, home_body.replace(
            "</body>", '<a href="/limited">Limited page</a></body>'))
        return site

    def test_429_links_are_unverified_not_broken(self, monkeypatch):
        import app.crawler.crawler as crawler_mod

        async def no_sleep(_):
            return None
        monkeypatch.setattr(crawler_mod.asyncio, "sleep", no_sleep)
        crawl = crawl_site(FakeFetcher(self._site_with_limited_link()))
        status = crawl.link_status.get("https://example.com/limited") or crawl.status_of("https://example.com/limited")
        assert status and status["status"] == 429 and status.get("unverified") is True
        agent = TechnicalSEOAgent()
        ctx = AgentContext(crawl=crawl, options={})
        res = run(agent.run(ctx))
        broken = [f for f in res.findings if f.code.startswith("BROKEN_") and "limited" in f.evidence.get("target", "")]
        assert broken == []

    def test_real_404_is_still_broken(self):
        crawl = crawl_site()
        res = run(TechnicalSEOAgent().run(AgentContext(crawl=crawl, options={})))
        assert any(f.code == "BROKEN_INTERNAL_LINK" for f in res.findings)


def test_pure_python_pagerank_matches_networkx():
    import networkx as nx
    from app.agents.structural import _pagerank
    G = nx.DiGraph([("a", "b"), ("b", "c"), ("c", "a"), ("d", "a"), ("e", "e")])
    G.add_node("lonely")
    ours, ref = _pagerank(G), nx.pagerank(G, alpha=0.85)
    assert abs(sum(ours.values()) - 1) < 1e-6
    for k in ref:
        assert ours[k] == pytest.approx(ref[k], abs=1e-3)
