import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Database, ExternalLink, Play, Search, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorState, Input, PageHeader, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";

export default function KnowledgeBase() {
  const qc = useQueryClient();
  const { notify } = useToast();
  const status = useQuery({ queryKey: ["kb-status"], queryFn: () => api.knowledgeStatus().then((r) => r.data) });
  const [q, setQ] = React.useState("");
  const [k, setK] = React.useState(5);
  const [found, setFound] = React.useState<any>(null);
  const [res, setRes] = React.useState<any>(null);
  const search = useMutation({ mutationFn: () => api.knowledgeSearch(q, k), onSuccess: (r) => setFound(r.data), onError: (e: Error) => notify(e.message, "error") });
  const ingest = useMutation({
    mutationFn: () => api.knowledgeIngest(),
    onSuccess: (r) => { notify(`Successfully stored ${r.data.chunks} chunks from ${r.data.documents} documents`); qc.invalidateQueries({ queryKey: ["kb-status"] }); },
    onError: (e: Error) => notify(e.message, "error"),
  });
  const evaluate = useMutation({
    mutationFn: (useDb: boolean) => api.knowledgeEvaluate({ k, use_database: useDb }),
    onSuccess: (r) => setRes(r.data),
    onError: (e: Error) => notify(e.message, "error"),
  });

  if (status.isLoading) return <Skeleton className="h-64" />;
  if (status.isError) return <ErrorState error={status.error} onRetry={() => status.refetch()} />;
  const s = status.data!;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Grounding & Retrieval (RAG)"
        title="SEO Knowledge Base"
        description="Public Google Search Central guidelines and search engine documentation parsed, chunked, and embedded to ground Agent 7 explanations."
      />

      {/* KPI Stats */}
      <div className="grid gap-4 md:grid-cols-3">
        <Card className="border-border/80">
          <CardBody className="p-5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Indexed Corpus</p>
            <p className="mt-1.5 text-2xl font-bold font-mono text-foreground">
              {s.corpus.documents} <span className="text-sm font-normal text-muted-foreground">docs</span> · {s.corpus.chunks} <span className="text-sm font-normal text-muted-foreground">chunks</span>
            </p>
          </CardBody>
        </Card>
        <Card className="border-border/80">
          <CardBody className="p-5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Embedding Model</p>
            <p className="mt-1 text-sm font-bold font-mono text-foreground truncate">{s.embedder.name}</p>
            <Badge tone={s.embedder.research_grade ? "purple" : "outline"} className="mt-2 text-[10px]">
              {s.embedder.research_grade ? "Research-Grade Embedder" : "Offline Hashing Baseline"}
            </Badge>
          </CardBody>
        </Card>
        <Card className="border-border/80">
          <CardBody className="p-5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Vector Store Backend</p>
            <p className="mt-1 text-lg font-bold font-mono text-primary capitalize">{s.retrieval_backend}</p>
            <p className="mt-1 text-xs text-muted-foreground">
              {s.database ? `${s.database.embedded}/${s.database.chunks} chunks stored in database` : s.database_error ? `Database error: ${s.database_error}` : "Operating in fast in-memory mode"}
            </p>
          </CardBody>
        </Card>
      </div>

      <p className="text-xs text-muted-foreground/80 italic">{s.note}</p>

      {/* Ingestion Card */}
      <Card className="border-border/80">
        <CardHeader
          title={<span className="flex items-center gap-2"><Database className="h-4 w-4 text-primary" />Vector Store Ingestion</span>}
          description="Embeds and commits all documentation chunks into persistent vector storage. Safe to run repeatedly."
          action={
            <Button onClick={() => ingest.mutate()} disabled={ingest.isPending} loading={ingest.isPending} size="sm">
              Ingest Corpus
            </Button>
          }
        />
      </Card>

      {/* Search Simulator */}
      <Card className="border-border/80">
        <CardHeader
          title={<span className="flex items-center gap-2"><Search className="h-4 w-4 text-primary" />Semantic Query Simulator</span>}
          description="Test cosine similarity retrieval against real Google guidelines"
        />
        <CardBody className="space-y-4">
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (q.trim().length > 1) search.mutate(); }}>
            <Input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="e.g. Can robots.txt keep a page out of Google search index?"
              aria-label="Search query"
              className="text-xs"
            />
            <Input
              type="number"
              min={1}
              max={20}
              value={k}
              onChange={(e) => setK(Number(e.target.value) || 5)}
              className="w-20 font-mono text-xs"
              aria-label="Results"
            />
            <Button type="submit" disabled={search.isPending} size="sm" className="gap-1.5 shrink-0">
              <Sparkles className="h-3.5 w-3.5" /> Search
            </Button>
          </form>

          {found && (
            <div className="space-y-3 pt-2">
              <p className="text-xs font-mono text-muted-foreground">Retrieval Engine: <span className="font-semibold text-foreground">{found.backend}</span></p>
              {found.hits.map((h: any) => (
                <div key={h.chunk_id} className="rounded-xl border border-border/70 bg-muted/15 p-4 text-xs space-y-1.5">
                  <div className="flex items-center justify-between text-[11px] font-mono text-muted-foreground">
                    <span className="font-semibold text-primary">{h.chunk_id} · {h.section}</span>
                    <span className="rounded bg-violet-500/10 px-1.5 py-0.5 text-violet-400 font-bold">sim {h.similarity.toFixed(3)}</span>
                  </div>
                  <p className="leading-relaxed text-foreground/90 whitespace-pre-line">{h.content}</p>
                </div>
              ))}
            </div>
          )}
        </CardBody>
      </Card>

      {/* Evaluation */}
      <Card className="border-border/80">
        <CardHeader
          title={<span className="flex items-center gap-2"><Play className="h-4 w-4 text-primary" />Retrieval Benchmark (Recall@k & MRR)</span>}
          description="Evaluate empirical Recall@k and Mean Reciprocal Rank across 21 hand-curated queries in knowledge/eval/queries.json."
          action={
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => evaluate.mutate(false)} disabled={evaluate.isPending}>
                Test In-Memory
              </Button>
              <Button size="sm" onClick={() => evaluate.mutate(true)} disabled={evaluate.isPending || !s.database?.embedded}>
                Test Database
              </Button>
            </div>
          }
        />
        {res && (
          <CardBody className="space-y-3 border-t border-border pt-4 text-xs">
            <div className="flex flex-wrap items-center gap-4 rounded-xl border border-border/80 bg-muted/20 p-3 font-mono">
              <p>Recall@{res.k}: <b className="text-emerald-400">{res.recall_at_k.toFixed(3)}</b></p>
              <p>MRR: <b className="text-primary">{res.mrr.toFixed(3)}</b></p>
              <p>{res.n} test queries</p>
              <p>Engine: {res.backend}</p>
            </div>
            {!res.research_grade && (
              <p className="text-[11px] text-muted-foreground">
                Notice: Offline hashing baseline active. Install sentence-transformers with MiniLM to report academic research metrics.
              </p>
            )}
            {res.misses.length > 0 && (
              <div className="space-y-1 text-muted-foreground">
                <p className="font-semibold text-red-400">Query Misses:</p>
                <ul className="list-disc pl-5 space-y-0.5 font-mono text-[11px]">
                  {res.misses.map((m: any) => (
                    <li key={m.id}>{m.query} → returned [{m.got.join(", ")}]</li>
                  ))}
                </ul>
              </div>
            )}
          </CardBody>
        )}
      </Card>

      {/* Sources Catalog */}
      <Card className="border-border/80">
        <CardHeader title={<span className="flex items-center gap-2"><BookOpen className="h-4 w-4 text-primary" />Canonical Documentation Sources</span>} />
        <CardBody>
          <ul className="grid gap-3 md:grid-cols-2">
            {s.corpus.sources.map((d: any) => (
              <li key={d.slug} className="flex items-center justify-between rounded-xl border border-border/60 bg-muted/10 p-3 text-xs">
                <a href={d.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 font-semibold text-primary hover:underline truncate">
                  <ExternalLink className="h-3.5 w-3.5 shrink-0 opacity-70" />
                  <span className="truncate">{d.title}</span>
                </a>
                <span className="shrink-0 font-mono text-[11px] text-muted-foreground">{d.publisher}</span>
              </li>
            ))}
          </ul>
        </CardBody>
      </Card>
    </div>
  );
}
