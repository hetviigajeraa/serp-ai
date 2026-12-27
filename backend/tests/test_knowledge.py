import os

os.environ["EMBEDDER"] = "hashing"

from app.diagnosis.catalog import ISSUES
from app.knowledge.chunker import chunk_document, estimate_tokens
from app.knowledge.embedder import HashingEmbedder
from app.knowledge.mapping import ISSUE_DOCS
from app.knowledge.service import KnowledgeService
from app.knowledge.store import MemoryIndex


def test_chunk_ids_are_stable_and_sectioned():
    raw = "---\ntitle: T\npublisher: P\nsource_url: https://x.test\n---\n## A\nOne sentence.\n\n## B\nTwo sentence."
    meta, a = chunk_document(raw, "doc")
    _, b = chunk_document(raw, "doc")
    assert [c.chunk_id for c in a] == ["doc#01", "doc#02"] == [c.chunk_id for c in b]
    assert [c.content_hash for c in a] == [c.content_hash for c in b]
    assert meta.source_url == "https://x.test" and a[0].section == "A"


def test_frontmatter_required():
    import pytest
    with pytest.raises(ValueError):
        chunk_document("## A\ntext", "bad")


def test_corpus_loads_and_every_issue_has_valid_docs():
    kb = KnowledgeService()
    assert len(kb.docs) == 15 and len(kb.chunks) >= 50
    slugs = {d.slug for d in kb.docs}
    assert set(ISSUE_DOCS) == set(ISSUES)
    assert {s for v in ISSUE_DOCS.values() for s in v} <= slugs
    assert all(c.token_estimate <= 300 for c in kb.chunks)


def test_hashing_embedder_is_deterministic_and_normalised():
    e = HashingEmbedder()
    v1, v2 = e.embed(["canonical url"])[0], e.embed(["canonical url"])[0]
    assert v1 == v2 and abs(sum(x * x for x in v1) - 1) < 1e-6 and len(v1) == 384


def test_search_respects_doc_filter():
    kb = KnowledgeService()
    idx = MemoryIndex(kb.chunks, HashingEmbedder())
    hits = idx.search("duplicate pages preferred url", 5, ["canonical-urls"])
    assert hits and all(h.doc_slug == "canonical-urls" for h in hits)


def test_eval_runs_and_labels_embedder():
    r = KnowledgeService().evaluate(5, "hashing")
    assert r["n"] == 21 and 0 <= r["recall_at_k"] <= 1 and 0 <= r["mrr"] <= 1
    assert r["research_grade"] is False and r["embedder"] == "hashing-384"


def test_references_for_issues_use_mapped_docs():
    kb = KnowledgeService()
    issues = [{"code": "CANONICAL_MISSING", "title": ISSUES["CANONICAL_MISSING"].title, "why_it_matters": ISSUES["CANONICAL_MISSING"].why}]
    out = kb.references_for_issues(issues)["CANONICAL_MISSING"]
    assert out["references"] and {r["doc"] for r in out["references"]} == {"canonical-urls"}
    assert all(r["source_url"].startswith("http") for r in out["references"]) and out["backend"].startswith("memory")


def test_estimate_tokens():
    assert estimate_tokens("one two three") == 4
