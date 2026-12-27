"""Corpus loading, in-memory cosine index, and the pgvector store."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from app.knowledge.chunker import Chunk, DocMeta, chunk_document
from app.knowledge.embedder import Embedder, cosine, to_vector_literal

log = logging.getLogger("serp_ai.knowledge")
SQL_FILE = Path(__file__).resolve().parents[2] / "sql" / "001_knowledge_base.sql"


@dataclass
class Hit:
    chunk_id: str
    doc_slug: str
    section: str
    content: str
    similarity: float

    def as_dict(self) -> dict:
        return {"chunk_id": self.chunk_id, "doc_slug": self.doc_slug, "section": self.section,
                "content": self.content, "similarity": round(self.similarity, 4)}


def load_corpus(directory: Path) -> tuple[list[DocMeta], list[Chunk]]:
    docs: list[DocMeta] = []
    chunks: list[Chunk] = []
    for f in sorted(directory.glob("*.md")):
        meta, cs = chunk_document(f.read_text(encoding="utf-8"), f.stem)
        docs.append(meta)
        chunks.extend(cs)
    return docs, chunks


class MemoryIndex:
    """Cosine index in process memory - same ranking as pgvector cosine distance."""

    def __init__(self, chunks: list[Chunk], embedder: Embedder):
        self.chunks, self.embedder = chunks, embedder
        self.vectors = embedder.embed([c.content for c in chunks])

    def search(self, query: str, k: int = 5, doc_filter: list[str] | None = None) -> list[Hit]:
        q = self.embedder.embed([query])[0]
        scored = [(c, cosine(q, v)) for c, v in zip(self.chunks, self.vectors)
                  if not doc_filter or c.doc_slug in doc_filter]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [Hit(c.chunk_id, c.doc_slug, c.section, c.content, s) for c, s in scored[:k]]


class PgStore:
    """Stores chunks and embeddings in PostgreSQL (pgvector) using the SQLAlchemy engine."""

    def __init__(self, engine):
        self.engine = engine

    def ensure_schema(self) -> None:
        # exec_driver_sql: the script is executed as-is (it contains $$ function bodies)
        with self.engine.begin() as conn:
            conn.exec_driver_sql(SQL_FILE.read_text(encoding="utf-8"))

    def counts(self) -> dict:
        from sqlalchemy import text
        with self.engine.connect() as conn:
            docs = conn.execute(text("select count(*) from public.guideline_documents")).scalar() or 0
            rows = conn.execute(text(
                "select count(*), count(embedding), max(embedding_model) from public.guideline_chunks")).one()
        return {"documents": int(docs), "chunks": int(rows[0]), "embedded": int(rows[1]), "embedding_model": rows[2]}

    def upsert(self, docs: list[DocMeta], chunks: list[Chunk], embedder: Embedder) -> dict:
        from sqlalchemy import text
        vectors = embedder.embed([c.content for c in chunks])
        with self.engine.begin() as conn:
            for d in docs:
                conn.execute(text(
                    "insert into public.guideline_documents(slug,title,publisher,source_url) values (:s,:t,:p,:u) "
                    "on conflict (slug) do update set title=excluded.title, publisher=excluded.publisher, source_url=excluded.source_url"),
                    {"s": d.slug, "t": d.title, "p": d.publisher, "u": d.source_url})
            for c, v in zip(chunks, vectors):
                conn.execute(text(
                    "insert into public.guideline_chunks(chunk_id,doc_slug,section,content,content_hash,token_estimate,embedding,embedding_model) "
                    "values (:id,:doc,:sec,:content,:h,:tok, cast(:emb as extensions.vector), :model) "
                    "on conflict (chunk_id) do update set doc_slug=excluded.doc_slug, section=excluded.section, content=excluded.content, "
                    "content_hash=excluded.content_hash, token_estimate=excluded.token_estimate, embedding=excluded.embedding, "
                    "embedding_model=excluded.embedding_model"),
                    {"id": c.chunk_id, "doc": c.doc_slug, "sec": c.section, "content": c.content, "h": c.content_hash,
                     "tok": c.token_estimate, "emb": to_vector_literal(v), "model": embedder.name})
            # remove chunks that no longer exist in the corpus
            conn.execute(text("delete from public.guideline_chunks where chunk_id <> all(:ids)"),
                         {"ids": [c.chunk_id for c in chunks]})
            conn.execute(text("delete from public.guideline_documents where slug <> all(:slugs)"),
                         {"slugs": [d.slug for d in docs]})
        return {"documents": len(docs), "chunks": len(chunks), "embedding_model": embedder.name}

    def search(self, embedding: list[float], k: int = 5, doc_filter: list[str] | None = None) -> list[Hit]:
        from sqlalchemy import text
        with self.engine.connect() as conn:
            rows = conn.execute(text(
                "select chunk_id, doc_slug, section, content, similarity from public.match_guideline_chunks("
                "cast(:q as extensions.vector), :k, cast(:f as text[]))"),
                {"q": to_vector_literal(embedding), "k": k, "f": doc_filter}).all()
        return [Hit(r[0], r[1], r[2] or "", r[3], float(r[4])) for r in rows]
