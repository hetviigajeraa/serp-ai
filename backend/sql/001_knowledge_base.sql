-- SERP AI knowledge base (RAG) schema for Supabase / PostgreSQL with pgvector.
-- Idempotent: safe to run more than once. Applied automatically by `python -m app.knowledge.cli ingest`.
create extension if not exists vector with schema extensions;

create table if not exists public.guideline_documents (
  slug text primary key,
  title text not null,
  publisher text not null,
  source_url text not null
);

create table if not exists public.guideline_chunks (
  chunk_id text primary key,
  doc_slug text not null references public.guideline_documents(slug) on delete cascade,
  section text,
  content text not null,
  content_hash text not null,
  token_estimate int not null,
  embedding extensions.vector(384),
  embedding_model text,
  created_at timestamptz not null default now()
);
create index if not exists guideline_chunks_doc_idx on public.guideline_chunks(doc_slug);
create index if not exists guideline_chunks_embedding_idx
  on public.guideline_chunks using hnsw (embedding extensions.vector_cosine_ops);

create or replace function public.match_guideline_chunks(
  query_embedding extensions.vector(384),
  match_count int default 5,
  doc_filter text[] default null
)
returns table (chunk_id text, doc_slug text, section text, content text, similarity float)
language sql stable
set search_path = public, extensions
as $$
  select c.chunk_id, c.doc_slug, c.section, c.content,
         1 - (c.embedding <=> query_embedding) as similarity
  from public.guideline_chunks c
  where c.embedding is not null
    and (doc_filter is null or c.doc_slug = any(doc_filter))
  order by c.embedding <=> query_embedding
  limit least(match_count, 50);
$$;

-- The API connects with the database owner role; browsers must never read these tables directly.
alter table public.guideline_documents enable row level security;
alter table public.guideline_chunks enable row level security;
