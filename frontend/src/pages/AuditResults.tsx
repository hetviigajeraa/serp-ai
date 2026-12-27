import * as React from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowDownRight, ArrowUpRight, Download, ListChecks, Radio } from "lucide-react";
import { api, downloadUrl } from "@/lib/api";
import { CATEGORY_LABEL, cn, formatDate, formatMs, shortUrl } from "@/lib/utils";
import { useAuditRoute } from "@/hooks/app";
import { Button, LinkButton } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, SeverityBadge, Skeleton, StatCard } from "@/components/ui/primitives";
import { CategoryBars, HealthLine, HealthRing, SeverityDonut, StackedCategorySeverity } from "@/components/charts/Charts";
import { IssueDetailSheet } from "@/components/IssueDetail";

export default function AuditResults() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const audit = useAuditRoute(id);
  const summary = useQuery({ queryKey: ["audit-summary", id], queryFn: () => api.auditSummary(id).then((r) => r.data), enabled: audit.data?.status === "completed" });
  const top = useQuery({ queryKey: ["issues", id, "top"], queryFn: () => api.issues({ audit_id: id, limit: 5 }).then((r) => r.data), enabled: audit.data?.status === "completed" });
  const pages = useQuery({ queryKey: ["pages", id, "top"], queryFn: () => api.pages(id, { limit: 8, sort: "priority" }).then((r) => r.data), enabled: audit.data?.status === "completed" });
  const [openIssue, setOpenIssue] = React.useState<number | null>(null);

  if (audit.isLoading) return <Skeleton className="h-96" />;
  if (audit.error || !audit.data) return <ErrorState error={audit.error} onRetry={() => audit.refetch()} />;
  const a = audit.data;
  if (a.status !== "completed") {
    return (
      <Card>
        <EmptyState icon={Radio} title={a.status === "failed" ? "This audit failed" : a.status === "cancelled" ? "This audit was cancelled" : "Audit in progress"}
          description={a.error ?? "Results appear here once all agents have finished."}
          action={<Link to={`/app/audits/${id}/live`}><Button size="sm">Open live monitor</Button></Link>} />
      </Card>
    );
  }
  const s = a.summary ?? {};
  const sev = a.severity_counts;
  const cmp = summary.data?.comparison;
  return (
    <div>
      <PageHeader
        eyebrow={`Audit #${a.id} · ${formatDate(a.finished_at)} · ${formatMs(a.duration_ms)} · Orchestrator: ${a.engine ?? "LangGraph"}`}
        title={a.website.name}
        description={<a href={a.website.url} target="_blank" rel="noreferrer" className="hover:text-primary font-mono text-xs">{a.website.url}</a>}
        actions={
          <div className="flex items-center gap-2">
            <Link to={`/app/audits/${id}/issues`}><Button variant="outline" size="sm"><ListChecks className="h-3.5 w-3.5" />Explore Issues</Button></Link>
            <LinkButton href={downloadUrl.pdf(id)} variant="primary" size="sm"><Download className="h-3.5 w-3.5" />Export PDF</LinkButton>
          </div>
        }
      />

      <div className="grid gap-4 lg:grid-cols-4">
        <Card className="flex flex-col items-center justify-center p-6 shadow-card">
          <HealthRing score={a.health_score} size={144} />
          {cmp && cmp.previous_health !== null && (
            <p className="mt-3.5 flex items-center gap-1.5 text-xs font-semibold">
              {a.health_score! >= cmp.previous_health ? <ArrowUpRight className="h-4 w-4 text-emerald-500" /> : <ArrowDownRight className="h-4 w-4 text-amber-500" />}
              <span className={a.health_score! >= cmp.previous_health ? "text-emerald-500" : "text-amber-500"}>
                {Math.abs(a.health_score! - cmp.previous_health).toFixed(1)} pts
              </span>
              <span className="text-muted-foreground font-normal">vs previous check</span>
            </p>
          )}
          <p className="mt-2 text-center text-[11px] text-muted-foreground">Multi-agent weighted health score</p>
        </Card>
        <div className="grid grid-cols-2 gap-3 lg:col-span-3 lg:grid-cols-3">
          <StatCard label="Pages Analyzed" value={s.crawl?.pages ?? a.pages_processed} hint={`${s.crawl?.html_pages ?? 0} HTML · ${s.crawl?.links_checked ?? 0} links verified`} />
          <StatCard label="Total Issues" value={a.total_issues} hint={`${s.diagnosis?.raw_findings ?? 0} raw · ${s.diagnosis?.deduplicated ?? 0} synthesized`} />
          <StatCard label="Critical Issues" value={sev.CRITICAL ?? 0} tone={sev.CRITICAL ? "text-red-500" : undefined} hint="Indexability roadblocks" />
          <StatCard label="High Priority" value={sev.HIGH ?? 0} tone={sev.HIGH ? "text-amber-500" : undefined} hint="Core ranking factors" />
          <StatCard label="Medium Priority" value={sev.MEDIUM ?? 0} tone={sev.MEDIUM ? "text-primary" : undefined} hint="Content & internal links" />
          <StatCard label="Low Priority" value={sev.LOW ?? 0} hint="Minor opportunities" />
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader title="Severity Breakdown" description="Distribution of findings" />
          <CardBody><SeverityDonut counts={sev as any} height={170} /></CardBody>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="SEO Discipline Distribution" description="Click a discipline bar to filter the Issue Explorer" />
          <CardBody><CategoryBars counts={a.category_counts as any} height={190} onSelect={(c) => navigate(`/app/audits/${id}/issues?category=${c}`)} /></CardBody>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2 overflow-hidden">
          <CardHeader title="Top 5 Critical Problems" description="Highest explainable priority scores" action={<Link to={`/app/audits/${id}/issues`} className="text-xs font-semibold text-primary hover:underline">View all issues →</Link>} />
          <div>
            {top.isLoading && <div className="p-6"><Skeleton className="h-40" /></div>}
            {top.data?.length === 0 && <EmptyState title="No issues found" description="The agents found zero issues on crawled pages." />}
            {top.data?.map((i) => (
              <button key={i.id} onClick={() => setOpenIssue(i.id)} className="flex w-full items-center gap-4 border-t border-border/80 px-6 py-3.5 text-left hover:bg-muted/40 transition-colors">
                <span className="flex h-8 w-10 items-center justify-center rounded-lg bg-primary/10 font-mono text-sm font-bold text-primary tabular-nums">{i.priority_score?.toFixed(0)}</span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-foreground">{i.title}</p>
                  <p className="truncate text-xs font-mono text-muted-foreground mt-0.5">{shortUrl(i.url, 68)}</p>
                </div>
                <SeverityBadge severity={i.severity} />
              </button>
            ))}
          </div>
        </Card>
        <Card>
          <CardHeader title="Priority distribution" />
          <CardBody className="space-y-2.5">
            {["80-100", "60-79", "40-59", "0-39"].map((b) => {
              const n = summary.data?.priority_buckets?.[b] ?? 0;
              return (
                <div key={b}>
                  <div className="mb-1 flex justify-between text-xs"><span className="text-muted-foreground">Score {b}</span><span className="tabular-nums">{n}</span></div>
                  <div className="h-1.5 rounded-full bg-muted"><div className="h-full rounded-full bg-primary" style={{ width: `${a.total_issues ? (n / a.total_issues) * 100 : 0}%` }} /></div>
                </div>
              );
            })}
            <div className="border-t border-border pt-3 text-xs text-muted-foreground">
              Detection methods:{" "}
              {Object.entries(summary.data?.method_counts ?? {}).map(([m, n]) => <Badge key={m} tone="outline" className="mr-1">{m} {n as number}</Badge>)}
            </div>
          </CardBody>
        </Card>
      </div>

      <div className="mt-3 grid gap-3 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Severity by category" />
          <CardBody>{summary.data ? <StackedCategorySeverity data={summary.data.category_severity} /> : <Skeleton className="h-60" />}</CardBody>
        </Card>
        <Card>
          <CardHeader title="Historical comparison" description={cmp ? `vs audit #${cmp.previous_audit_id}` : "First audit of this website"} />
          <CardBody>
            {cmp ? (
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div><p className="text-xs text-muted-foreground">Issues</p><p className="tabular-nums">{cmp.previous_issues} → <span className="font-semibold">{cmp.current_issues}</span></p></div>
                <div><p className="text-xs text-muted-foreground">Health</p><p className="tabular-nums">{cmp.previous_health ?? "—"} → <span className="font-semibold">{cmp.current_health}</span></p></div>
                <div><p className="text-xs text-muted-foreground">No longer detected</p><p className="font-semibold tabular-nums text-emerald-500">{cmp.fixed}</p></div>
                <div><p className="text-xs text-muted-foreground">Newly detected</p><p className="font-semibold tabular-nums text-orange-500">{cmp.new}</p></div>
              </div>
            ) : <p className="text-xs text-muted-foreground">Run another audit of this website later to compare results.</p>}
            {(summary.data?.history?.length ?? 0) > 1 && <div className="mt-4"><HealthLine height={130} points={summary.data.history.map((h: any) => ({ label: `#${h.audit_id}`, health_score: h.health_score }))} /></div>}
          </CardBody>
        </Card>
      </div>

      <Card className="mt-3">
        <CardHeader title="Page-level SEO" description="Pages with the highest-priority issues" action={<Link to={`/app/audits/${id}/pages`} className="text-xs text-primary hover:underline">All pages</Link>} />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-y border-border text-left text-xs text-muted-foreground">
              <tr><th className="px-5 py-2 font-medium">URL</th><th className="px-3 py-2 font-medium">Status</th><th className="px-3 py-2 font-medium">Words</th><th className="px-3 py-2 font-medium">Issues</th><th className="px-5 py-2 text-right font-medium">Max priority</th></tr>
            </thead>
            <tbody>
              {pages.data?.map((p) => (
                <tr key={p.id} className="cursor-pointer border-b border-border/60 last:border-0 hover:bg-muted/40" onClick={() => navigate(`/app/pages/${p.id}`)}>
                  <td className="px-5 py-2.5"><p className="truncate font-medium">{p.title || "(no title)"}</p><p className="truncate text-xs text-muted-foreground">{shortUrl(p.url, 70)}</p></td>
                  <td className={cn("px-3 py-2.5 tabular-nums", (p.status_code ?? 0) >= 400 ? "text-red-500" : "")}>{p.status_code ?? "ERR"}</td>
                  <td className="px-3 py-2.5 tabular-nums">{p.word_count}</td>
                  <td className="px-3 py-2.5 tabular-nums">{p.issue_count}</td>
                  <td className="px-5 py-2.5 text-right font-medium tabular-nums text-primary">{p.max_priority.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <Card className="p-4 text-xs"><p className="text-muted-foreground">robots.txt</p><p className="mt-1 text-sm">{s.robots?.present ? "Found" : "Not found"}{s.robots?.blocks_everything ? " — blocks all crawlers" : ""}</p></Card>
        <Card className="p-4 text-xs"><p className="text-muted-foreground">XML sitemap</p><p className="mt-1 text-sm">{s.sitemap?.found ? `${s.sitemap.url_count} URLs` : "Not found"}</p></Card>
        <Card className="p-4 text-xs"><p className="text-muted-foreground">AI explanations</p><p className="mt-1 text-sm">{s.ai?.available ? `Gemini (${s.ai.model}) · ${s.ai.usage?.total_tokens ?? 0} tokens` : "Not configured — deterministic explanations"}</p></Card>
      </div>
      <p className="mt-3 text-xs text-muted-foreground">Categories: {Object.entries(a.category_counts).map(([k, v]) => `${CATEGORY_LABEL[k]} ${v}`).join(" · ")}</p>
      <IssueDetailSheet issueId={openIssue} onClose={() => setOpenIssue(null)} />
    </div>
  );
}
