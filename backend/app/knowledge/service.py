"""KnowledgeService: ingest, retrieve (pgvector with in-memory fallback) and evaluate."""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Optional

from app.core.config import BACKEND_DIR, get_settings
from app.knowledge.embedder import Embedder, HashingEmbedder, MiniLMEmbedder, create_embedder, minilm_available
from app.knowledge.mapping import docs_for_issue
from app.knowledge.store import Hit, MemoryIndex, PgStore, load_corpus

log = logging.getLogger("serp_ai.knowledge")
KNOWLEDGE_DIR = BACKEND_DIR / "knowledge"


def _embedder_named(model: Optional[str]) -> Embedder:
    if model and "MiniLM" in model:
        return MiniLMEmbedder()
    if model and model.startswith("hashing"):
        return HashingEmbedder()
    return create_embedder(get_settings().embedder)


class KnowledgeService:
    def __init__(self, directory: Path | None = None):
        self.dir = directory or KNOWLEDGE_DIR
        self.docs, self.chunks = load_corpus(self.dir / "sources")
        self._indexes: dict[str, MemoryIndex] = {}
        self._pg_state: Optional[dict] = None

    # ---- helpers
    def _memory(self, embedder: Embedder) -> MemoryIndex:
        if embedder.name not in self._indexes:
            self._indexes[embedder.name] = MemoryIndex(self.chunks, embedder)
        return self._indexes[embedder.name]

    def _store(self) -> Optional[PgStore]:
        try:
            from app.database.session import engine
            if engine.dialect.name != "postgresql":
                return None
            return PgStore(engine)
        except Exception:  # pragma: no cover
            return None

    def _db_counts(self) -> Optional[dict]:
        store = self._store()
        if not store:
            return None
        try:
            return store.counts()
        except Exception as e:  # tables/extension missing or DB unreachable
            self._pg_state = {"error": str(e).splitlines()[0][:200]}
            return None

    # ---- public API
    def status(self) -> dict:
        embedder = create_embedder(get_settings().embedder)
        db = self._db_counts()
        in_db = bool(db and db["embedded"] > 0)
        return {
            "corpus": {"documents": len(self.docs), "chunks": len(self.chunks),
                       "sources": [{"slug": d.slug, "title": d.title, "publisher": d.publisher, "source_url": d.source_url}
                                   for d in self.docs]},
            "embedder": {"name": embedder.name, "research_grade": embedder.research_grade,
                         "minilm_installed": minilm_available()},
            "database": db,
            "database_error": (self._pg_state or {}).get("error") if not db else None,
            "retrieval_backend": "pgvector" if in_db else "memory",
            "note": ("Notes are short paraphrases of public guidance; verify each source URL before citing it in the paper. "
                     + ("" if embedder.research_grade else
                        "The offline hashing embedder is a lexical baseline - install sentence-transformers for research results.")),
        }

    def ingest(self) -> dict:
        store = self._store()
        if not store:
            raise RuntimeError("Ingest needs PostgreSQL with pgvector (set DATABASE_URL to your Supabase connection string).")
        embedder = create_embedder(get_settings().embedder)
        store.ensure_schema()
        out = store.upsert(self.docs, self.chunks, embedder)
        out["research_grade"] = embedder.research_grade
        return out

    def retrieve_many(self, queries: list[tuple[str, Optional[list[str]]]], k: int = 3) -> tuple[list[list[Hit]], str]:
        """Retrieve for several (query, doc_filter) pairs. Returns (hits per query, backend label)."""
        db = self._db_counts()
        if db and db["embedded"] > 0:
            embedder = _embedder_named(db.get("embedding_model"))
            vecs = embedder.embed([q for q, _ in queries])
            store = self._store()
            try:
                return [store.search(v, k, f) for v, (_, f) in zip(vecs, queries)], f"pgvector · {embedder.name}"
            except Exception as e:
                log.warning("pgvector search failed, using in-memory index: %s", e)
        embedder = create_embedder(get_settings().embedder)
        idx = self._memory(embedder)
        return [idx.search(q, k, f) for q, f in queries], f"memory · {embedder.name}"

    def search(self, query: str, k: int = 5) -> dict:
        hits, backend = self.retrieve_many([(query, None)], k)
        return {"backend": backend, "hits": [h.as_dict() for h in hits[0]]}

    def references_for_issues(self, issues: list[dict], k: int = 2, min_similarity: float = 0.05) -> dict[str, dict]:
        """Retrieve guideline passages per issue type (one retrieval per distinct code, restricted to its mapped docs)."""
        by_code: dict[str, dict] = {}
        for i in issues:
            by_code.setdefault(i["code"], i)
        codes = [c for c in by_code if docs_for_issue(c) != []]
        if not codes:
            return {}
        queries = [(f"{by_code[c]['title']}. {by_code[c]['why_it_matters']}", docs_for_issue(c)) for c in codes]
        results, backend = self.retrieve_many(queries, k)
        docmap = {d.slug: d for d in self.docs}
        out: dict[str, dict] = {}
        for code, hits in zip(codes, results):
            refs = [{"doc": h.doc_slug, "title": docmap[h.doc_slug].title, "publisher": docmap[h.doc_slug].publisher,
                     "source_url": docmap[h.doc_slug].source_url, "section": h.section, "chunk_id": h.chunk_id,
                     "passage": h.content.split("\n", 1)[-1][:400], "similarity": round(h.similarity, 3)}
                    for h in hits if h.similarity >= min_similarity and h.doc_slug in docmap]
            out[code] = {"references": refs, "backend": backend}
        return out

    def evaluate(self, k: int = 5, embedder_kind: str | None = None, use_database: bool = False) -> dict:
        queries = json.loads((self.dir / "eval" / "queries.json").read_text(encoding="utf-8"))
        embedder = create_embedder(embedder_kind or get_settings().embedder)
        if use_database:
            db = self._db_counts()
            if not (db and db["embedded"]):
                raise RuntimeError("The knowledge base has not been ingested into the database yet.")
            embedder = _embedder_named(db.get("embedding_model"))
            store = self._store()
            search = lambda q, kk: store.search(embedder.embed([q])[0], kk)  # noqa: E731
            backend = "pgvector"
        else:
            idx = self._memory(embedder)
            search = lambda q, kk: idx.search(q, kk)  # noqa: E731
            backend = "memory"
        from app.knowledge.evaluate import evaluate_retrieval
        res = evaluate_retrieval(queries, search, k)
        res.update({"backend": backend, "embedder": embedder.name, "research_grade": embedder.research_grade})
        return res


@lru_cache(maxsize=1)
def get_knowledge() -> KnowledgeService:
    return KnowledgeService()
