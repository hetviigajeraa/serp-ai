import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileSpreadsheet, FileText, Globe } from "lucide-react";
import { api, downloadUrl } from "@/lib/api";
import { formatDate, shortUrl, healthTone, cn } from "@/lib/utils";
import { useCurrentAudit } from "@/hooks/app";
import { LinkButton } from "@/components/ui/button";
import { Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Select, Skeleton } from "@/components/ui/primitives";

const REPORTS = [
  {
    type: "pdf",
    title: "Executive PDF Audit Dossier",
    description: "Full-color C-level report featuring health scores, category scorecards, priority-ranked issues, deterministic evidence, AI explanations, and closed-loop verification history.",
    icon: FileText,
  },
  {
    type: "issues",
    title: "Diagnostic Issues Ledger (CSV)",
    description: "Every detected problem with severity, SEO category, priority score, confidence level, detection methodology, and technical evidence.",
    icon: FileSpreadsheet,
  },
  {
    type: "category",
    title: "Category Breakdown (CSV)",
    description: "Aggregated issue distributions and severity tallies across Architecture, Performance, Content, Indexability, Security, and Mobile.",
    icon: FileSpreadsheet,
  },
  {
    type: "priority",
    title: "Priority Factors Matrix (CSV)",
    description: "Explainable multi-criteria priority breakdown exposing S, I, F, C factors, mathematical weights, and ranking justifications.",
    icon: FileSpreadsheet,
  },
  {
    type: "recommendations",
    title: "Recommendation Catalog (CSV)",
    description: "Structured before-and-after states, human approval statuses, patch files, and suggested copywriting.",
    icon: FileSpreadsheet,
  },
  {
    type: "verification",
    title: "Closed-Loop Verification Report (CSV)",
    description: "Empirical before-and-after audit logs documenting pre-fix baseline states vs. live re-crawl telemetry.",
    icon: FileSpreadsheet,
  },
];

export default function Reports() {
  const { auditId } = useCurrentAudit();
  const audits = useQuery({ queryKey: ["audits", "completed"], queryFn: () => api.audits({ status: "completed", limit: 100 }).then((r) => r.data) });
  const [selected, setSelected] = React.useState<number | null>(null);

  React.useEffect(() => {
    if (selected || !audits.data?.length) return;
    setSelected(audits.data.find((a) => a.id === auditId)?.id ?? audits.data[0].id);
  }, [audits.data, auditId, selected]);

  const a = audits.data?.find((x) => x.id === selected);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Export Center"
        title="Audit Reports & Data Exports"
        description="On-demand report generation from immutable audit records. Export high-res PDF presentations or granular CSV data files."
        actions={
          audits.data?.length ? (
            <Select
              value={selected ?? ""}
              onChange={(e) => setSelected(Number(e.target.value))}
              aria-label="Select audit"
              className="w-72 text-xs font-medium"
            >
              {audits.data.map((x) => (
                <option key={x.id} value={x.id}>
                  #{x.id} · {x.website.name} · {formatDate(x.finished_at, false)}
                </option>
              ))}
            </Select>
          ) : undefined
        }
      />

      {audits.error && <ErrorState error={audits.error} onRetry={() => audits.refetch()} />}
      {audits.isLoading && <Skeleton className="h-64" />}
      {audits.data && !audits.data.length && (
        <Card className="border-border/80">
          <EmptyState
            icon={FileText}
            title="No Completed Audits Available"
            description="Reports and CSV exports are generated as soon as an audit finishes running."
          />
        </Card>
      )}

      {a && (
        <>
          {/* Target project header card */}
          <Card className="border-border/80 bg-gradient-to-r from-card via-card to-violet-500/[0.03]">
            <CardBody className="flex flex-wrap items-center justify-between gap-6 p-6 text-sm">
              <div className="flex items-center gap-3.5">
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-violet-500/10 text-primary border border-violet-500/20">
                  <Globe className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Target Project</p>
                  <p className="text-base font-bold text-foreground">{a.website.name}</p>
                  <p className="font-mono text-xs text-muted-foreground">{shortUrl(a.website.url, 50)}</p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-8">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">SEO Health</p>
                  <p className={cn("text-2xl font-black tabular-nums font-mono", healthTone(a.health_score))}>
                    {a.health_score}<span className="text-xs font-normal text-muted-foreground">/100</span>
                  </p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Total Issues</p>
                  <p className="text-2xl font-black tabular-nums font-mono text-foreground">{a.total_issues}</p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Pages Crawled</p>
                  <p className="text-2xl font-black tabular-nums font-mono text-foreground">{a.pages_processed}</p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Completed</p>
                  <p className="font-mono text-xs text-foreground/90">{formatDate(a.finished_at)}</p>
                </div>
              </div>
            </CardBody>
          </Card>

          {/* Report Options Grid */}
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {REPORTS.map((r) => {
              const isPdf = r.type === "pdf";
              return (
                <Card
                  key={r.type}
                  className={cn(
                    "flex flex-col justify-between border-border/80 transition-all hover:border-violet-500/40",
                    isPdf && "border-primary/40 bg-gradient-to-b from-card to-violet-500/[0.04]"
                  )}
                >
                  <CardHeader
                    title={
                      <span className="flex items-center gap-2.5 text-sm font-bold text-foreground">
                        <r.icon className={cn("h-4 w-4", isPdf ? "text-primary" : "text-muted-foreground")} />
                        {r.title}
                      </span>
                    }
                  />
                  <CardBody className="flex flex-1 flex-col justify-between gap-5 pt-0">
                    <p className="text-xs leading-relaxed text-muted-foreground">{r.description}</p>
                    <LinkButton
                      href={isPdf ? downloadUrl.pdf(a.id) : downloadUrl.csv(a.id, r.type)}
                      variant={isPdf ? "primary" : "outline"}
                      className="self-start gap-1.5 text-xs"
                    >
                      <Download className="h-3.5 w-3.5" />
                      {isPdf ? "Generate PDF Dossier" : "Download CSV"}
                    </LinkButton>
                  </CardBody>
                </Card>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
