import * as React from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Download, Pencil, Search, Sparkles, X } from "lucide-react";
import { api, downloadUrl } from "@/lib/api";
import type { Recommendation } from "@/lib/types";
import { copyText, pct, shortUrl, cn } from "@/lib/utils";
import { useAuditRoute } from "@/hooks/app";
import { Button, LinkButton } from "@/components/ui/button";
import { Badge, Card, CodeBlock, EmptyState, ErrorState, Input, MethodBadge, PageHeader, Select, SeverityBadge, Skeleton, StatusBadge, Textarea } from "@/components/ui/primitives";
import { Dialog, useToast } from "@/components/ui/overlay";
import { EvidenceView } from "@/components/IssueDetail";

function RecommendationCard({ rec, onEdit, focused }: { rec: Recommendation; onEdit: (r: Recommendation) => void; focused: boolean }) {
  const qc = useQueryClient();
  const { notify } = useToast();
  const ref = React.useRef<HTMLDivElement>(null);
  const [showEvidence, setShowEvidence] = React.useState(focused);
  React.useEffect(() => { if (focused) ref.current?.scrollIntoView({ behavior: "smooth", block: "center" }); }, [focused]);
  const refresh = () => { qc.invalidateQueries({ queryKey: ["recommendations"] }); qc.invalidateQueries({ queryKey: ["optimizations"] }); };
  const approve = useMutation({ mutationFn: () => api.approve(rec.id), onSuccess: () => { notify("Approved. Go to Apply fixes when you are ready."); refresh(); }, onError: (e: Error) => notify(e.message, "error") });
  const reject = useMutation({ mutationFn: () => api.reject(rec.id), onSuccess: () => { notify("Skipped. We will not use this one."); refresh(); }, onError: (e: Error) => notify(e.message, "error") });
  const i = rec.issue!;
  const proposal = rec.edited_state || rec.proposed_state || "";
  return (
    <Card className={cn("overflow-hidden border-border/80 transition-all duration-200 shadow-card", focused && "border-primary/80 ring-2 ring-primary/30 shadow-glow")}>
      <div ref={ref} className="flex flex-col gap-4 p-5 sm:p-6 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <SeverityBadge severity={i.severity} />
            <span className="text-xs text-muted-foreground" title="Higher means fix sooner">
              Importance <span className="font-bold text-primary">{i.priority_score?.toFixed(0)}/100</span>
            </span>
            <span className="text-xs text-muted-foreground" title="Model confidence score">· {pct(rec.confidence)} confidence</span>
            <Badge tone={rec.source === "ai" ? "purple" : "outline"}>
              {rec.source === "ai" ? <><Sparkles className="h-3 w-3" />AI Generated Fix</> : "Deterministic Standard"}
            </Badge>
            <StatusBadge status={rec.status} />
          </div>
          <h3 className="text-base font-bold text-foreground">{i.title}</h3>
          <a href={rec.url} target="_blank" rel="noreferrer" className="text-xs font-mono text-muted-foreground hover:text-primary transition-colors block mt-0.5 truncate max-w-xl">
            {shortUrl(rec.url, 80)}
          </a>
          <p className={cn("mt-2 text-xs leading-relaxed font-medium", rec.notes.length ? "text-amber-500" : "text-muted-foreground")}>
            {rec.notes.length ? "Review carefully: this rule may be intentional for your specific site structure (see note below)."
              : rec.patch ? "Low-risk patch: modifies targeted HTML tags on this single page. Safe to preview."
              : "Informational recommendation: strategic advice without direct code modification."}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2 pt-1 sm:pt-0">
          <Button size="sm" onClick={() => approve.mutate()} loading={approve.isPending} disabled={rec.status === "approved" || rec.status === "applied"}>
            <Check className="h-3.5 w-3.5" />Approve Fix
          </Button>
          <Button size="sm" variant="outline" onClick={() => reject.mutate()} loading={reject.isPending} disabled={rec.status === "rejected" || rec.status === "applied"}>
            <X className="h-3.5 w-3.5" />Reject
          </Button>
          <Button size="sm" variant="outline" onClick={() => onEdit(rec)} disabled={rec.status === "applied"}>
            <Pencil className="h-3.5 w-3.5" />Edit Copy
          </Button>
          <Button size="icon" variant="ghost" aria-label="Copy the suggestion" onClick={() => copyText(proposal)?.then(() => notify("Copied to clipboard"))}>
            <Copy className="h-3.5 w-3.5" />
          </Button>
          <LinkButton href={downloadUrl.patch(rec.id)} variant="ghost" size="icon">
            <Download className="h-3.5 w-3.5" />
          </LinkButton>
        </div>
      </div>
      <div className="grid gap-px border-t border-border/80 bg-border/60 lg:grid-cols-2">
        <div className="bg-card/90 p-5 sm:p-6 space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Original Problem Detected</p>
          <p className="text-sm font-medium text-foreground">{i.explanation?.summary || i.description}</p>
          <p className="pt-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Why It Matters</p>
          <p className="text-xs sm:text-sm text-muted-foreground leading-relaxed">{i.explanation?.why || i.why_it_matters}</p>
          <p className="pt-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Current Page State</p>
          <CodeBlock className="max-h-44 text-xs font-mono">{rec.original_state || "—"}</CodeBlock>
        </div>
        <div className="bg-card/90 p-5 sm:p-6 space-y-2">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-primary">Proposed Remediation</p>
            {rec.edited_state && <Badge tone="purple">User Modified</Badge>}
          </div>
          <CodeBlock className="max-h-56 border-primary/40 bg-primary/5 text-xs font-mono">{proposal}</CodeBlock>
          <p className="pt-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Rationale & Mechanism</p>
          <p className="text-xs sm:text-sm text-muted-foreground leading-relaxed">{rec.reason}</p>
          {rec.ai_rationale && (
            <p className="mt-2 rounded-xl bg-primary/10 border border-primary/20 p-2.5 text-xs text-primary leading-relaxed flex items-start gap-1.5">
              <Sparkles className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>{rec.ai_rationale}</span>
            </p>
          )}
          {rec.notes.map((n, k) => (
            <p key={k} className="mt-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-500 font-medium">
              {n}
            </p>
          ))}
          <p className="pt-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Verification Plan</p>
          <p className="text-xs text-muted-foreground leading-relaxed">{rec.verification_method}</p>
        </div>
      </div>
      <div className="border-t border-border/80 px-6 py-3 bg-card/60 flex items-center justify-between">
        <button className="text-xs font-semibold text-primary hover:underline" onClick={() => setShowEvidence((v) => !v)}>
          {showEvidence ? "Hide Technical Evidence" : "Inspect Raw Evidence & Selector →"}
        </button>
        <span className="text-[11px] text-muted-foreground">Recommendation #{rec.id}</span>
      </div>
      {showEvidence && (
        <div className="border-t border-border/80 bg-background/60 p-5 space-y-3">
          {i.html_element && <CodeBlock>{i.html_element}</CodeBlock>}
          <EvidenceView evidence={i.evidence} />
          <div className="flex items-center gap-2 text-xs text-muted-foreground pt-1">
            <MethodBadge method={i.method} /> {i.priority_reason}
          </div>
        </div>
      )}
    </Card>
  );
}

export default function Recommendations() {
  const id = Number(useParams().id);
  const audit = useAuditRoute(id);
  const [params] = useSearchParams();
  const focus = params.get("focus") ? Number(params.get("focus")) : null;
  const [status, setStatus] = React.useState("pending");
  const [search, setSearch] = React.useState("");
  const [editing, setEditing] = React.useState<Recommendation | null>(null);
  const [draft, setDraft] = React.useState("");
  const [patchDraft, setPatchDraft] = React.useState("");
  const [limit, setLimit] = React.useState(20);
  const qc = useQueryClient();
  const { notify } = useToast();

  const q = useQuery({
    queryKey: ["recommendations", id, status, search, limit, focus],
    queryFn: () => api.recommendations({ audit_id: id, status: status ? [status] : [], q: search, limit }).then((r) => r),
    enabled: audit.data?.status === "completed",
  });
  const focused = useQuery({ queryKey: ["recommendation", focus], queryFn: () => api.recommendation(focus!).then((r) => r.data), enabled: !!focus });
  const save = useMutation({
    mutationFn: () => api.editRecommendation(editing!.id, draft, editing?.patch && typeof editing.patch.value === "string" ? patchDraft : null),
    onSuccess: () => { notify("Saved. Now approve your version."); setEditing(null); qc.invalidateQueries({ queryKey: ["recommendations"] }); qc.invalidateQueries({ queryKey: ["recommendation"] }); },
    onError: (e: Error) => notify(e.message, "error"),
  });
  const openEdit = (r: Recommendation) => { setEditing(r); setDraft(r.edited_state || r.proposed_state || ""); setPatchDraft(typeof r.patch?.value === "string" ? r.patch.value : ""); };

  const list = q.data?.data ?? [];
  const items = focused.data && !list.some((r) => r.id === focused.data!.id) ? [focused.data, ...list] : list;
  return (
    <div>
      <PageHeader title="How to fix" description="Each card is one fix we suggest. Nothing changes on your website unless you approve it and then apply it."
        actions={
          <>
            <div className="relative"><Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" /><Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search fixes…" className="w-52 pl-8" aria-label="Search recommendations" /></div>
            <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status filter">
              <option value="">All</option><option value="pending">Waiting for you</option><option value="approved">Approved</option><option value="applied">Done</option><option value="rejected">Skipped</option>
            </Select>
          </>
        } />
      {q.error && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isLoading && <div className="space-y-3">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-72" />)}</div>}
      {!q.isLoading && audit.data?.status === "completed" && items.length === 0 && <Card><EmptyState icon={Sparkles} title="Nothing here" description="Try another choice in the list at the top right." /></Card>}
      <div className="space-y-3">
        {items.map((r) => <RecommendationCard key={r.id} rec={r} onEdit={openEdit} focused={r.id === focus} />)}
      </div>
      {(q.data?.meta.total ?? 0) > limit && <div className="mt-4 flex justify-center"><Button variant="outline" size="sm" onClick={() => setLimit((l) => l + 20)}>Show more ({(q.data?.meta.total ?? 0) - limit} remaining)</Button></div>}

      <Dialog open={!!editing} onClose={() => setEditing(null)} title="Change the suggestion"
        footer={<><Button variant="outline" size="sm" onClick={() => setEditing(null)}>Cancel</Button><Button size="sm" onClick={() => save.mutate()} loading={save.isPending} disabled={!draft.trim()}>Save my change</Button></>}>
        <p className="mb-2 text-xs text-muted-foreground">After you save, the fix goes back to "waiting for you" so you can approve your version.</p>
        <Textarea rows={8} value={draft} onChange={(e) => setDraft(e.target.value)} className="font-mono text-xs" aria-label="Proposed state" />
        {editing?.patch && typeof editing.patch.value === "string" && (
          <div className="mt-3">
            <p className="mb-1 text-xs font-medium">The exact text that will be placed on the page</p>
            <Input value={patchDraft} onChange={(e) => setPatchDraft(e.target.value)} aria-label="Patch value" />
          </div>
        )}
      </Dialog>
    </div>
  );
}
