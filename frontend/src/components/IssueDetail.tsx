import * as React from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, RefreshCcw, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { AGENT_LABEL, CATEGORY_LABEL, formatDate, pct } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge, CodeBlock, ErrorState, MethodBadge, Select, SeverityBadge, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { Sheet, useToast } from "@/components/ui/overlay";
import { PriorityBreakdown } from "@/components/charts/Charts";

function Section({ title, children, aside }: { title: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section className="border-t border-border/60 py-4 first:border-0 first:pt-0">
      <div className="mb-2.5 flex items-center justify-between">
        <h4 className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{title}</h4>
        {aside}
      </div>
      {children}
    </section>
  );
}

export function EvidenceView({ evidence }: { evidence: Record<string, any> }) {
  const entries = Object.entries(evidence || {}).filter(([k]) => !k.startsWith("_"));
  if (!entries.length) return <p className="text-xs text-muted-foreground italic">No structured evidence captured for this condition.</p>;
  return (
    <dl className="space-y-2 text-xs">
      {entries.map(([k, v]) => (
        <div key={k} className="grid grid-cols-[140px_1fr] gap-3 border-b border-border/40 pb-1.5 last:border-0 last:pb-0">
          <dt className="font-medium text-muted-foreground capitalize">{k.replace(/_/g, " ")}</dt>
          <dd className="min-w-0 break-words font-mono text-[11px]">
            {typeof v === "object" && v !== null ? (
              <CodeBlock className="max-h-48 p-2 text-[10px]">{JSON.stringify(v, null, 2)}</CodeBlock>
            ) : (
              String(v)
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function IssueDetailSheet({ issueId, onClose }: { issueId: number | null; onClose: () => void }) {
  const qc = useQueryClient();
  const { notify } = useToast();
  const q = useQuery({ queryKey: ["issue", issueId], queryFn: () => api.issue(issueId!).then((r) => r.data), enabled: !!issueId });
  const status = useMutation({
    mutationFn: (s: string) => api.updateIssue(issueId!, s),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["issue", issueId] }); qc.invalidateQueries({ queryKey: ["issues"] }); notify("Issue status updated"); },
  });
  const verify = useMutation({
    mutationFn: () => api.verifyIssue(issueId!),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["issue", issueId] }); qc.invalidateQueries({ queryKey: ["issues"] }); notify(`Verification complete: ${r.data.status.replace(/_/g, " ")}`); },
    onError: (e: Error) => notify(e.message, "error"),
  });
  const i = q.data;

  return (
    <Sheet open={!!issueId} onClose={onClose} title={i ? i.title : "Diagnostic Issue Details"}>
      {q.isLoading && <Skeleton className="h-64" />}
      {q.error && <ErrorState error={q.error} />}
      {i && (
        <div className="space-y-1">
          <Section title="Diagnostic Overview">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <SeverityBadge severity={i.severity} />
              <Badge tone="outline" className="text-[10px]">{CATEGORY_LABEL[i.category]}</Badge>
              <MethodBadge method={i.method} />
              <StatusBadge status={i.status} />
              <span className="font-mono text-xs text-muted-foreground">Rank #{i.rank} · {pct(i.confidence)} confidence</span>
            </div>
            <a
              href={i.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 break-all font-mono text-xs text-primary hover:underline"
            >
              {i.url} <ExternalLink className="h-3 w-3 shrink-0" />
            </a>
            <p className="mt-2.5 text-xs leading-relaxed text-foreground/90">{i.description}</p>
            <p className="mt-2 font-mono text-[11px] text-muted-foreground">
              Detected by {i.agents.map((a) => `${a} (${AGENT_LABEL[a] ?? ""})`).join(", ")} · Frequency: {i.frequency_pages} page(s) ({i.frequency_pct}%)
            </p>
          </Section>

          <Section
            title="Strategic Explanation"
            aside={
              <Badge tone={i.explanation?.source === "ai" ? "purple" : "outline"} className="gap-1 text-[10px]">
                {i.explanation?.source === "ai" ? <><Sparkles className="h-3 w-3" /> Gemini AI</> : "Deterministic"}
              </Badge>
            }
          >
            <div className="space-y-2.5 text-xs">
              <p className="font-medium text-foreground">{i.explanation?.summary}</p>
              <div className="rounded-xl border border-border/70 bg-muted/20 p-3 space-y-1">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-primary">Why It Matters</p>
                <p className="leading-relaxed text-foreground/90">{i.explanation?.why || i.why_it_matters}</p>
              </div>
              {i.explanation?.evidence_summary && (
                <p><span className="font-semibold text-muted-foreground">Evidence: </span>{i.explanation.evidence_summary}</p>
              )}
              {i.explanation?.context && (
                <p className="text-muted-foreground italic">{i.explanation.context}</p>
              )}
            </div>
          </Section>

          {!!i.explanation?.references?.length && (
            <Section title="Grounding Citations" aside={<Badge tone="outline" className="text-[10px]">{i.explanation.retrieval}</Badge>}>
              <ul className="space-y-2 text-xs">
                {i.explanation.references.map((r) => (
                  <li key={r.chunk_id} className="rounded-xl border border-border/70 bg-muted/15 p-3 space-y-1">
                    <div className="flex items-center justify-between font-mono text-[10px] text-muted-foreground">
                      <span>{r.publisher} · {r.section}</span>
                      <span className="text-violet-400 font-bold">sim {r.similarity.toFixed(2)}</span>
                    </div>
                    <p className="leading-relaxed text-foreground/90">{r.passage}</p>
                    <a
                      href={r.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-flex items-center gap-1 font-mono text-[10px] text-primary hover:underline"
                    >
                      <ExternalLink className="h-2.5 w-2.5" /> {r.title}
                    </a>
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {i.html_element && (
            <Section title="HTML DOM Evidence">
              <CodeBlock className="max-h-36 font-mono text-[11px]">{i.html_element}</CodeBlock>
            </Section>
          )}

          <Section title="Structured Diagnostic Evidence">
            <EvidenceView evidence={i.evidence ?? {}} />
          </Section>

          {i.priority && (
            <Section title="Mathematical Priority Factors">
              <PriorityBreakdown priority={i.priority} />
              <p className="mt-3 text-xs leading-relaxed text-muted-foreground">{i.priority.reason}</p>
            </Section>
          )}

          <Section title="Recommended Action">
            <p className="text-xs font-medium text-foreground">{i.fix_hint}</p>
            {i.recommendations?.[0] && (
              <Link
                to={`/app/audits/${i.audit_id}/recommendations?focus=${i.recommendations[0].id}`}
                className="mt-2.5 inline-flex items-center gap-1.5 text-xs font-semibold text-primary hover:underline"
              >
                <Sparkles className="h-3.5 w-3.5" /> View AI Generated Recommendation ({i.recommendations[0].status}) →
              </Link>
            )}
            <p className="mt-2 font-mono text-[11px] text-muted-foreground">Verification protocol: {i.verification_method}</p>
          </Section>

          {!!i.related_issues?.length && (
            <Section title="Related Diagnostic Signals">
              <ul className="space-y-1.5 text-xs">
                {i.relations?.map((r) => {
                  const ri = i.related_issues!.find((x) => x.key === r.key);
                  return ri ? (
                    <li key={r.key} className="flex items-center gap-2 rounded-lg border border-border/40 p-2">
                      <SeverityBadge severity={ri.severity} />
                      <span className="truncate font-medium">{ri.title}</span>
                      <span className="text-muted-foreground font-mono text-[10px]">— {r.label}</span>
                    </li>
                  ) : null;
                })}
              </ul>
            </Section>
          )}

          {!!i.verifications?.length && (
            <Section title="Verification History">
              <ul className="space-y-1.5 text-xs">
                {i.verifications.map((v) => (
                  <li key={v.id} className="flex items-center gap-2 font-mono text-[11px]">
                    <StatusBadge status={v.status} />
                    <span className="text-muted-foreground">{formatDate(v.verified_at)}</span>
                    <span className="truncate font-sans">{v.message}</span>
                  </li>
                ))}
              </ul>
            </Section>
          )}

          <Section title="Management Actions">
            <div className="flex flex-wrap items-center gap-2.5">
              <Select
                value={i.status}
                onChange={(e) => status.mutate(e.target.value)}
                aria-label="Issue status"
                className="text-xs"
              >
                {["open", "in_progress", "resolved", "partially_resolved", "unresolved", "ignored"].map((s) => (
                  <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
                ))}
              </Select>
              <Button
                variant="outline"
                size="sm"
                onClick={() => verify.mutate()}
                loading={verify.isPending}
                className="gap-1.5"
              >
                <RefreshCcw className="h-3.5 w-3.5" /> Re-crawl & Verify
              </Button>
            </div>
          </Section>
        </div>
      )}
    </Sheet>
  );
}
