import * as React from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ArrowRight, CircleStop, Radio, Timer } from "lucide-react";
import { api } from "@/lib/api";
import { AGENT_LABEL, cn, formatMs, parseUtc, shortUrl } from "@/lib/utils";
import { useAuditEvents, useAuditRoute, useInterval } from "@/hooks/app";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, ErrorState, PageHeader, Progress, Skeleton, StatCard, StatusBadge } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";

const STAGES = [
  { key: "validate", label: "Check address" },
  { key: "crawl", label: "Visit pages" },
  { key: "plan", label: "Plan" },
  { key: "agents", label: "Run checks" },
  { key: "diagnose", label: "Find priorities" },
  { key: "finalize", label: "Write report" },
];

const NARRATION: Record<string, string> = {
  start: "Getting started…",
  validate: "Making sure the address you entered is valid and safe to visit.",
  crawl: "Visiting your pages the way Google would, and reading what is on them.",
  plan: "Deciding which checks to run on which pages.",
  agents: "Six specialist checkers are reading your pages: access, page content, writing, search words, speed and site layout.",
  diagnose: "Combining everything the checkers found and working out what matters most.",
  finalize: "Writing your report.",
};

export default function LiveMonitor() {
  const id = Number(useParams().id);
  const audit = useAuditRoute(id);
  const active = !!audit.data && ["queued", "running"].includes(audit.data.status);
  const { events, connected } = useAuditEvents(id, !!audit.data);
  const agents = useQuery({ queryKey: ["audit-agents", id], queryFn: () => api.auditAgents(id).then((r) => r.data), refetchInterval: active ? 2500 : false });
  const { notify } = useToast();
  const navigate = useNavigate();
  const wasActive = React.useRef(false);
  React.useEffect(() => {
    if (active) wasActive.current = true;
    else if (wasActive.current && audit.data?.status === "completed") navigate(`/app/audits/${id}`);
  }, [active, audit.data?.status, id, navigate]);
  const cancel = useMutation({ mutationFn: () => api.cancelAudit(id), onSuccess: () => notify("Cancelling audit…"), onError: (e: Error) => notify(e.message, "error") });
  const [now, setNow] = React.useState(Date.now());
  useInterval(() => setNow(Date.now()), active ? 1000 : null);
  const logRef = React.useRef<HTMLDivElement>(null);
  const [follow, setFollow] = React.useState(true);

  const logs = React.useMemo(() => events.filter((e) => e.type === "agent_log" || e.type === "stage" || (e.type === "crawl" && e.kind !== "page_crawled") || e.type.startsWith("audit_") || (e.type === "agent" && e.status !== "running")), [events]);
  const crawled = React.useMemo(() => events.filter((e) => e.type === "crawl" && e.kind === "page_crawled").slice(-12).reverse(), [events]);
  const lastCrawl = React.useMemo(() => [...events].reverse().find((e) => e.type === "crawl" && e.kind === "page_crawled"), [events]);
  const errors = React.useMemo(() => events.filter((e) => e.level === "error" || e.level === "warning" || e.type === "audit_failed"), [events]);

  React.useEffect(() => {
    if (follow && logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [logs.length, follow]);

  if (audit.isLoading) return <Skeleton className="h-96" />;
  if (audit.error || !audit.data) return <ErrorState error={audit.error} onRetry={() => audit.refetch()} />;
  const a = audit.data;
  const started = a.started_at ? parseUtc(a.started_at).getTime() : null;
  const elapsed = started ? (a.finished_at ? parseUtc(a.finished_at).getTime() - started : now - started) : 0;
  const stage = a.status === "completed" ? "done" : a.stage;
  const stageIdx = stage === "done" ? STAGES.length : Math.max(0, STAGES.findIndex((s) => s.key === (["start"].includes(stage) ? "validate" : stage)));
  const agentsRunning = agents.data?.some((x) => x.agent_code !== "A7" && x.status === "running");
  const findingsSoFar = agents.data?.filter((x) => x.agent_code !== "A7").reduce((s, x) => s + (x.findings_count || 0), 0) ?? 0;
  const processed = lastCrawl?.processed ?? a.pages_processed;
  const discovered = lastCrawl?.discovered ?? a.pages_discovered;

  return (
    <div>
      <PageHeader
        eyebrow={<span className="inline-flex items-center gap-1.5"><Radio className={cn("h-3 w-3", connected && active ? "text-primary" : "")} /> {active ? (connected ? "Live stream connected" : "Reconnecting…") : "Audit finished"}</span>}
        title="Checking your website"
        description={<a href={a.website.url} target="_blank" rel="noreferrer" className="hover:text-primary">{a.website.url}</a>}
        actions={
          <>
            <StatusBadge status={a.status} />
            {active && <Button variant="danger" size="sm" onClick={() => cancel.mutate()} loading={cancel.isPending}><CircleStop className="h-3.5 w-3.5" />Cancel</Button>}
            {a.status === "completed" && <Link to={`/app/audits/${a.id}`}><Button size="sm">See my report <ArrowRight className="h-3.5 w-3.5" /></Button></Link>}
          </>
        }
      />

      {active && (
        <Card className="mb-4 border-primary/40 bg-gradient-to-r from-primary/10 via-card to-card p-5 text-sm shadow-glow" role="status" aria-live="polite">
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-primary animate-ping" />
            <p className="font-bold text-foreground text-sm sm:text-base">{NARRATION[a.stage] ?? NARRATION.start}</p>
          </div>
          <p className="mt-1.5 text-xs text-muted-foreground leading-relaxed">
            {a.stage === "crawl" && discovered ? `${processed} of ${Math.min(discovered, a.config?.max_pages ?? discovered)} pages crawled so far. ` : ""}
            All 7 agents are streaming progress. You can leave this view at any time; your audit is continuously persisted in the database.
          </p>
        </Card>
      )}

      <Card className="mb-4 p-6 shadow-card">
        <div className="mb-3 flex items-center justify-between text-xs">
          <span className="font-semibold text-muted-foreground uppercase tracking-wider text-[11px]">Audit Pipeline Progress</span>
          <span className="tabular-nums font-bold text-primary font-mono text-sm">{Math.round(a.progress)}%</span>
        </div>
        <Progress value={a.progress} className="h-2.5" />
        <div className="mt-6 grid grid-cols-2 gap-2.5 sm:grid-cols-6">
          {STAGES.map((s, i) => {
            const isActive = (s.key === "agents" ? agentsRunning || stage === "plan" : s.key === stage || (s.key === "validate" && stage === "start")) && active;
            const done = i < stageIdx || (s.key === "agents" && ["diagnose", "finalize", "done"].includes(stage));
            return (
              <div
                key={s.key}
                className={cn(
                  "rounded-xl border px-3 py-2.5 text-xs font-medium transition-all duration-200",
                  isActive
                    ? "border-primary bg-primary/15 text-primary shadow-glow ring-1 ring-primary/40 font-semibold"
                    : done
                    ? "border-emerald-500/40 bg-emerald-500/5 text-foreground"
                    : "border-border/80 bg-card/60 text-muted-foreground",
                )}
              >
                <div className="flex items-center gap-2">
                  <span
                    className={cn(
                      "h-2 w-2 rounded-full shrink-0",
                      isActive ? "bg-primary animate-pulse" : done ? "bg-emerald-500" : "bg-muted-foreground/40",
                    )}
                  />
                  <span className="truncate">{s.label}</span>
                </div>
              </div>
            );
          })}
        </div>
        {a.status === "failed" && <p className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-500 font-medium">{a.error}</p>}
        {a.status === "cancelled" && <p className="mt-4 text-xs text-muted-foreground">This audit was cancelled. Partial data was not persisted.</p>}
      </Card>

      <div className="mb-4 grid grid-cols-2 gap-3.5 lg:grid-cols-5">
        <StatCard label="Pages Discovered" value={discovered} />
        <StatCard label="Pages Crawled" value={`${processed} / ${a.config.max_pages}`} />
        <StatCard label="Signals Captured" value={a.status === "completed" ? a.total_issues : findingsSoFar} hint={a.status === "completed" ? "deduplicated" : "raw observations"} />
        <StatCard label="Elapsed Time" value={formatMs(elapsed)} icon={Timer} />
        <StatCard label="Warnings & Flags" value={errors.length} tone={errors.length ? "text-amber-500" : undefined} />
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader title="Agent Swarm Status" description="Real-time execution telemetry from LangGraph graph" />
          <CardBody className="grid gap-2.5 sm:grid-cols-2">
            {(agents.data ?? []).map((ag) => (
              <motion.div
                layout
                key={ag.agent_code}
                className={cn(
                  "rounded-xl border p-3.5 transition-all duration-200",
                  ag.status === "running"
                    ? "border-primary bg-primary/10 shadow-glow ring-1 ring-primary/30"
                    : "border-border/80 bg-card/60",
                )}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="flex h-5 w-6 items-center justify-center rounded-md bg-primary/10 font-mono text-[11px] font-bold text-primary">
                      {ag.agent_code}
                    </span>
                    <span className="text-xs font-semibold text-foreground">{AGENT_LABEL[ag.agent_code]}</span>
                  </div>
                  <StatusBadge status={ag.status} />
                </div>
                <div className="mt-3 flex items-center gap-3 text-[11px] text-muted-foreground font-mono">
                  <span>{ag.tasks_completed}/{ag.tasks_assigned || "—"} tasks</span>
                  <span>·</span>
                  <span>{ag.findings_count} {ag.agent_code === "A7" ? "issues" : "findings"}</span>
                  {ag.duration_ms ? <span>· {formatMs(ag.duration_ms)}</span> : null}
                </div>
                {ag.latest_activity && <p className="mt-2 truncate text-[11px] text-muted-foreground/90 font-sans" title={ag.latest_activity}>{ag.latest_activity}</p>}
                {ag.error && <p className="mt-2 truncate text-[11px] text-red-500 font-medium" title={ag.error}>{ag.error}</p>}
              </motion.div>
            ))}
          </CardBody>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Live Crawl Queue" description={a.status === "completed" ? "Crawl completed" : "Recent HTTP response codes"} />
          <CardBody className="space-y-2">
            {crawled.length === 0 && <p className="text-xs text-muted-foreground py-6 text-center">{active ? "Waiting for the crawler…" : "No live crawl events in this session."}</p>}
            {crawled.map((e) => (
              <div key={e.id} className="flex items-center gap-2.5 rounded-lg border border-border/60 bg-muted/20 px-2.5 py-1.5 text-xs font-mono">
                <span className={cn("w-10 font-bold", Number(e.status ?? 0) >= 400 ? "text-red-500" : Number(e.status ?? 0) >= 300 ? "text-amber-500" : "text-emerald-500")}>
                  {e.status ?? "ERR"}
                </span>
                <span className="truncate text-muted-foreground" title={e.url}>{shortUrl(e.url ?? "", 42)}</span>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader
          title="Streaming Orchestrator Log"
          description={`${logs.length} telemetry events logged`}
          action={
            <label className="flex items-center gap-2 text-xs font-medium text-muted-foreground cursor-pointer">
              <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} className="rounded accent-[#8B5CF6]" />
              <span>Auto-scroll</span>
            </label>
          }
        />
        <div ref={logRef} className="scrollbar-thin mx-6 mb-6 h-80 overflow-y-auto rounded-xl border border-border/80 bg-background/95 p-4 font-mono text-[11.5px] leading-relaxed shadow-inner">
          {logs.length === 0 && <span className="text-muted-foreground">Waiting for events…</span>}
          {logs.map((e) => (
            <div key={e.id} className="flex gap-3 py-0.5 hover:bg-muted/30 rounded px-1">
              <span className="shrink-0 text-muted-foreground/60">{e.ts ? new Date(e.ts).toLocaleTimeString() : ""}</span>
              <span className={cn("w-9 shrink-0 font-bold", e.agent ? "text-primary" : "text-muted-foreground")}>{e.agent ?? "SYS"}</span>
              <span className={cn(e.level === "error" || e.type === "audit_failed" ? "text-red-500" : e.level === "warning" ? "text-amber-500" : "text-foreground/90")}>
                {e.message ?? (e.type === "agent" ? `${e.status} — ${e.findings ?? 0} findings in ${formatMs(e.duration_ms)}` : e.kind ? `${e.kind.replace(/_/g, " ")} ${e.urls ?? e.pages ?? e.count ?? ""}` : e.type)}
              </span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
