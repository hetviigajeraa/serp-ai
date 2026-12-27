import * as React from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, ListChecks, Search } from "lucide-react";
import { api } from "@/lib/api";
import { CATEGORIES, CATEGORY_LABEL, SEVERITIES, SEVERITY_COLOR, cn, pct, shortUrl } from "@/lib/utils";
import { useAuditRoute } from "@/hooks/app";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, Input, MethodBadge, PageHeader, Select, SeverityBadge, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { IssueDetailSheet } from "@/components/IssueDetail";

const PAGE = 25;

export default function IssueExplorer() {
  const id = Number(useParams().id);
  const audit = useAuditRoute(id);
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = React.useState(params.get("q") ?? "");
  const [debounced, setDebounced] = React.useState(search);
  const severities = params.getAll("severity");
  const category = params.get("category") ?? "";
  const status = params.get("status") ?? "";
  const method = params.get("method") ?? "";
  const sort = params.get("sort") ?? "priority";
  const page = Number(params.get("page") ?? 0);
  const [open, setOpen] = React.useState<number | null>(params.get("issue") ? Number(params.get("issue")) : null);

  React.useEffect(() => {
    const t = setTimeout(() => setDebounced(search), 250);
    return () => clearTimeout(t);
  }, [search]);

  const update = (k: string, v: string | string[] | null) => {
    const next = new URLSearchParams(params);
    next.delete(k);
    if (Array.isArray(v)) v.forEach((x) => next.append(k, x));
    else if (v) next.set(k, v);
    if (k !== "page") next.delete("page");
    setParams(next, { replace: true });
  };
  React.useEffect(() => { if (debounced !== (params.get("q") ?? "")) update("q", debounced || null); /* eslint-disable-next-line */ }, [debounced]);

  const q = useQuery({
    queryKey: ["issues", id, debounced, severities.join(","), category, status, method, sort, page],
    queryFn: () => api.issues({ audit_id: id, q: debounced, severity: severities, category: category ? [category] : [], status: status ? [status] : [], method, sort, limit: PAGE, offset: page * PAGE }),
    enabled: audit.data?.status === "completed",
    placeholderData: (prev) => prev,
  });
  const total = q.data?.meta.total ?? 0;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Issue Diagnostic Explorer"
        title="Detected SEO Issues"
        description={audit.data ? `${audit.data.website.name} · ${audit.data.total_issues} structured issues prioritized by PS formula` : undefined}
      />
      <Card className="p-4 shadow-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-3 h-4 w-4 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by title, affected URL, or rule code…"
              className="pl-10"
              aria-label="Search issues"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {SEVERITIES.map((s) => {
              const on = severities.includes(s);
              return (
                <button
                  key={s}
                  onClick={() => update("severity", on ? severities.filter((x) => x !== s) : [...severities, s])}
                  className={cn(
                    "inline-flex h-10 items-center gap-1.5 rounded-xl border px-3 text-xs font-semibold transition-all duration-150",
                    on
                      ? "border-primary/80 bg-primary/15 text-primary shadow-xs ring-1 ring-primary/30"
                      : "border-border/80 bg-card/60 text-muted-foreground hover:bg-muted/60 hover:text-foreground",
                  )}
                >
                  <span className="h-1.5 w-1.5 rounded-full" style={{ background: SEVERITY_COLOR[s], boxShadow: `0 0 6px ${SEVERITY_COLOR[s]}80` }} />
                  {s.charAt(0) + s.slice(1).toLowerCase()}
                </button>
              );
            })}
            <Select value={category} onChange={(e) => update("category", e.target.value || null)} aria-label="Category">
              <option value="">All Categories</option>
              {CATEGORIES.map((c) => <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>)}
            </Select>
            <Select value={status} onChange={(e) => update("status", e.target.value || null)} aria-label="Status">
              <option value="">All Statuses</option>
              {["open", "in_progress", "resolved", "partially_resolved", "unresolved", "ignored"].map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
            </Select>
            <Select value={method} onChange={(e) => update("method", e.target.value || null)} aria-label="Detection method">
              <option value="">All Methods</option>
              <option value="rule">Rule-based</option><option value="nlp">NLP-based</option><option value="ai">AI-assisted</option><option value="measured">Measured</option>
            </Select>
            <Select value={sort} onChange={(e) => update("sort", e.target.value)} aria-label="Sort">
              <option value="priority">Sort: Priority Score</option><option value="confidence">Sort: Confidence</option>
              <option value="frequency">Sort: Page Frequency</option><option value="url">Sort: URL Alphabetical</option>
            </Select>
          </div>
        </div>
      </Card>
      {q.error && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      <Card className="overflow-hidden shadow-card">
        {q.isLoading || audit.isLoading ? (
          <div className="space-y-3 p-6">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-14" />)}</div>
        ) : audit.data?.status !== "completed" ? (
          <EmptyState title="Audit Still In Progress" description="Issues will populate once the multi-agent analysis completes." />
        ) : !q.data?.data.length ? (
          <EmptyState icon={ListChecks} title="No issues match the selected filters" description="Try clearing your search query or loosening the severity filters." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-border/80 bg-muted/40 text-left text-xs font-semibold text-muted-foreground">
                <tr>
                  <th className="px-6 py-3.5">Priority</th>
                  <th className="px-4 py-3.5">Issue & Affected Location</th>
                  <th className="px-4 py-3.5">Severity</th>
                  <th className="px-4 py-3.5">Category</th>
                  <th className="px-4 py-3.5">Confidence</th>
                  <th className="px-4 py-3.5">Method</th>
                  <th className="px-6 py-3.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {q.data.data.map((i) => (
                  <tr key={i.id} onClick={() => setOpen(i.id)} className="cursor-pointer hover:bg-muted/40 transition-colors">
                    <td className="px-6 py-3.5 font-bold font-mono tabular-nums text-primary">
                      <span className="rounded-lg bg-primary/10 px-2 py-1 text-xs">
                        {i.priority_score?.toFixed(1)}
                      </span>
                    </td>
                    <td className="max-w-md px-4 py-3.5">
                      <p className="truncate font-semibold text-foreground text-sm">{i.title}</p>
                      <p className="truncate text-xs text-muted-foreground mt-0.5 font-mono">{shortUrl(i.url, 56)}</p>
                    </td>
                    <td className="px-4 py-3.5"><SeverityBadge severity={i.severity} /></td>
                    <td className="px-4 py-3.5 text-xs font-medium text-muted-foreground">{CATEGORY_LABEL[i.category]}</td>
                    <td className="px-4 py-3.5 text-xs font-mono tabular-nums text-foreground">{pct(i.confidence)}</td>
                    <td className="px-4 py-3.5"><MethodBadge method={i.method} /></td>
                    <td className="px-6 py-3.5"><StatusBadge status={i.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {total > PAGE && (
          <div className="flex items-center justify-between border-t border-border/80 px-6 py-3 text-xs text-muted-foreground bg-card/60">
            <span>Showing {page * PAGE + 1}–{Math.min(total, (page + 1) * PAGE)} of {total} issues</span>
            <div className="flex gap-1.5">
              <Button variant="outline" size="sm" disabled={page === 0} onClick={() => update("page", String(page - 1))} aria-label="Previous page">
                <ChevronLeft className="h-4 w-4" /> Previous
              </Button>
              <Button variant="outline" size="sm" disabled={(page + 1) * PAGE >= total} onClick={() => update("page", String(page + 1))} aria-label="Next page">
                Next <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}
      </Card>
      <IssueDetailSheet issueId={open} onClose={() => setOpen(null)} />
    </div>
  );
}
