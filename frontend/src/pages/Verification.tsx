import * as React from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck, ChevronDown, RefreshCcw, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate, shortUrl } from "@/lib/utils";
import { useAuditRoute } from "@/hooks/app";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, CodeBlock, EmptyState, ErrorState, PageHeader, SeverityBadge, Skeleton, StatCard, StatusBadge } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";

export default function Verification() {
  const id = Number(useParams().id);
  const audit = useAuditRoute(id);
  const qc = useQueryClient();
  const { notify } = useToast();
  const ready = audit.data?.status === "completed";
  const vers = useQuery({ queryKey: ["verifications", id], queryFn: () => api.verifications(id).then((r) => r.data), enabled: ready });
  const pendingRecs = useQuery({ queryKey: ["recommendations", id, "to-verify"], queryFn: () => api.recommendations({ audit_id: id, status: ["approved", "applied"], limit: 100 }).then((r) => r.data), enabled: ready });
  const refresh = () => ["verifications", "recommendations", "issues", "issue", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const verifyAll = useMutation({ mutationFn: () => api.verifyApproved(id), onSuccess: (r) => { notify(`Checked ${r.data.length} fix(es)`); refresh(); }, onError: (e: Error) => notify(e.message, "error") });
  const verifyOne = useMutation({ mutationFn: (issueId: number) => api.verifyIssue(issueId), onSuccess: (r) => { notify(`Result: ${r.data.status.replace(/_/g, " ")}`); refresh(); }, onError: (e: Error) => notify(e.message, "error") });
  const regenerate = useMutation({ mutationFn: (recId: number) => api.regenerate(recId), onSuccess: () => { notify("Wrote a fresh suggestion for you"); refresh(); }, onError: (e: Error) => notify(e.message, "error") });

  const counts = (vers.data ?? []).reduce<Record<string, number>>((acc, v) => ({ ...acc, [v.status]: (acc[v.status] ?? 0) + 1 }), {});
  const verifiedIssueIds = new Set((vers.data ?? []).map((v) => v.issue_id));
  const awaiting = (pendingRecs.data ?? []).filter((r) => r.issue && r.issue.status !== "resolved");

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Closed-Loop Verification"
        title="Check My Fixes"
        description="After deploying a fix to production, SERP AI re-crawls the live target URL and mathematically verifies whether the diagnostic condition has cleared."
        actions={
          <Button
            onClick={() => verifyAll.mutate()}
            loading={verifyAll.isPending}
            disabled={!awaiting.length}
            className="gap-2"
          >
            <RefreshCcw className="h-3.5 w-3.5" /> Verify All Pending ({awaiting.length})
          </Button>
        }
      />

      {/* KPI Stats */}
      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <StatCard label="Resolved Fixes" value={counts.resolved ?? 0} tone="text-emerald-400" />
        <StatCard label="Partially Resolved" value={counts.partially_resolved ?? 0} tone="text-amber-400" />
        <StatCard label="Still Open" value={counts.unresolved ?? 0} tone={counts.unresolved ? "text-red-400" : undefined} />
        <StatCard label="Check Incomplete" value={counts.verification_failed ?? 0} />
      </div>

      {(vers.error || pendingRecs.error) && <ErrorState error={vers.error || pendingRecs.error} />}

      {/* Awaiting verification */}
      <Card className="overflow-hidden border-border/80">
        <CardHeader
          title="Awaiting Verification"
          description="Approved fixes deployed to production awaiting autonomous re-crawl confirmation"
        />
        {pendingRecs.isLoading ? (
          <div className="p-6"><Skeleton className="h-24 w-full" /></div>
        ) : !awaiting.length ? (
          <EmptyState
            title="All Approved Fixes Verified"
            description="When you approve recommendations and apply them to your site, they will queue here for live validation."
          />
        ) : (
          <div className="divide-y divide-border/50">
            {awaiting.map((r) => (
              <div
                key={r.id}
                className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between hover:bg-muted/20 transition-colors"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    {r.issue && <SeverityBadge severity={r.issue.severity} />}
                    <span className="truncate text-sm font-semibold text-foreground">{r.issue?.title}</span>
                    <StatusBadge status={r.issue?.status ?? "open"} />
                  </div>
                  <p className="mt-1 truncate font-mono text-xs text-muted-foreground">
                    {shortUrl(r.url, 80)} · fix status: <span className="font-semibold text-foreground/80">{r.status}</span>
                    {verifiedIssueIds.has(r.issue_id) ? " · previously checked" : ""}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => verifyOne.mutate(r.issue_id)}
                    loading={verifyOne.isPending && verifyOne.variables === r.issue_id}
                    className="gap-1.5"
                  >
                    <RefreshCcw className="h-3.5 w-3.5" /> Verify Now
                  </Button>
                  {r.issue?.status === "unresolved" && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => regenerate.mutate(r.id)}
                      loading={regenerate.isPending && regenerate.variables === r.id}
                      className="text-primary hover:text-primary gap-1"
                    >
                      <Sparkles className="h-3.5 w-3.5" /> Suggest Alternative Fix
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Verification Ledger */}
      <Card className="overflow-hidden border-border/80">
        <CardHeader
          title="Differential Verification Results"
          description="Autonomous before-and-after audit logs comparing original page state to live re-crawl telemetry"
        />
        {vers.isLoading ? (
          <div className="p-6"><Skeleton className="h-40 w-full" /></div>
        ) : !vers.data?.length ? (
          <EmptyState
            icon={CheckCheck}
            title="No Verification Executions Logged"
            description="Live re-crawl verification runs will document empirical before-and-after evidence here."
          />
        ) : (
          <CardBody className="space-y-3 p-5">
            {vers.data.map((v) => (
              <details
                key={v.id}
                className="group rounded-xl border border-border/80 bg-muted/10 transition-all hover:border-border"
              >
                <summary className="flex cursor-pointer list-none items-center gap-3.5 px-4 py-3.5 select-none">
                  <StatusBadge status={v.status} />
                  <span className="min-w-0 flex-1 truncate text-xs font-semibold text-foreground">
                    {v.issue_title}{" "}
                    <span className="font-mono text-muted-foreground font-normal">— {shortUrl(v.url ?? "", 50)}</span>
                  </span>
                  <span className="rounded-md bg-muted px-2 py-0.5 font-mono text-[11px] text-muted-foreground">
                    {v.previous_status?.replace(/_/g, " ")} → <span className="font-semibold text-foreground">{v.status.replace(/_/g, " ")}</span>
                  </span>
                  <span className="hidden text-xs text-muted-foreground sm:block font-mono">
                    {formatDate(v.verified_at)}
                  </span>
                  <ChevronDown className="h-4 w-4 text-muted-foreground transition-transform group-open:rotate-180" />
                </summary>
                <div className="border-t border-border bg-card p-4 space-y-3">
                  <div className="rounded-lg border border-border/60 bg-muted/20 p-3 text-xs text-foreground/90">
                    <span className="font-semibold text-primary">Verdict:</span> {v.message}
                  </div>
                  <div className="grid gap-3 lg:grid-cols-2">
                    <div>
                      <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Baseline State (Pre-Fix)</p>
                      <CodeBlock className="max-h-64 font-mono text-[11px] border-border/60">
                        {JSON.stringify(v.previous_evidence, null, 2)}
                      </CodeBlock>
                    </div>
                    <div>
                      <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-primary">Live Re-Crawl State (Post-Fix)</p>
                      <CodeBlock className="max-h-64 font-mono text-[11px] border-primary/30 bg-primary/[0.02]">
                        {JSON.stringify(v.current_evidence, null, 2)}
                      </CodeBlock>
                    </div>
                  </div>
                </div>
              </details>
            ))}
          </CardBody>
        )}
      </Card>
    </div>
  );
}
