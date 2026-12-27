import * as React from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ChevronLeft, ChevronRight, ExternalLink, Files, Globe, Search, ArrowUpDown } from "lucide-react";
import { api } from "@/lib/api";
import { cn, shortUrl } from "@/lib/utils";
import { useAuditRoute } from "@/hooks/app";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, CodeBlock, EmptyState, ErrorState, Input, PageHeader, Select, SeverityBadge, Skeleton, StatCard } from "@/components/ui/primitives";
import { IssueDetailSheet } from "@/components/IssueDetail";

const PAGE = 50;

export default function PageExplorer() {
  const id = Number(useParams().id);
  const audit = useAuditRoute(id);
  const navigate = useNavigate();
  const [search, setSearch] = React.useState("");
  const [status, setStatus] = React.useState("");
  const [sort, setSort] = React.useState("priority");
  const [page, setPage] = React.useState(0);
  const q = useQuery({
    queryKey: ["pages", id, search, status, sort, page],
    queryFn: () => api.pages(id, { q: search, status, sort, limit: PAGE, offset: page * PAGE }),
    enabled: audit.data?.status === "completed",
    placeholderData: (p) => p,
  });
  const total = q.data?.meta.total ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Inventory"
        title="Website Page Explorer"
        description={`Comprehensive index of ${total} crawled pages, metadata and technical health signals.`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground/70" />
              <Input
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(0); }}
                placeholder="Search URL or title…"
                className="w-56 pl-9 text-xs"
                aria-label="Search pages"
              />
            </div>
            <Select
              value={status}
              onChange={(e) => { setStatus(e.target.value); setPage(0); }}
              aria-label="HTTP status"
              className="text-xs"
            >
              <option value="">All statuses</option>
              <option value="ok">2xx Success</option>
              <option value="redirect">3xx Redirect</option>
              <option value="error">4xx / 5xx Errors</option>
            </Select>
            <Select
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              aria-label="Sort"
              className="text-xs"
            >
              <option value="priority">Sort: Priority score</option>
              <option value="issues">Sort: Issue count</option>
              <option value="depth">Sort: Crawl depth</option>
              <option value="words">Sort: Word count</option>
              <option value="url">Sort: URL alphabet</option>
            </Select>
          </div>
        }
      />

      {q.error && <ErrorState error={q.error} onRetry={() => q.refetch()} />}

      <Card className="overflow-hidden border-border/80">
        {q.isLoading ? (
          <div className="p-6 space-y-3">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-72 w-full" />
          </div>
        ) : !q.data?.data.length ? (
          <EmptyState icon={Files} title="No matching pages" description="Try adjusting your search query or status filter." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-muted/30 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                <tr>
                  {["URL / Page Title", "HTTP", "Meta Description", "H1 Header", "Words", "Inlinks", "Outlinks", "Images", "Issues", "Max Priority"].map((h) => (
                    <th key={h} className="px-4 py-3 first:pl-5 last:pr-5">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border/50">
                {q.data.data.map((p) => {
                  const isErr = (p.status_code ?? 0) >= 400 || !p.status_code;
                  const isRedir = (p.status_code ?? 0) >= 300 && (p.status_code ?? 0) < 400;
                  return (
                    <tr
                      key={p.id}
                      onClick={() => navigate(`/app/pages/${p.id}`)}
                      className="group cursor-pointer transition-colors hover:bg-muted/40"
                    >
                      <td className="max-w-xs py-3 pl-5 pr-3">
                        <p className="truncate font-medium text-foreground group-hover:text-primary transition-colors">
                          {p.title || <span className="text-muted-foreground italic">(no title detected)</span>}
                        </p>
                        <p className="truncate font-mono text-[11px] text-muted-foreground/80">
                          {shortUrl(p.url, 50)}
                        </p>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={cn(
                            "inline-flex items-center rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold",
                            isErr
                              ? "bg-red-500/10 text-red-500 border border-red-500/20"
                              : isRedir
                              ? "bg-amber-500/10 text-amber-500 border border-amber-500/20"
                              : "bg-emerald-500/10 text-emerald-500 border border-emerald-500/20"
                          )}
                        >
                          {p.status_code ?? "ERR"}
                        </span>
                      </td>
                      <td className="max-w-[200px] px-4 py-3">
                        <p className="truncate text-muted-foreground/90">
                          {p.meta_description || <span className="text-muted-foreground/50">—</span>}
                        </p>
                      </td>
                      <td className="max-w-[160px] px-4 py-3">
                        <div className="flex items-center gap-1">
                          <p className="truncate text-foreground/90">{p.h1[0] || <span className="text-muted-foreground/50">—</span>}</p>
                          {p.h1.length > 1 && <Badge tone="purple" className="shrink-0 text-[10px]">+{p.h1.length - 1}</Badge>}
                        </div>
                      </td>
                      <td className="px-4 py-3 tabular-nums font-mono text-muted-foreground">{p.word_count.toLocaleString()}</td>
                      <td className="px-4 py-3 tabular-nums font-mono text-muted-foreground">{p.internal_links}</td>
                      <td className="px-4 py-3 tabular-nums font-mono text-muted-foreground">{p.external_links}</td>
                      <td className="px-4 py-3 tabular-nums font-mono text-muted-foreground">{p.images}</td>
                      <td className="px-4 py-3">
                        {p.issue_count > 0 ? (
                          <span className="inline-flex items-center rounded-full bg-violet-500/10 px-2 py-0.5 font-medium text-violet-400 border border-violet-500/20">
                            {p.issue_count}
                          </span>
                        ) : (
                          <span className="text-muted-foreground/50">0</span>
                        )}
                      </td>
                      <td className="py-3 pl-3 pr-5 tabular-nums font-mono font-bold text-violet-400">
                        {p.max_priority ? p.max_priority.toFixed(1) : <span className="text-muted-foreground/40 font-normal">—</span>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {total > PAGE && (
          <div className="flex items-center justify-between border-t border-border bg-muted/20 px-5 py-3 text-xs text-muted-foreground">
            <span>
              Showing <span className="font-semibold text-foreground">{page * PAGE + 1}</span>–
              <span className="font-semibold text-foreground">{Math.min(total, (page + 1) * PAGE)}</span> of{" "}
              <span className="font-semibold text-foreground">{total}</span>
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="outline"
                size="sm"
                disabled={page === 0}
                onClick={() => setPage(page - 1)}
                aria-label="Previous"
                className="h-8 gap-1"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={(page + 1) * PAGE >= total}
                onClick={() => setPage(page + 1)}
                aria-label="Next"
                className="h-8 gap-1"
              >
                Next <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}

export function PageDetail() {
  const pageId = Number(useParams().pageId);
  const q = useQuery({ queryKey: ["page", pageId], queryFn: () => api.page(pageId).then((r) => r.data) });
  const [open, setOpen] = React.useState<number | null>(null);

  if (q.isLoading) return <Skeleton className="h-96" />;
  if (q.error || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;

  const p = q.data;
  const f = p.features ?? {};
  const kw = p.keywords ?? {};

  return (
    <div className="space-y-6">
      <div>
        <Link
          to={`/app/audits/${p.audit_id}/pages`}
          className="group mb-3 inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5 transition-transform group-hover:-translate-x-0.5" /> Back to Page Explorer
        </Link>
        <PageHeader
          eyebrow="URL Inspection"
          title={p.title || "(Untitled Document)"}
          description={
            <a
              href={p.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 font-mono text-xs text-primary hover:underline"
            >
              <Globe className="h-3 w-3" />
              {p.url}
              <ExternalLink className="h-3 w-3 opacity-70" />
            </a>
          }
        />
      </div>

      {p.render_note && (
        <div className="rounded-xl border border-amber-500/25 bg-amber-500/5 p-4 text-xs text-amber-400">
          <p className="font-medium">Rendering Notice:</p>
          <p className="mt-0.5 opacity-90">{p.render_note}</p>
        </div>
      )}
      {p.fetch_error && (
        <div className="rounded-xl border border-red-500/25 bg-red-500/5 p-4 text-xs text-red-400">
          <p className="font-medium">Fetch Error:</p>
          <p className="mt-0.5 opacity-90">{p.fetch_error}</p>
        </div>
      )}

      {/* KPI Stats */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <StatCard label="HTTP Status" value={p.status_code ?? "ERR"} />
        <StatCard label="Click Depth" value={p.depth} />
        <StatCard label="Word Count" value={p.word_count.toLocaleString()} />
        <StatCard label="Internal Inlinks" value={p.inlinks} />
        <StatCard label="Response Latency" value={`${p.response_ms} ms`} />
        <StatCard
          label="Indexable State"
          value={p.is_indexable ? "Indexable" : "Blocked / Noindex"}
          tone={p.is_indexable ? "text-emerald-400" : "text-amber-400"}
        />
      </div>

      {/* Issues & Keyword intent */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Diagnostic Issues"
            description={`${p.issues?.length ?? 0} problems discovered on this page`}
          />
          <div className="divide-y divide-border/60">
            {!p.issues?.length ? (
              <EmptyState title="Clean bill of health" description="No diagnostic issues flagged on this specific URL." />
            ) : (
              p.issues?.map((i) => (
                <button
                  key={i.id}
                  onClick={() => setOpen(i.id)}
                  className="flex w-full items-center gap-3.5 px-5 py-3 text-left transition-colors hover:bg-muted/40"
                >
                  <div className="flex h-7 w-9 shrink-0 items-center justify-center rounded-md bg-violet-500/10 font-mono text-xs font-bold text-violet-400 border border-violet-500/20">
                    {i.priority_score?.toFixed(0)}
                  </div>
                  <span className="flex-1 truncate text-xs font-medium text-foreground">{i.title}</span>
                  <SeverityBadge severity={i.severity} />
                </button>
              ))
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Keyword Intent"
            description="TF-IDF textual signals & topical coverage"
          />
          <CardBody className="space-y-4 text-xs">
            {kw.primary_keyword ? (
              <>
                <div className="rounded-xl border border-border/80 bg-muted/20 p-3">
                  <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-semibold">Primary Keyword</p>
                  <p className="mt-1 text-sm font-semibold text-primary">{kw.primary_keyword}</p>
                </div>
                <div>
                  <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-semibold mb-1.5">Secondary Keywords</p>
                  <div className="flex flex-wrap gap-1.5">
                    {kw.secondary_keywords?.map((k: string) => (
                      <Badge key={k} tone="outline" className="text-[11px]">{k}</Badge>
                    ))}
                  </div>
                </div>
                {kw.related_keyword_suggestions?.length > 0 && (
                  <div>
                    <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-semibold mb-1.5">Topical Expansion Suggestions</p>
                    <div className="flex flex-wrap gap-1.5">
                      {kw.related_keyword_suggestions.map((k: string) => (
                        <Badge key={k} tone="purple" className="text-[11px]">{k}</Badge>
                      ))}
                    </div>
                  </div>
                )}
                <div className="border-t border-border pt-3">
                  <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-semibold">Inferred User Intent</p>
                  <p className="mt-1 font-medium capitalize text-foreground">
                    {kw.intent?.intent} <span className="text-muted-foreground font-normal">({Math.round((kw.intent?.confidence ?? 0) * 100)}% confidence)</span>
                  </p>
                </div>
              </>
            ) : (
              <p className="text-muted-foreground">Not enough indexable body copy for topical keyword analysis.</p>
            )}
          </CardBody>
        </Card>
      </div>

      {/* Metadata & Technical Tags */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="HTML Document Metadata" />
          <CardBody className="space-y-2.5 text-xs">
            {[
              ["Title", f.title],
              ["Meta description", f.meta_description],
              ["Canonical URL", f.canonical],
              ["Meta robots", f.meta_robots],
              ["X-Robots-Tag", f.x_robots_tag],
              ["HTML Language", f.lang],
              ["Viewport", f.viewport],
              ["Final URL", p.final_url],
            ].map(([k, v]) => (
              <div key={k as string} className="grid grid-cols-[130px_1fr] gap-3 border-b border-border/40 pb-2 last:border-0 last:pb-0">
                <span className="font-medium text-muted-foreground">{k}</span>
                <span className="break-words font-mono text-[11px] text-foreground/90">{(v as string) || <span className="text-muted-foreground/40 italic">—</span>}</span>
              </div>
            ))}
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Headings Hierarchy" description="H1–H6 semantic page structure" />
          <CardBody className="max-h-80 space-y-1.5 overflow-y-auto text-xs scrollbar-thin">
            {(f.headings ?? []).length === 0 && <p className="text-muted-foreground">No semantic headings detected.</p>}
            {(f.headings ?? []).map((h: any, k: number) => (
              <div
                key={k}
                className="flex items-baseline gap-2 font-mono"
                style={{ paddingLeft: (h.level - 1) * 16 }}
              >
                <span className="rounded bg-primary/10 px-1 py-0.2 text-[10px] font-bold text-primary">H{h.level}</span>
                <span className="font-sans text-xs text-foreground/90">{h.text}</span>
              </div>
            ))}
          </CardBody>
        </Card>

        <Card>
          <CardHeader title={`Images (${(f.images ?? []).length})`} description="Accessibility and alt attribute audit" />
          <CardBody className="max-h-72 space-y-2 overflow-y-auto text-xs scrollbar-thin">
            {(f.images ?? []).length === 0 && <p className="text-muted-foreground">No img tags found on this page.</p>}
            {(f.images ?? []).map((img: any, k: number) => (
              <div key={k} className="flex items-center gap-2.5 rounded-lg border border-border/50 bg-muted/20 p-2">
                <Badge tone={img.has_alt_attr ? "outline" : "red"} className="shrink-0 text-[10px]">
                  {img.has_alt_attr ? "alt set" : "missing alt"}
                </Badge>
                <span className="truncate font-mono text-[11px] text-muted-foreground" title={img.src}>
                  {shortUrl(img.src || "", 55)}
                </span>
              </div>
            ))}
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Structured Data (JSON-LD)" />
          <CardBody>
            {(f.json_ld ?? []).length ? (
              <CodeBlock className="max-h-72 font-mono text-[11px]">{JSON.stringify(f.json_ld, null, 2)}</CodeBlock>
            ) : (
              <p className="text-xs text-muted-foreground">No JSON-LD structured schema discovered.</p>
            )}
          </CardBody>
        </Card>
      </div>

      {/* Links Ledger */}
      <Card>
        <CardHeader
          title={`Hyperlinks Discovered (${(f.links ?? []).length})`}
          description="Internal routing & outbound citations"
        />
        <CardBody className="max-h-80 overflow-y-auto scrollbar-thin">
          <table className="w-full text-left text-xs">
            <tbody className="divide-y divide-border/40">
              {(f.links ?? []).slice(0, 300).map((l: any, k: number) => (
                <tr key={k} className="hover:bg-muted/20">
                  <td className="w-24 py-2 pr-3">
                    <Badge tone={l.internal ? "purple" : "outline"} className="text-[10px]">
                      {l.internal ? "internal" : "external"}
                    </Badge>
                  </td>
                  <td className="max-w-xs truncate py-2 pr-3 font-medium text-foreground">
                    {l.text || <span className="text-muted-foreground/50 italic">(blank anchor text)</span>}
                  </td>
                  <td className="truncate py-2 font-mono text-[11px] text-muted-foreground/80">
                    {shortUrl(l.href, 70)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>

      <IssueDetailSheet issueId={open} onClose={() => setOpen(null)} />
    </div>
  );
}
