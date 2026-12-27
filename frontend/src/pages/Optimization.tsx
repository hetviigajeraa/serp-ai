import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Download, Pencil, PlugZap, RotateCcw, ShieldAlert, Sparkles, Undo2, Wand2, X } from "lucide-react";
import { api, downloadUrl } from "@/lib/api";
import type { Recommendation } from "@/lib/types";
import { formatDate, shortUrl, cn } from "@/lib/utils";
import { useAuditRoute } from "@/hooks/app";
import { Button, LinkButton } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, CodeBlock, EmptyState, ErrorState, Input, PageHeader, SeverityBadge, Skeleton, StatusBadge, Tabs, Textarea } from "@/components/ui/primitives";
import { Dialog, useToast } from "@/components/ui/overlay";

function OptimizationRow({ rec, integration }: { rec: Recommendation; integration: any }) {
  const qc = useQueryClient();
  const { notify } = useToast();
  const [editing, setEditing] = React.useState(false);
  const [draft, setDraft] = React.useState(rec.edited_state || rec.proposed_state || "");
  const [patchValue, setPatchValue] = React.useState(typeof rec.patch?.value === "string" ? rec.patch.value : "");
  const refresh = () => { ["optimizations", "recommendations", "audit"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); };
  const onErr = (e: Error) => notify(e.message, "error");
  const approve = useMutation({ mutationFn: () => api.approve(rec.id), onSuccess: () => { notify("Approved. You can now apply it or download it."); refresh(); }, onError: onErr });
  const reject = useMutation({ mutationFn: () => api.reject(rec.id), onSuccess: () => { notify("Skipped."); refresh(); }, onError: onErr });
  const apply = useMutation({ mutationFn: () => api.apply(rec.id), onSuccess: () => { notify("Done. The change was made on your site and a backup was saved."); refresh(); }, onError: onErr });
  const regenerate = useMutation({ mutationFn: () => api.regenerate(rec.id), onSuccess: () => { notify("We looked at the page again and wrote a fresh suggestion."); refresh(); }, onError: onErr });
  const save = useMutation({ mutationFn: () => api.editRecommendation(rec.id, draft, typeof rec.patch?.value === "string" ? patchValue : null), onSuccess: () => { notify("Your change was saved."); setEditing(false); refresh(); }, onError: onErr });
  const rollback = useMutation({ mutationFn: (changeId: number) => api.rollback(changeId), onSuccess: () => { notify("Undone. The page is back to how it was."); refresh(); }, onError: onErr });
  const lastApplied = rec.changes?.filter((c) => c.status === "applied").slice(-1)[0];
  const canApply = rec.status === "approved" && !!rec.patch && integration?.configured;

  return (
    <Card className="overflow-hidden border-border/80 transition-all hover:border-border">
      {/* Header bar */}
      <div className="flex flex-col gap-4 border-b border-border bg-muted/20 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            {rec.issue && <SeverityBadge severity={rec.issue.severity} />}
            <span className="text-sm font-semibold text-foreground">{rec.issue?.title}</span>
            <StatusBadge status={rec.status} />
            <Badge tone="purple" className="text-[10px] capitalize">
              {rec.execution_status.replace(/_/g, " ")}
            </Badge>
          </div>
          <p className="mt-1.5 truncate font-mono text-xs text-muted-foreground/80">
            {shortUrl(rec.url, 90)}
          </p>
        </div>

        {/* Action button cluster */}
        <div className="flex flex-wrap items-center gap-2">
          {rec.status !== "approved" && rec.status !== "applied" && (
            <Button size="sm" onClick={() => approve.mutate()} loading={approve.isPending} className="gap-1.5">
              <Check className="h-3.5 w-3.5" /> Approve Fix
            </Button>
          )}
          {rec.status !== "rejected" && rec.status !== "applied" && (
            <Button size="sm" variant="outline" onClick={() => reject.mutate()} loading={reject.isPending} className="gap-1.5">
              <X className="h-3.5 w-3.5" /> Reject
            </Button>
          )}
          {rec.status !== "applied" && (
            <Button size="sm" variant="outline" onClick={() => setEditing(true)} className="gap-1.5">
              <Pencil className="h-3.5 w-3.5" /> Edit Copy
            </Button>
          )}
          <Button
            size="sm"
            variant="outline"
            disabled={!canApply}
            loading={apply.isPending}
            onClick={() => apply.mutate()}
            className="gap-1.5"
            title={
              !rec.patch
                ? "This recommendation is advice only, with no direct file patch."
                : !integration?.configured
                ? "Local CMS integration not configured. Download the patch file instead."
                : rec.status !== "approved"
                ? "Approve this recommendation first before applying."
                : "Apply this fix directly to your connected site"
            }
          >
            <Wand2 className="h-3.5 w-3.5" /> Apply Fix
          </Button>
          <LinkButton href={downloadUrl.patch(rec.id)} variant="outline" size="sm" className="gap-1.5">
            <Download className="h-3.5 w-3.5" /> Download Patch
          </LinkButton>
          {lastApplied && (
            <Button size="sm" variant="ghost" onClick={() => rollback.mutate(lastApplied.id)} loading={rollback.isPending} className="gap-1.5 text-amber-400">
              <Undo2 className="h-3.5 w-3.5" /> Rollback
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => regenerate.mutate()}
            loading={regenerate.isPending}
            title="Regenerate copy with AI"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Side by side state inspection */}
      <div className="grid border-b border-border divide-y divide-border lg:grid-cols-2 lg:divide-y-0 lg:divide-x">
        <div className="bg-card p-4">
          <div className="mb-2 flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Original Code / Copy</p>
            <Badge tone="red" className="text-[10px]">Current</Badge>
          </div>
          <CodeBlock className="max-h-44 text-xs font-mono">{rec.original_state || "—"}</CodeBlock>
        </div>
        <div className="bg-card p-4">
          <div className="mb-2 flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-primary">AI Proposed Resolution</p>
            <Badge tone="green" className="text-[10px]">Optimized</Badge>
          </div>
          <CodeBlock className="max-h-44 text-xs font-mono border-primary/40 bg-primary/[0.03]">
            {rec.edited_state || rec.proposed_state}
          </CodeBlock>
        </div>
      </div>

      {/* Details & Rationale */}
      <div className="grid gap-4 bg-muted/10 p-4 text-xs sm:grid-cols-3">
        <div>
          <p className="font-semibold uppercase tracking-wider text-[11px] text-muted-foreground">Strategic Rationale</p>
          <p className="mt-1 leading-relaxed text-foreground/90">{rec.reason}</p>
        </div>
        <div>
          <p className="font-semibold uppercase tracking-wider text-[11px] text-muted-foreground">Diagnostic Context</p>
          <p className="mt-1 leading-relaxed text-foreground/90">{rec.issue?.description}</p>
        </div>
        <div>
          <p className="font-semibold uppercase tracking-wider text-[11px] text-muted-foreground">Audit Trail</p>
          <ul className="mt-1 space-y-1">
            {(rec.history ?? []).slice(-4).map((h, k) => (
              <li key={k} className="text-muted-foreground">
                <span className="font-medium capitalize text-foreground/80">{h.action}</span> · {formatDate(h.created_at)}
              </li>
            ))}
            {(rec.changes ?? []).slice(-3).map((c) => (
              <li key={`c${c.id}`} className="text-muted-foreground">
                {c.integration}: <span className="font-medium text-foreground">{c.status}</span>
                {c.error ? ` — ${c.error}` : ""}
              </li>
            ))}
            {!rec.history?.length && !rec.changes?.length && (
              <li className="text-muted-foreground/60 italic">No modifications executed yet.</li>
            )}
          </ul>
        </div>
      </div>

      <Dialog
        open={editing}
        onClose={() => setEditing(false)}
        title="Customise Recommendation"
        footer={
          <div className="flex items-center justify-end gap-2">
            <Button variant="outline" size="sm" onClick={() => setEditing(false)}>Cancel</Button>
            <Button size="sm" onClick={() => save.mutate()} loading={save.isPending}>Save Changes</Button>
          </div>
        }
      >
        <div className="space-y-3">
          <p className="text-xs text-muted-foreground">
            Adjust the AI copy or technical values to match your brand style before approving or applying.
          </p>
          <Textarea
            rows={7}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            className="font-mono text-xs"
            aria-label="What we suggest instead"
          />
          {typeof rec.patch?.value === "string" && (
            <div>
              <p className="mb-1 text-xs font-medium text-foreground">Exact Patch Content to Insert</p>
              <Input
                value={patchValue}
                onChange={(e) => setPatchValue(e.target.value)}
                className="font-mono text-xs"
                aria-label="Patch value"
              />
            </div>
          )}
        </div>
      </Dialog>
    </Card>
  );
}

export default function Optimization() {
  const id = Number(useParams().id);
  const audit = useAuditRoute(id);
  const [tab, setTab] = React.useState<"queue" | "approved" | "history">("queue");
  const opt = useQuery({ queryKey: ["optimizations", id], queryFn: () => api.optimizations(id).then((r) => r.data), enabled: audit.data?.status === "completed" });
  const queue = useQuery({ queryKey: ["recommendations", id, "patchable"], queryFn: () => api.recommendations({ audit_id: id, status: ["pending"], patchable: true, limit: 30 }).then((r) => r.data), enabled: audit.data?.status === "completed" });
  const integration = opt.data?.integration;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Closed-Loop Execution"
        title="Optimization Engine"
        description="Autonomous fixes with human-in-the-loop safety. Review, approve and apply code patches or download them for your dev team."
        actions={
          <Tabs
            value={tab}
            onChange={setTab}
            items={[
              { value: "queue", label: "Review Queue" },
              { value: "approved", label: "Approved Patches" },
              { value: "history", label: "Execution Log" },
            ]}
          />
        }
      />

      {/* Safety Banner */}
      <div className={cn(
        "flex items-start gap-3.5 rounded-2xl border p-4 text-xs transition-colors",
        integration?.configured
          ? "border-emerald-500/30 bg-emerald-500/5 text-emerald-300"
          : "border-violet-500/25 bg-violet-500/5 text-muted-foreground"
      )}>
        <div className={cn(
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-xl",
          integration?.configured ? "bg-emerald-500/10 text-emerald-400" : "bg-violet-500/10 text-violet-400"
        )}>
          {integration?.configured ? <PlugZap className="h-4 w-4" /> : <ShieldAlert className="h-4 w-4" />}
        </div>
        <div className="space-y-0.5">
          <p className="font-semibold text-foreground">
            {integration?.configured ? "Connected Local Environment" : "Autonomous Safety Guardrail Active"}
          </p>
          {integration?.configured ? (
            <p>
              Site connected at <span className="font-mono text-primary font-medium">{integration.base_url}</span>. Every patch generates an atomic rollback snapshot before deployment.
            </p>
          ) : (
            <p>
              SERP AI never alters your website without explicit human approval. For each recommendation you approve, click <span className="font-semibold text-foreground">Download Patch</span> to deliver it to your engineering workflow, or verify it using the <Link to={`/app/audits/${id}/verification`} className="text-primary hover:underline font-medium">Verification Engine</Link>.
            </p>
          )}
        </div>
      </div>

      {(opt.error || queue.error) && <ErrorState error={opt.error || queue.error} />}
      {(opt.isLoading || queue.isLoading) && <Skeleton className="h-64" />}

      {tab === "queue" && queue.data && (
        queue.data.length ? (
          <div className="space-y-4">
            {queue.data.map((r) => (
              <OptimizationRow key={r.id} rec={r} integration={integration} />
            ))}
          </div>
        ) : (
          <Card>
            <EmptyState
              icon={Wand2}
              title="Optimization Queue Clear"
              description={
                <>
                  All pending patchable fixes have been reviewed. View all recommendations on the{" "}
                  <Link className="font-medium text-primary hover:underline" to={`/app/audits/${id}/recommendations`}>
                    Recommendations
                  </Link>{" "}
                  page.
                </>
              }
            />
          </Card>
        )
      )}

      {tab === "approved" && opt.data && (() => {
        const rows = opt.data.recommendations.filter((r) => r.status !== "rejected");
        return rows.length ? (
          <div className="space-y-4">
            {rows.map((r) => (
              <OptimizationRow key={r.id} rec={r} integration={integration} />
            ))}
          </div>
        ) : (
          <Card>
            <EmptyState
              title="No Approved Fixes"
              description="Approve fixes from the Review Queue or Recommendations view to prepare them for deployment."
            />
          </Card>
        );
      })()}

      {tab === "history" && opt.data && (
        <Card className="overflow-hidden border-border/80">
          <CardHeader
            title="Optimization History"
            description="Audit ledger of all applied patches, downloads and rollback operations."
          />
          {opt.data.changes.length === 0 ? (
            <EmptyState title="No Modifications Recorded" description="Changes applied or downloaded will appear in this ledger." />
          ) : (
            <CardBody className="p-0 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border bg-muted/30 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="py-3 pl-5 pr-4">Timestamp</th>
                    <th className="py-3 px-4">Fix Title</th>
                    <th className="py-3 px-4">Integration Target</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 pl-4 pr-5">Execution Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/50">
                  {opt.data.changes.map((c) => (
                    <tr key={c.id} className="hover:bg-muted/20">
                      <td className="py-3 pl-5 pr-4 text-muted-foreground font-mono">{formatDate(c.created_at)}</td>
                      <td className="py-3 px-4 font-medium text-foreground">{c.recommendation_title}</td>
                      <td className="py-3 px-4 font-mono text-[11px] text-muted-foreground">{c.integration}</td>
                      <td className="py-3 px-4"><StatusBadge status={c.status} /></td>
                      <td className="py-3 pl-4 pr-5 font-mono text-[11px] text-muted-foreground">
                        {c.error || c.details.file || (c.details.files ?? []).join(", ") || "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardBody>
          )}
        </Card>
      )}
    </div>
  );
}
