import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Activity, Boxes, Cpu, Terminal } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate, formatMs, shortUrl, cn } from "@/lib/utils";
import { useAuditEvents, useCurrentAudit } from "@/hooks/app";
import { Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Select, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { AgentFlow, type NodeState } from "@/components/AgentFlow";

function toNode(status?: string): NodeState {
  if (!status) return "idle";
  if (["completed"].includes(status)) return "completed";
  if (status === "running") return "running";
  if (status === "failed") return "failed";
  if (status === "partial") return "partial";
  if (status === "skipped") return "skipped";
  return "idle";
}

export default function Observatory() {
  const [params, setParams] = useSearchParams();
  const { auditId: current } = useCurrentAudit();
  const selected = params.get("audit") ? Number(params.get("audit")) : current ?? undefined;
  const audits = useQuery({ queryKey: ["audits", "observatory"], queryFn: () => api.audits({ limit: 50 }).then((r) => r.data) });
  const q = useQuery({
    queryKey: ["agents-activity", selected],
    queryFn: () => api.agentsActivity(selected).then((r) => r.data),
    refetchInterval: (query) => (query.state.data?.running ? 2000 : false),
  });
  const audit = q.data?.audit;
  const running = !!q.data?.running;
  const { events } = useAuditEvents(audit?.id ?? 0, running);
  const recentLogs = events.filter((e) => e.type === "agent_log").slice(-8).reverse();

  if (q.isLoading) return <Skeleton className="h-[600px]" />;
  if (q.error) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const agents: any[] = q.data.agents;
  const byCode = Object.fromEntries(agents.map((a) => [a.code, a.current]));
  const states: Record<string, NodeState> = {};
  if (audit) {
    const st = audit.status;
    const stage = audit.stage;
    states.input = "completed";
    states.crawl = stage === "crawl" && running ? "running" : ["plan", "diagnose", "finalize", "completed"].includes(stage) || st === "completed" ? "completed" : stage === "validate" ? "idle" : st === "failed" ? "failed" : "idle";
    states.orchestrator = running ? "running" : st === "completed" ? "completed" : st === "failed" ? "failed" : "idle";
    for (const code of ["A1", "A2", "A3", "A4", "A5", "A6", "A7"]) states[code] = toNode(byCode[code]?.status);
    if (st === "completed") states.recommend = "completed";
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Telemetry & Intelligence"
        title="Agent Observatory"
        description="Real-time execution telemetry and state coordination for the 7 specialized autonomous SERP AI agents, orchestrated by LangGraph."
        actions={
          <Select
            value={selected ?? ""}
            onChange={(e) => setParams(e.target.value ? { audit: e.target.value } : {})}
            aria-label="Select audit"
            className="w-64 text-xs font-medium"
          >
            <option value="">Most recent audit</option>
            {audits.data?.map((a) => (
              <option key={a.id} value={a.id}>
                #{a.id} · {a.website.name} · {a.status}
              </option>
            ))}
          </Select>
        }
      />

      {/* Architecture Flow Canvas */}
      <Card className="overflow-hidden border-border/80">
        <CardHeader
          title="Multi-Agent Pipeline Architecture"
          description={
            audit ? (
              <span className="flex items-center gap-2">
                Audit #{audit.id} · <span className="font-mono text-foreground font-semibold">{shortUrl(audit.website.url, 40)}</span> · <StatusBadge status={audit.status} />
              </span>
            ) : (
              "Idle State — Standby for audit dispatch"
            )
          }
        />
        <CardBody className="py-6">
          <AgentFlow states={states} stage={audit?.stage} />
          {running && recentLogs.length > 0 && (
            <div className="mx-auto mt-6 max-w-3xl space-y-1.5 rounded-xl border border-violet-500/20 bg-[#0B0C12] p-4 font-mono text-[11px] shadow-glow">
              <div className="flex items-center gap-2 text-violet-400 font-semibold mb-2">
                <Terminal className="h-3.5 w-3.5" /> Live Agent Telemetry Stream
              </div>
              {recentLogs.map((e) => (
                <div key={e.id} className="flex items-center gap-2">
                  <span className="rounded bg-violet-500/20 px-1 py-0.2 font-bold text-violet-300">{e.agent}</span>
                  <span className="text-muted-foreground">{e.message}</span>
                </div>
              ))}
            </div>
          )}
        </CardBody>
      </Card>

      {!audit && (
        <Card className="border-border/80">
          <EmptyState
            icon={Boxes}
            title="No Agent Activity Recorded"
            description="Run an audit to view live agent handoffs and token telemetry."
            action={
              <Link to="/app/audits/new" className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary hover:underline">
                Launch an audit <Activity className="h-3.5 w-3.5" />
              </Link>
            }
          />
        </Card>
      )}

      {/* Agents Roster */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {agents.map((a, idx) => {
          const c = a.current;
          const isRunning = c?.status === "running";
          return (
            <motion.div
              key={a.code}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.03 }}
            >
              <Card className={cn(
                "h-full border-border/80 transition-all hover:border-violet-500/40",
                isRunning && "border-primary shadow-glow"
              )}>
                <div className="p-5 flex flex-col justify-between h-full">
                  <div>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="rounded-md border border-violet-500/30 bg-violet-500/10 px-2 py-0.5 font-mono text-xs font-bold text-violet-400">
                            {a.code}
                          </span>
                          <h3 className="text-sm font-bold text-foreground">{a.name}</h3>
                        </div>
                        <p className="mt-1.5 text-xs font-semibold text-primary">{a.responsibility}</p>
                      </div>
                      {c ? <StatusBadge status={c.status} /> : <Badge tone="outline">idle</Badge>}
                    </div>

                    <p className="mt-3 text-xs leading-relaxed text-muted-foreground">{a.description}</p>

                    <div className="mt-4 grid grid-cols-4 gap-2 rounded-xl border border-border/60 bg-muted/20 p-2.5 text-center">
                      {[
                        ["Assigned", c?.tasks_assigned ?? "—"],
                        ["Completed", c?.tasks_completed ?? "—"],
                        [a.code === "A7" ? "Issues" : "Findings", c?.findings_count ?? "—"],
                        ["Duration", c?.duration_ms ? formatMs(c.duration_ms) : "—"],
                      ].map(([l, v]) => (
                        <div key={l as string}>
                          <div className="text-sm font-bold font-mono text-foreground">{v as any}</div>
                          <div className="text-[10px] uppercase font-semibold text-muted-foreground">{l}</div>
                        </div>
                      ))}
                    </div>

                    <div className="mt-3.5 space-y-1 font-mono text-[11px]">
                      <p className="truncate text-muted-foreground" title={c?.latest_activity}>
                        <Cpu className="mr-1.5 inline h-3 w-3 text-primary" />
                        {c?.latest_activity || "No active task in progress"}
                      </p>
                      {c?.error && <p className="truncate text-red-400 font-semibold" title={c.error}>Error: {c.error}</p>}
                      {c?.notes?.length > 0 && !c.error && (
                        <p className="line-clamp-2 text-muted-foreground/80 font-sans" title={c.notes.join("\n")}>{c.notes[0]}</p>
                      )}
                      {c?.finished_at && (
                        <p className="text-muted-foreground/70 font-sans text-[10px]">
                          Finished {formatDate(c.finished_at)}{c.attempts > 1 ? ` · ${c.attempts} attempts` : ""}
                        </p>
                      )}
                    </div>

                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {a.technologies.map((t: string) => (
                        <Badge key={t} tone="outline" className="text-[10px] font-mono">{t}</Badge>
                      ))}
                    </div>
                  </div>

                  <div className="mt-4 border-t border-border pt-3">
                    <div className="text-[11px] font-mono text-muted-foreground">
                      All-time: <span className="font-semibold text-foreground">{a.totals.runs ?? 0}</span> runs ·{" "}
                      <span className="font-semibold text-foreground">{a.totals.findings ?? 0}</span> findings · avg{" "}
                      <span className="font-semibold text-foreground">{formatMs(a.totals.avg_duration_ms)}</span>
                    </div>

                    <details className="mt-2 text-[11px]">
                      <summary className="cursor-pointer text-muted-foreground hover:text-foreground font-medium select-none">
                        View Schemas & Issue Codes
                      </summary>
                      <div className="mt-2 space-y-1 rounded-lg border border-border/60 bg-muted/20 p-2 font-mono text-[10px] text-muted-foreground">
                        {Object.entries(a.input_schema).map(([k, v]) => (
                          <p key={k}><span className="text-primary">in.{k}</span>: {v as string}</p>
                        ))}
                        {Object.entries(a.output_schema).map(([k, v]) => (
                          <p key={k}><span className="text-emerald-400">out.{k}</span>: {v as string}</p>
                        ))}
                        <p className="break-words font-semibold text-violet-300 pt-1 border-t border-border/50">
                          {a.issue_codes.join(", ")}
                        </p>
                      </div>
                    </details>
                  </div>
                </div>
              </Card>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
