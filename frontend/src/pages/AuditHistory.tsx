import * as React from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { History, Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { cn, formatDate, formatMs, healthTone, shortUrl } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Select, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { Dialog, useToast } from "@/components/ui/overlay";

export default function AuditHistory() {
  const [status, setStatus] = React.useState("");
  const [website, setWebsite] = React.useState("");
  const [confirm, setConfirm] = React.useState<number | null>(null);
  const qc = useQueryClient();
  const { notify } = useToast();
  const sites = useQuery({ queryKey: ["websites"], queryFn: () => api.websites().then((r) => r.data) });
  const q = useQuery({
    queryKey: ["audits", status, website],
    queryFn: () => api.audits({ status, website_id: website || undefined, limit: 200 }).then((r) => r.data),
    refetchInterval: (query) => (query.state.data?.some((a) => ["queued", "running"].includes(a.status)) ? 3000 : false),
  });
  const del = useMutation({
    mutationFn: (id: number) => api.deleteAudit(id),
    onSuccess: () => {
      notify("Audit deleted");
      qc.invalidateQueries({ queryKey: ["audits"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setConfirm(null);
    },
    onError: (e: Error) => notify(e.message, "error"),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Historical Audit Ledger"
        title="Audit History"
        description="Historical crawl audits, scores, and issue distributions stored persistently."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Select value={website} onChange={(e) => setWebsite(e.target.value)} aria-label="Filter by website">
              <option value="">All Websites</option>
              {sites.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
            <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
              <option value="">All Statuses</option>
              {["completed", "running", "queued", "failed", "cancelled"].map((s) => <option key={s} value={s}>{s}</option>)}
            </Select>
            <Link to="/app/audits/new">
              <Button size="sm">
                <Plus className="h-3.5 w-3.5" />
                <span>New Audit</span>
              </Button>
            </Link>
          </div>
        }
      />
      {q.error && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      <Card className="overflow-hidden shadow-card">
        {q.isLoading ? (
          <div className="space-y-3 p-6">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12" />)}</div>
        ) : !q.data?.length ? (
          <EmptyState icon={History} title="No audits match criteria" description="Launch a new site audit to start recording history."
            action={<Link to="/app/audits/new"><Button size="sm"><Plus className="h-3.5 w-3.5" />Run Site Audit</Button></Link>} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-border/80 bg-muted/40 text-left text-xs font-semibold text-muted-foreground">
                <tr>
                  <th className="px-5 py-3.5">ID</th><th className="px-4 py-3.5">Website Domain</th><th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5">Health</th><th className="px-4 py-3.5">Pages</th><th className="px-4 py-3.5">Issues</th>
                  <th className="px-4 py-3.5">Critical / High</th><th className="px-4 py-3.5">Duration</th><th className="px-4 py-3.5">Date</th><th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {q.data.map((a) => (
                  <tr key={a.id} className="hover:bg-muted/40 transition-colors">
                    <td className="px-5 py-3.5 font-mono text-xs text-muted-foreground">#{a.id}</td>
                    <td className="px-4 py-3.5">
                      <Link to={a.status === "completed" ? `/app/audits/${a.id}` : `/app/audits/${a.id}/live`} className="font-semibold text-foreground hover:text-primary transition-colors block">
                        {a.website.name}
                      </Link>
                      <div className="text-xs font-mono text-muted-foreground mt-0.5">{shortUrl(a.website.url, 38)}</div>
                    </td>
                    <td className="px-4 py-3.5"><StatusBadge status={a.status} />{a.status === "running" && <span className="ml-2 text-xs font-mono text-muted-foreground">{Math.round(a.progress)}%</span>}</td>
                    <td className={cn("px-4 py-3.5 font-bold font-mono text-xs tabular-nums", healthTone(a.health_score))}>{a.health_score !== null ? `${a.health_score} / 100` : "—"}</td>
                    <td className="px-4 py-3.5 font-mono tabular-nums text-foreground">{a.pages_processed}</td>
                    <td className="px-4 py-3.5 font-mono tabular-nums font-semibold text-foreground">{a.total_issues}</td>
                    <td className="px-4 py-3.5 font-mono tabular-nums text-xs">
                      <span className="font-semibold text-red-500">{a.severity_counts.CRITICAL ?? 0}</span>
                      <span className="text-muted-foreground mx-1">/</span>
                      <span className="font-semibold text-amber-500">{a.severity_counts.HIGH ?? 0}</span>
                    </td>
                    <td className="px-4 py-3.5 text-xs font-mono text-muted-foreground">{formatMs(a.duration_ms)}</td>
                    <td className="px-4 py-3.5 text-xs text-muted-foreground">{formatDate(a.created_at)}</td>
                    <td className="px-5 py-3.5 text-right">
                      <Button variant="ghost" size="icon" aria-label="Delete audit" disabled={["running", "queued"].includes(a.status)} onClick={() => setConfirm(a.id)}>
                        <Trash2 className="h-4 w-4 text-muted-foreground hover:text-red-500 transition-colors" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <Dialog open={confirm !== null} onClose={() => setConfirm(null)} title="Delete audit?"
        footer={<><Button variant="outline" size="sm" onClick={() => setConfirm(null)}>Cancel</Button><Button variant="danger" size="sm" loading={del.isPending} onClick={() => confirm && del.mutate(confirm)}>Delete</Button></>}>
        <p className="text-sm text-muted-foreground">This permanently removes audit #{confirm} with its pages, issues, recommendations and verification history.</p>
      </Dialog>
    </div>
  );
}
