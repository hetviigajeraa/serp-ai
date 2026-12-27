import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  ExternalLink,
  Globe,
  Info,
  RefreshCcw,
  Sparkles,
  Wrench,
  XCircle,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorState, PageHeader, Skeleton } from "@/components/ui/primitives";

const TONE = {
  good: { ring: "border-emerald-500/50 text-emerald-500 shadow-[0_0_20px_rgba(16,185,129,0.2)]", bg: "bg-emerald-500/10" },
  warn: { ring: "border-amber-500/50 text-amber-500 shadow-[0_0_20px_rgba(245,158,11,0.2)]", bg: "bg-amber-500/10" },
  bad: { ring: "border-red-500/50 text-red-500 shadow-[0_0_20px_rgba(239,68,68,0.2)]", bg: "bg-red-500/10" },
  neutral: { ring: "border-border text-muted-foreground", bg: "bg-muted" },
} as const;

const SEV_BADGE: Record<string, "red" | "orange" | "purple" | "outline"> = {
  CRITICAL: "red",
  HIGH: "orange",
  MEDIUM: "purple",
  LOW: "outline",
};

function AreaIcon({ status }: { status: string }) {
  if (status === "good") return <CheckCircle2 className="h-5 w-5 text-emerald-500 shrink-0" aria-label="Looks good" />;
  if (status === "warn") return <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0" aria-label="Needs attention" />;
  if (status === "bad") return <XCircle className="h-5 w-5 text-red-500 shrink-0" aria-label="Needs work" />;
  return <CircleHelp className="h-5 w-5 text-muted-foreground shrink-0" aria-label="Could not check" />;
}
const AREA_TEXT: Record<string, string> = {
  good: "Healthy status",
  warn: "Attention required",
  bad: "High impact fixes needed",
  unknown: "Could not be checked",
};

function FixCard({ fix, rank, auditId, open: initiallyOpen }: { fix: any; rank?: number; auditId: number; open?: boolean }) {
  const [open, setOpen] = React.useState(!!initiallyOpen);
  return (
    <Card className="overflow-hidden border-border/80 transition-all duration-200 hover:border-primary/40">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full items-start gap-4 p-5 text-left hover:bg-muted/30 transition-colors"
      >
        {rank !== undefined && (
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-xs font-bold text-primary shadow-xs">
            #{rank}
          </span>
        )}
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-foreground text-sm sm:text-base">{fix.headline}</p>
          <p className="mt-1 text-xs sm:text-sm text-muted-foreground leading-relaxed">{fix.why}</p>
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            <Badge tone={SEV_BADGE[fix.severity] ?? "outline"}>{fix.severity_label}</Badge>
            <Badge tone="outline">
              {fix.pages_affected} {fix.pages_affected === 1 ? "page" : "pages"}
            </Badge>
            <Badge tone="outline">{fix.effort_label}</Badge>
            <Badge tone="outline">{fix.who_label}</Badge>
          </div>
        </div>
        <ChevronDown
          className={cn("mt-1.5 h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-200", open && "rotate-180")}
        />
      </button>
      {open && (
        <div className="space-y-4 border-t border-border/80 bg-muted/20 p-5 text-sm">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">What Was Detected</p>
            <p className="mt-1 text-foreground/90 leading-relaxed">{fix.what_we_saw}</p>
          </div>
          {fix.what_to_do && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Recommended Action</p>
              <p className="mt-1 whitespace-pre-line text-foreground/90 leading-relaxed">{fix.what_to_do}</p>
            </div>
          )}
          {!!fix.examples?.length && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Example URLs</p>
              <ul className="mt-1.5 space-y-1">
                {fix.examples.map((u: string) => (
                  <li key={u}>
                    <a
                      href={u}
                      target="_blank"
                      rel="noreferrer"
                      className="break-all font-mono text-xs text-primary hover:underline"
                    >
                      {u}
                    </a>
                  </li>
                ))}
              </ul>
              {fix.pages_affected > fix.examples.length && (
                <p className="mt-1 text-xs text-muted-foreground">…and {fix.pages_affected - fix.examples.length} more affected pages.</p>
              )}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-border/60 text-xs font-semibold">
            {fix.has_ready_fix && (
              <Link
                to={`/app/audits/${auditId}/optimization`}
                className="inline-flex items-center gap-1.5 text-primary hover:underline"
              >
                <Wrench className="h-3.5 w-3.5" />
                <span>Ready-made patch available</span>
              </Link>
            )}
            <Link
              to={`/app/audits/${auditId}/issues`}
              className="inline-flex items-center gap-1.5 text-muted-foreground hover:text-foreground"
            >
              <span>View full technical evidence</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            {fix.source && (
              <a
                href={fix.source.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-muted-foreground hover:text-foreground"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                <span>Public Guideline ({fix.source.publisher})</span>
              </a>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}

export default function Overview() {
  const id = Number(useParams().id);
  const q = useQuery({
    queryKey: ["overview", id],
    queryFn: () => api.overview(id).then((r) => r.data),
    refetchInterval: (query) => (query.state.data?.audit.status === "running" ? 4000 : false),
  });
  const [showAll, setShowAll] = React.useState(false);

  if (q.isLoading) return <Skeleton className="h-96 rounded-2xl" />;
  if (q.error || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data;

  if (!["completed"].includes(o.audit.status)) {
    return (
      <div className="space-y-6">
        <PageHeader title="Website Audit Report" description={o.audit.url} />
        <Card className="p-8 text-center">
          {["queued", "running"].includes(o.audit.status) ? (
            <div className="space-y-3">
              <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary animate-pulseDot">
                <Sparkles className="h-5 w-5" />
              </div>
              <p className="text-base font-semibold">Your multi-agent report is currently being prepared.</p>
              <p className="text-xs text-muted-foreground">The crawler and specialist agents are analyzing pages in parallel.</p>
              <Link to={`/app/audits/${id}/live`}>
                <Button className="mt-2" size="sm">
                  Watch Live Progress
                </Button>
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">This check did not finish ({o.audit.status}).</p>
              <Link to="/app/audits/new">
                <Button size="sm">Start a new check</Button>
              </Link>
            </div>
          )}
        </Card>
      </div>
    );
  }

  const tone = TONE[(o.grade.tone as keyof typeof TONE) ?? "neutral"];
  const rest = o.all_fixes.slice(5);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        eyebrow="Executive Report"
        title="Audit Results & Scorecard"
        description={
          <span className="flex items-center gap-1.5 font-mono text-xs">
            <Globe className="h-3.5 w-3.5 text-muted-foreground" />
            {o.audit.url} · audited {formatDate(o.audit.finished_at)}
          </span>
        }
        actions={
          <Link to="/app/audits/new">
            <Button variant="outline" size="sm">
              <RefreshCcw className="h-3.5 w-3.5" />
              <span>Re-run Audit</span>
            </Button>
          </Link>
        }
      />

      {/* Grade & Health Banner */}
      <Card className="p-6 sm:p-7 shadow-card">
        <div className="flex flex-col items-start gap-6 sm:flex-row sm:items-center">
          <div
            className={cn(
              "flex h-24 w-24 shrink-0 flex-col items-center justify-center rounded-2xl border-2 transition-transform duration-200 hover:scale-105",
              tone.ring,
              tone.bg,
            )}
          >
            <span className="text-4xl font-extrabold leading-none">{o.grade.letter}</span>
            <span className="mt-1 text-[11px] font-semibold tabular-nums">
              {o.grade.score !== null ? Math.round(o.grade.score) : "–"}/100
            </span>
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-foreground">{o.grade.label}</h2>
            </div>
            <p className="mt-1 text-sm text-muted-foreground leading-relaxed">{o.grade.sentence}</p>
            <p className="mt-3 text-xs sm:text-sm text-foreground/90 font-medium">
              We crawled <b className="font-semibold text-primary">{o.audit.pages_checked}</b> pages and detected{" "}
              <b className="font-semibold text-foreground">{o.totals.problem_types}</b> issue categories.
              {o.totals.quick_fixes > 0 && (
                <>
                  {" "}
                  <b className="font-semibold text-emerald-500">{o.totals.quick_fixes}</b> are quick fixes.
                </>
              )}
              {o.totals.you_can_do > 0 && (
                <>
                  {" "}
                  You can resolve <b className="font-semibold text-primary">{o.totals.you_can_do}</b> directly without developer assistance.
                </>
              )}
            </p>
          </div>
        </div>
      </Card>

      {o.notes.map((n: any, i: number) => (
        <div
          key={i}
          className={cn(
            "flex items-start gap-3 rounded-2xl border p-4 text-xs sm:text-sm",
            n.tone === "warn"
              ? "border-amber-500/30 bg-amber-500/5 text-amber-500"
              : "border-border/80 bg-muted/30 text-muted-foreground",
          )}
        >
          {n.tone === "warn" ? (
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
          ) : (
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
          )}
          <span>{n.text}</span>
        </div>
      ))}

      {/* Priority 5 Fixes First */}
      <section aria-labelledby="fix-first" className="space-y-3">
        <div>
          <h2 id="fix-first" className="text-lg font-bold tracking-tight text-foreground">
            Fix These First
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Ranked by expected SEO impact. Click any card to expand HTML evidence and recommended steps.
          </p>
        </div>
        {o.fix_first.length === 0 ? (
          <Card className="p-6 text-sm text-center text-muted-foreground">
            No critical problems were detected. Excellent job!
          </Card>
        ) : (
          <div className="space-y-3">
            {o.fix_first.map((f: any, i: number) => (
              <FixCard key={f.code} fix={f} rank={i + 1} auditId={id} open={i === 0} />
            ))}
          </div>
        )}
      </section>

      {/* Domain Areas Scorecard */}
      <section aria-labelledby="areas" className="space-y-3">
        <div>
          <h2 id="areas" className="text-lg font-bold tracking-tight text-foreground">
            Discipline Breakdown
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            How your site performed across the core SEO pillars.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {o.areas.map((a: any) => (
            <Card key={a.key} className="p-4 transition-all hover:border-border">
              <div className="flex items-start gap-3.5">
                <AreaIcon status={a.status} />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-foreground">{a.label}</p>
                  <p className="text-xs text-muted-foreground mt-0.5 leading-relaxed">
                    {AREA_TEXT[a.status]}
                    {a.top ? ` · biggest issue: ${a.top.toLowerCase()}` : ""}
                  </p>
                </div>
              </div>
            </Card>
          ))}
        </div>
      </section>

      {/* Additional Issues */}
      {rest.length > 0 && (
        <section aria-labelledby="more" className="space-y-3">
          <button
            type="button"
            id="more"
            onClick={() => setShowAll(!showAll)}
            className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-primary hover:underline"
            aria-expanded={showAll}
          >
            <span>{showAll ? "Hide" : "Show"} the remaining {rest.length} problems</span>
            <ChevronDown className={cn("h-4 w-4 transition-transform duration-200", showAll && "rotate-180")} />
          </button>
          {showAll && (
            <div className="space-y-3 pt-1">
              {rest.map((f: any) => (
                <FixCard key={f.code} fix={f} auditId={id} />
              ))}
            </div>
          )}
        </section>
      )}

      {/* Next Steps Guidance */}
      <Card>
        <CardHeader title="Next Recommended Steps" description="Follow this closed-loop optimization path." />
        <CardBody>
          <ol className="list-decimal space-y-2 pl-5 text-xs sm:text-sm text-muted-foreground">
            <li className="leading-relaxed">
              Work through the <strong className="text-foreground">Fix These First</strong> priority list, starting with quick on-page metadata fixes.
            </li>
            <li className="leading-relaxed">
              Open{" "}
              <Link to={`/app/audits/${id}/recommendations`} className="font-medium text-primary hover:underline">
                Fix Recommendations
              </Link>{" "}
              for ready-to-use copy suggestions, or{" "}
              <Link to={`/app/audits/${id}/optimization`} className="font-medium text-primary hover:underline">
                Apply Patches
              </Link>{" "}
              to download HTML diffs.
            </li>
            <li className="leading-relaxed">
              Once deployed, run{" "}
              <Link to={`/app/audits/${id}/verification`} className="font-medium text-primary hover:underline">
                Verify Fixes
              </Link>{" "}
              to re-crawl the page and confirm the issues are permanently resolved.
            </li>
          </ol>
        </CardBody>
      </Card>

      <p className="text-[11px] text-muted-foreground/80 leading-relaxed">
        {o.disclaimer}{" "}
        <Link to="/app/help" className="text-primary hover:underline font-medium">
          SEO Terms Glossary & Help Guide
        </Link>
      </p>
    </div>
  );
}
