import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Files,
  Gauge,
  Globe,
  ListChecks,
  Plus,
  Sparkles,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { AGENT_LABEL, formatDate, healthTone, shortUrl, timeAgo, cn } from "@/lib/utils";
import {
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  StatCard,
  StatusBadge,
} from "@/components/ui/primitives";
import { CategoryBars, HealthLine, SeverityDonut } from "@/components/charts/Charts";

export default function Dashboard() {
  const q = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard().then((r) => r.data),
    refetchInterval: (query) => (query.state.data?.running_audits ? 4000 : 30000),
  });

  if (q.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Command Center" description="Overview of autonomous multi-agent SEO intelligence." />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      </div>
    );
  }
  if (q.error) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data;

  if (!d.total_audits) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Autonomous SEO Engine"
          title="Welcome to SERP AI"
          description="Your autonomous SEO teammate. Enter a website address to generate an instant, plain-English technical and on-page diagnosis."
        />
        <Card className="border-primary/30 shadow-glow">
          <EmptyState
            icon={Globe}
            title="Run your first autonomous website audit"
            description="It takes under two minutes. We crawl your public pages, analyze 60+ signals across 7 specialist agents, and provide verified fixes with zero code changes without your approval."
            action={
              <Link
                to="/app/audits/new"
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-violet-500/25 hover:from-violet-500 hover:to-indigo-500 transition-all duration-150"
              >
                <Plus className="h-4 w-4" />
                <span>Start Website Audit</span>
              </Link>
            }
          />
        </Card>
        <div className="grid gap-4 sm:grid-cols-3">
          {[
            {
              title: "1. Autonomous Site Crawl",
              desc: "Maps internal links, robots.txt, sitemaps, and Core Web Vitals safely and politely.",
            },
            {
              title: "2. Multi-Agent Prioritization",
              desc: "Six domain agents analyze concurrently; A7 calculates mathematical priority PS = w·(S,I,F,C).",
            },
            {
              title: "3. Closed-Loop Verification",
              desc: "Approve ready-made fixes and verify their resolution automatically with live differential re-crawls.",
            },
          ].map((item) => (
            <Card key={item.title} className="p-5">
              <p className="text-sm font-semibold text-foreground">{item.title}</p>
              <p className="mt-1.5 text-xs text-muted-foreground leading-relaxed">{item.desc}</p>
            </Card>
          ))}
        </div>
      </div>
    );
  }

  const series = (d.health_series as any[]).map((p) => ({
    label: `${p.site.slice(0, 12)} #${p.audit_id}`,
    health_score: p.health_score,
  }));

  return (
    <div className="space-y-6">
      {/* Top Banner & Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full border border-primary/25 bg-primary/10 px-3 py-0.5 text-[11px] font-semibold text-primary mb-1.5">
            <Sparkles className="h-3 w-3" />
            <span>Autonomous Intelligence</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
            SEO Command Center
          </h1>
          <p className="text-xs sm:text-sm text-muted-foreground mt-0.5">
            Real-time synthesis across {d.websites_audited} website{d.websites_audited === 1 ? "" : "s"} and 7 specialized agents.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {d.running_audits ? (
            <span className="inline-flex items-center gap-2 rounded-full border border-primary/40 bg-primary/10 px-3 py-1.5 text-xs font-semibold text-primary shadow-glow">
              <span className="h-2 w-2 rounded-full bg-primary animate-ping" />
              {d.running_audits} Audit{d.running_audits === 1 ? "" : "s"} Running
            </span>
          ) : null}
          <Link
            to="/app/audits/new"
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-4 py-2 text-xs sm:text-sm font-semibold text-white shadow-md shadow-violet-500/25 hover:from-violet-500 hover:to-indigo-500 transition-all duration-150"
          >
            <Plus className="h-4 w-4" />
            <span>New Audit</span>
          </Link>
        </div>
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <StatCard
          label="Websites Audited"
          value={d.websites_audited}
          icon={Globe}
          hint={`${d.total_audits} total checks logged`}
        />
        <StatCard
          label="Pages Crawled"
          value={d.pages_crawled.toLocaleString()}
          icon={Files}
          hint="Polite SSRF-safe crawls"
        />
        <StatCard
          label="Total Issues Found"
          value={d.total_issues.toLocaleString()}
          icon={ListChecks}
          hint="Grounded in HTML evidence"
        />
        <StatCard
          label="Average Health Score"
          value={d.average_health ?? "—"}
          icon={Gauge}
          tone={healthTone(d.average_health)}
          hint="Weighted multi-agent score"
        />
        <StatCard
          label="Critical Severity"
          value={d.critical_issues}
          icon={AlertOctagon}
          tone={d.critical_issues ? "text-red-500" : undefined}
          hint="Immediate indexation threats"
        />
        <StatCard
          label="High Priority Issues"
          value={d.high_issues}
          icon={AlertTriangle}
          tone={d.high_issues ? "text-amber-500" : undefined}
          hint="Direct search visibility impact"
        />
        <StatCard
          label="Issues Verified Resolved"
          value={d.issues_resolved}
          icon={CheckCircle2}
          tone="text-emerald-500"
          hint="Confirmed by differential re-crawl"
        />
        <StatCard
          label="Recommendations Ready"
          value={(d.recommendation_counts.approved ?? 0) + (d.recommendation_counts.applied ?? 0)}
          icon={Zap}
          hint={`${d.recommendation_counts.pending ?? 0} awaiting review`}
        />
      </div>

      {/* Charts Section */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="SEO Health Trajectory"
            description="Overall domain health score over successive audits"
          />
          <CardBody>
            <HealthLine points={series} height={230} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader
            title="Severity Breakdown"
            description="Across all analyzed issues"
          />
          <CardBody>
            <SeverityDonut counts={d.severity_distribution} height={180} />
          </CardBody>
        </Card>
      </div>

      {/* Category Breakdown & Agent Team Performance */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Issues by SEO Discipline"
            description="Distribution across Technical, On-Page, Content, Keyword, and Performance"
          />
          <CardBody>
            <CategoryBars counts={d.category_distribution} height={230} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader
            title="Agent Execution Roster"
            description="Parallel agent run status"
            action={
              <Link
                to="/app/observatory"
                className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
              >
                Observatory <ArrowRight className="h-3 w-3" />
              </Link>
            }
          />
          <CardBody className="space-y-2.5">
            {Object.keys(AGENT_LABEL).map((code) => {
              const s = d.agent_summary[code] || {};
              const total = Object.values(s).reduce((a: number, b: any) => a + b, 0) as number;
              const ok = (s.completed ?? 0) + (s.partial ?? 0);
              return (
                <div
                  key={code}
                  className="flex items-center justify-between rounded-xl border border-border/60 bg-muted/30 px-3 py-2 text-xs"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span className="flex h-5 w-6 items-center justify-center rounded-md bg-primary/10 font-mono text-[11px] font-bold text-primary">
                      {code}
                    </span>
                    <span className="truncate font-medium text-foreground">{AGENT_LABEL[code]}</span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-muted-foreground">
                      {ok}/{total} runs
                    </span>
                    {s.failed ? (
                      <span className="rounded-full bg-red-500/10 px-2 py-0.5 text-[10px] font-semibold text-red-500">
                        {s.failed} err
                      </span>
                    ) : (
                      <span className="h-2 w-2 rounded-full bg-emerald-500" />
                    )}
                  </div>
                </div>
              );
            })}
          </CardBody>
        </Card>
      </div>

      {/* Recent Audits & Live Activity Feed */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2 overflow-hidden">
          <CardHeader
            title="Recent Audits"
            description="Latest crawled domains and health scores"
            action={
              <Link to="/app/audits" className="text-xs font-semibold text-primary hover:underline">
                View all past checks →
              </Link>
            }
          />
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-y border-border/80 bg-muted/40 text-left text-xs font-medium text-muted-foreground">
                <tr>
                  <th className="px-6 py-3 font-semibold">Website</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Health Score</th>
                  <th className="px-4 py-3 font-semibold">Issues</th>
                  <th className="px-6 py-3 text-right font-semibold">Audit Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {d.recent_audits.map((a: any) => (
                  <tr key={a.id} className="hover:bg-muted/30 transition-colors">
                    <td className="px-6 py-3.5">
                      <Link
                        to={a.status === "completed" ? `/app/audits/${a.id}` : `/app/audits/${a.id}/live`}
                        className="font-semibold text-foreground hover:text-primary transition-colors flex items-center gap-1.5"
                      >
                        <Globe className="h-3.5 w-3.5 text-muted-foreground" />
                        <span>{a.website.name}</span>
                      </Link>
                      <div className="text-xs text-muted-foreground font-mono mt-0.5">
                        {shortUrl(a.website.url, 38)}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={a.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={cn(
                          "inline-flex items-center px-2.5 py-0.5 rounded-full font-bold text-xs tabular-nums",
                          healthTone(a.health_score),
                        )}
                      >
                        {a.health_score !== null ? `${a.health_score} / 100` : "—"}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 tabular-nums font-semibold text-foreground">
                      {a.total_issues}
                    </td>
                    <td className="px-6 py-3.5 text-right text-xs text-muted-foreground">
                      {formatDate(a.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Live Agent Stream"
            description="Recent orchestrator events"
          />
          <CardBody className="space-y-3">
            {d.recent_activity.length === 0 && (
              <p className="text-xs text-muted-foreground py-4 text-center">No recent activity logged.</p>
            )}
            {d.recent_activity.map((e: any, i: number) => (
              <div key={i} className="flex gap-3 text-xs items-start">
                <span
                  className={cn(
                    "mt-1 h-2 w-2 shrink-0 rounded-full",
                    e.level === "error"
                      ? "bg-red-500 shadow-[0_0_6px_rgba(239,68,68,0.5)]"
                      : e.agent
                      ? "bg-primary shadow-[0_0_6px_rgba(139,92,246,0.5)]"
                      : "bg-slate-400",
                  )}
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-foreground">{e.message}</p>
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    Audit #{e.audit_id} · {timeAgo(e.created_at)}
                  </p>
                </div>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
