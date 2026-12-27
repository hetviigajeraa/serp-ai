import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Beaker, FlaskConical, Play, Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { CATEGORY_LABEL, cn, formatDate, shortUrl } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, Input, Label, PageHeader, Progress, Select, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";

const fmt = (v: number | null | undefined, d = 3) => (v === null || v === undefined ? "—" : v.toFixed(d));

function DatasetPanel({ dataset, codes }: { dataset: any; codes: any[] }) {
  const qc = useQueryClient();
  const { notify } = useToast();
  const [url, setUrl] = React.useState("");
  const [maxPages, setMaxPages] = React.useState(10);
  const [ann, setAnn] = React.useState<Record<number, { code: string; page_url: string; relevance: number }>>({});
  const refresh = () => qc.invalidateQueries({ queryKey: ["datasets"] });
  const onErr = (e: Error) => notify(e.message, "error");
  const addItem = useMutation({ mutationFn: () => api.addItem(dataset.id, url, maxPages), onSuccess: () => { setUrl(""); refresh(); }, onError: onErr });
  const delItem = useMutation({ mutationFn: (id: number) => api.deleteItem(id), onSuccess: refresh, onError: onErr });
  const addAnn = useMutation({ mutationFn: ({ itemId, body }: { itemId: number; body: any }) => api.addAnnotation(itemId, body), onSuccess: (_d, v) => { setAnn((a) => ({ ...a, [v.itemId]: { ...a[v.itemId], code: "", page_url: a[v.itemId]?.page_url ?? "" } })); refresh(); notify("Annotation recorded"); }, onError: onErr });
  const delAnn = useMutation({ mutationFn: (id: number) => api.deleteAnnotation(id), onSuccess: refresh, onError: onErr });
  const delDs = useMutation({ mutationFn: () => api.deleteDataset(dataset.id), onSuccess: refresh, onError: onErr });

  return (
    <Card className="border-border/80">
      <CardHeader
        title={dataset.name}
        description={`${dataset.items.length} websites · ${dataset.annotation_count} expert annotations${dataset.description ? ` · ${dataset.description}` : ""}`}
        action={
          <Button variant="ghost" size="icon" aria-label="Delete dataset" onClick={() => delDs.mutate()} className="text-muted-foreground hover:text-red-400">
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        }
      />
      <CardBody className="space-y-4">
        <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); if (url.trim()) addItem.mutate(); }}>
          <Input
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://site-to-evaluate.com"
            className="min-w-[220px] flex-1 text-xs"
            aria-label="Website URL"
          />
          <Input
            type="number"
            min={1}
            max={100}
            value={maxPages}
            onChange={(e) => setMaxPages(Number(e.target.value))}
            className="w-24 font-mono text-xs"
            aria-label="Max pages"
          />
          <Button size="sm" variant="outline" type="submit" loading={addItem.isPending} className="gap-1.5">
            <Plus className="h-3.5 w-3.5" /> Add Target Site
          </Button>
        </form>

        {dataset.items.map((item: any) => {
          const a = ann[item.id] ?? { code: "", page_url: item.url, relevance: 2 };
          return (
            <div key={item.id} className="rounded-xl border border-border/70 bg-muted/10 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <p className="truncate text-xs font-semibold text-foreground">
                  {item.url} <span className="font-normal font-mono text-muted-foreground">· max {item.max_pages} pages</span>
                </p>
                <Button variant="ghost" size="icon" aria-label="Remove website" onClick={() => delItem.mutate(item.id)} className="text-muted-foreground hover:text-red-400 h-7 w-7">
                  <Trash2 className="h-3 w-3" />
                </Button>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {item.annotations.length === 0 && <span className="text-[11px] text-muted-foreground italic">No ground-truth annotations recorded yet.</span>}
                {item.annotations.map((x: any) => (
                  <Badge key={x.id} tone="outline" className="gap-1.5 text-[10px] font-mono">
                    <span className="font-bold text-primary">{x.code}</span> · {shortUrl(x.page_url, 30)} · rel {x.relevance}
                    <button aria-label="Remove annotation" onClick={() => delAnn.mutate(x.id)} className="text-muted-foreground hover:text-red-400 font-bold ml-0.5">×</button>
                  </Badge>
                ))}
              </div>

              <form className="grid gap-2 sm:grid-cols-[1fr_1.2fr_90px_auto] pt-1" onSubmit={(e) => { e.preventDefault(); if (a.code && a.page_url) addAnn.mutate({ itemId: item.id, body: a }); }}>
                <Select value={a.code} onChange={(e) => setAnn((s) => ({ ...s, [item.id]: { ...a, code: e.target.value } }))} aria-label="Issue code" className="text-xs">
                  <option value="">Issue code…</option>
                  {codes.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.title}</option>)}
                </Select>
                <Input value={a.page_url} onChange={(e) => setAnn((s) => ({ ...s, [item.id]: { ...a, page_url: e.target.value } }))} placeholder="Affected page URL" aria-label="Affected page URL" className="text-xs" />
                <Select value={a.relevance} onChange={(e) => setAnn((s) => ({ ...s, [item.id]: { ...a, relevance: Number(e.target.value) } }))} aria-label="Relevance grade" className="text-xs font-mono">
                  <option value={3}>rel 3 (high)</option>
                  <option value={2}>rel 2 (med)</option>
                  <option value={1}>rel 1 (low)</option>
                </Select>
                <Button size="sm" variant="outline" type="submit" loading={addAnn.isPending}>Annotate</Button>
              </form>
            </div>
          );
        })}
      </CardBody>
    </Card>
  );
}

function RunResults({ run }: { run: any }) {
  const variants = Object.entries(run.results?.variants ?? {}) as [string, any][];
  if (!variants.length) return null;
  const rows: [string, (v: any) => string][] = [
    ["Precision (micro)", (v) => fmt(v.classification?.micro?.precision)],
    ["Recall (micro)", (v) => fmt(v.classification?.micro?.recall)],
    ["F1-score (micro)", (v) => fmt(v.classification?.micro?.f1)],
    ["Macro-F1", (v) => fmt(v.classification?.macro_f1)],
    ["NDCG@5", (v) => fmt(v["ndcg@5"])], ["NDCG@10", (v) => fmt(v["ndcg@10"])],
    ["Precision@5", (v) => fmt(v["precision@5"])], ["Precision@10", (v) => fmt(v["precision@10"])],
    ["Evidence alignment", (v) => fmt(v.evidence_alignment)], ["Explanation completeness", (v) => fmt(v.explanation_completeness)],
    ["Recommendation relevance", () => "requires expert jury"],
    ["Task completion rate", (v) => fmt(v.task_completion_rate)], ["Avg execution time (s)", (v) => fmt(v.avg_execution_seconds, 1)],
    ["Tokens consumed", (v) => String(v.token_usage?.total_tokens ?? 0)], ["API Cost (USD)", (v) => (v.api_cost_usd === null ? "set pricing in .env" : `$${v.api_cost_usd}`)],
    ["Websites evaluated", (v) => String(v.items_evaluated)],
  ];
  const cats = Array.from(new Set(variants.flatMap(([, v]) => Object.keys(v.classification?.per_category ?? {}))));

  return (
    <div className="space-y-4 pt-3">
      <div className="overflow-x-auto rounded-xl border border-border/80">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-border bg-muted/30 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            <tr>
              <th className="py-2.5 px-4 font-medium">Empirical Metric</th>
              {variants.map(([k, v]) => (
                <th key={k} className="py-2.5 px-4 font-bold text-foreground">{v.label}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border/50">
            {rows.map(([label, f]) => (
              <tr key={label} className="hover:bg-muted/20">
                <td className="py-2 px-4 text-muted-foreground font-medium">{label}</td>
                {variants.map(([k, v]) => (
                  <td key={k} className="py-2 px-4 tabular-nums font-mono font-semibold text-foreground">{f(v)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {cats.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-border/80">
          <p className="border-b border-border bg-muted/20 px-4 py-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            Category Breakdown (F1 Score)
          </p>
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/10 text-[11px] text-muted-foreground">
              <tr>
                <th className="py-2 px-4 font-medium">Discipline</th>
                {variants.map(([k, v]) => <th key={k} className="py-2 px-4 font-medium">{v.label}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {cats.map((c) => (
                <tr key={c} className="hover:bg-muted/10">
                  <td className="py-1.5 px-4 font-medium text-muted-foreground">{CATEGORY_LABEL[c] ?? c}</td>
                  {variants.map(([k, v]) => (
                    <td key={k} className="py-1.5 px-4 tabular-nums font-mono font-semibold">{fmt(v.classification?.per_category?.[c]?.f1)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Confusion Matrices */}
      <div className="grid gap-3 md:grid-cols-3">
        {variants.map(([k, v]) => v.classification?.confusion_matrix && (
          <div key={k} className="rounded-xl border border-border/80 bg-muted/10 p-3.5 text-xs space-y-2">
            <p className="font-bold text-foreground">{v.label} Confusion Matrix</p>
            <div className="grid grid-cols-3 gap-1.5 text-center font-mono text-[11px]">
              <span />
              <span className="text-muted-foreground font-sans text-[10px]">Pred +</span>
              <span className="text-muted-foreground font-sans text-[10px]">Pred −</span>
              <span className="text-muted-foreground font-sans text-[10px] self-center">True +</span>
              <span className="rounded-lg bg-emerald-500/15 py-1 font-bold text-emerald-400">{v.classification.confusion_matrix.tp}</span>
              <span className="rounded-lg bg-muted py-1 text-muted-foreground">{v.classification.confusion_matrix.fn}</span>
              <span className="text-muted-foreground font-sans text-[10px] self-center">True −</span>
              <span className="rounded-lg bg-muted py-1 text-muted-foreground">{v.classification.confusion_matrix.fp}</span>
              <span className="rounded-lg bg-muted py-1 text-muted-foreground">{v.classification.confusion_matrix.tn}</span>
            </div>
            {v.notes?.length > 0 && <p className="mt-2 text-amber-400 text-[11px]">{v.notes[0]}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Evaluation() {
  const qc = useQueryClient();
  const { notify } = useToast();
  const meta = useQuery({ queryKey: ["eval-variants"], queryFn: () => api.evalVariants().then((r) => r.data) });
  const datasets = useQuery({ queryKey: ["datasets"], queryFn: () => api.datasets().then((r) => r.data) });
  const runs = useQuery({ queryKey: ["eval-runs"], queryFn: () => api.evalRuns().then((r) => r.data), refetchInterval: (q) => (q.state.data?.some((r: any) => ["queued", "running"].includes(r.status)) ? 3000 : false) });
  const impact = useQuery({ queryKey: ["opt-impact"], queryFn: () => api.optimizationImpact().then((r) => r.data) });
  const [name, setName] = React.useState("");
  const [runDataset, setRunDataset] = React.useState<number | "">("");
  const [variants, setVariants] = React.useState<string[]>(["rule_based", "llm_only", "full"]);
  const create = useMutation({ mutationFn: () => api.createDataset(name), onSuccess: () => { setName(""); qc.invalidateQueries({ queryKey: ["datasets"] }); }, onError: (e: Error) => notify(e.message, "error") });
  const startRun = useMutation({ mutationFn: () => api.createEvalRun(Number(runDataset), variants), onSuccess: () => { notify("Evaluation started"); qc.invalidateQueries({ queryKey: ["eval-runs"] }); }, onError: (e: Error) => notify(e.message, "error") });

  const allVariants: Record<string, string> = meta.data?.variants ?? {};

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Academic Benchmarking"
        title="Research Evaluation & Ablation"
        description="Empirically benchmark rule-based auditing vs. LLM-only prompting vs. the full SERP AI multi-agent architecture against expert-annotated ground truth."
      />

      {(datasets.error || runs.error) && <ErrorState error={datasets.error || runs.error} />}

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Datasets Column */}
        <div className="space-y-4 lg:col-span-2">
          <Card className="border-border/80">
            <CardHeader
              title="Ground-Truth Evaluation Datasets"
              description="Collections of target websites annotated with issue codes and relevance grades"
            />
            <CardBody>
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) create.mutate(); }}>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Dataset name (e.g. SMB Cohort — 20 Local Businesses)"
                  aria-label="Dataset name"
                  className="text-xs"
                />
                <Button type="submit" loading={create.isPending} size="sm" className="gap-1.5 shrink-0">
                  <Plus className="h-3.5 w-3.5" /> Create Dataset
                </Button>
              </form>
            </CardBody>
          </Card>

          {datasets.isLoading && <Skeleton className="h-40" />}
          {datasets.data?.length === 0 && (
            <Card className="border-border/80">
              <EmptyState
                icon={Beaker}
                title="No Benchmark Datasets Defined"
                description="Create a dataset, add websites, and record expert annotations before launching experiments."
              />
            </Card>
          )}
          {datasets.data?.map((d) => (
            <DatasetPanel key={d.id} dataset={d} codes={meta.data?.issue_codes ?? []} />
          ))}
        </div>

        {/* Experiment Execution Column */}
        <div className="space-y-4">
          <Card className="border-border/80">
            <CardHeader
              title="Execute Benchmark Run"
              description="Each variant crawls every website in the selected dataset"
            />
            <CardBody className="space-y-4">
              <div>
                <Label className="text-xs">Target Dataset</Label>
                <Select
                  value={runDataset}
                  onChange={(e) => setRunDataset(e.target.value ? Number(e.target.value) : "")}
                  className="w-full text-xs"
                  aria-label="Dataset"
                >
                  <option value="">Select dataset…</option>
                  {datasets.data?.map((d) => (
                    <option key={d.id} value={d.id} disabled={!d.annotation_count}>
                      {d.name}{!d.annotation_count ? " (no annotations)" : ""}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <Label className="text-xs">Architectural Variants</Label>
                <div className="space-y-2 pt-1">
                  {Object.entries(allVariants).map(([k, label]) => (
                    <label key={k} className="flex items-center gap-2.5 text-xs text-foreground/90 cursor-pointer">
                      <input
                        type="checkbox"
                        className="accent-[#8B5CF6] h-4 w-4 rounded"
                        checked={variants.includes(k)}
                        onChange={(e) => setVariants((v) => (e.target.checked ? [...v, k] : v.filter((x) => x !== k)))}
                      />
                      {label}
                    </label>
                  ))}
                </div>
              </div>

              <Button
                className="w-full gap-2"
                onClick={() => startRun.mutate()}
                loading={startRun.isPending}
                disabled={!runDataset || !variants.length}
              >
                <Play className="h-3.5 w-3.5" /> Launch Benchmark
              </Button>
              <p className="text-[11px] text-muted-foreground/80 leading-relaxed">
                The LLM-only baseline requires a configured Gemini API key. API cost is calculated if pricing values are set in backend environment variables.
              </p>
            </CardBody>
          </Card>

          <Card className="border-border/80">
            <CardHeader title="Empirical Optimization Impact" description="From production verification history" />
            <CardBody className="text-xs space-y-3">
              {!impact.data?.total ? (
                <p className="text-muted-foreground italic">No verification runs recorded yet.</p>
              ) : (
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between rounded-lg border border-border/60 bg-muted/20 p-2.5">
                    <span className="text-muted-foreground">Verified Issues</span>
                    <span className="font-mono font-bold text-foreground">{impact.data.total}</span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg border border-border/60 bg-muted/20 p-2.5">
                    <span className="text-muted-foreground">Empirical Resolution Rate</span>
                    <span className="font-mono font-bold text-emerald-400">
                      {(impact.data.resolution_rate * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="space-y-1 pt-1 font-mono text-[11px]">
                    {Object.entries(impact.data.by_status).map(([s, n]) => (
                      <div key={s} className="flex justify-between py-0.5">
                        <span className="text-muted-foreground capitalize">{s.replace(/_/g, " ")}</span>
                        <span className="font-semibold text-foreground">{n as number}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardBody>
          </Card>
        </div>
      </div>

      {/* Experiment Runs Feed */}
      <Card className="border-border/80">
        <CardHeader title="Experiment Run History" description="Empirical benchmark results computed only from actual execution logs" />
        {runs.isLoading ? (
          <div className="p-6"><Skeleton className="h-24 w-full" /></div>
        ) : !runs.data?.length ? (
          <EmptyState
            icon={FlaskConical}
            title="No Experiment Runs Conducted"
            description="Empirical metrics, variant comparisons, and confusion matrices will render here upon benchmark completion."
          />
        ) : (
          <CardBody className="space-y-4">
            {runs.data.map((r) => (
              <div
                key={r.id}
                className={cn(
                  "rounded-xl border p-5 transition-all",
                  r.status === "running" ? "border-primary/50 bg-primary/[0.02]" : "border-border/80 bg-muted/10"
                )}
              >
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-foreground">Run #{r.id}</span>
                    <StatusBadge status={r.status} />
                  </div>
                  <span className="font-mono text-xs text-muted-foreground">
                    dataset #{r.dataset_id} · [{r.variants.join(", ")}] · {formatDate(r.created_at)}
                  </span>
                </div>
                {r.status === "running" && <Progress value={r.progress} className="my-2" />}
                {r.error && <p className="text-xs text-red-400 font-semibold">{r.error}</p>}
                {r.status === "completed" && <RunResults run={r} />}
              </div>
            ))}
          </CardBody>
        )}
      </Card>
    </div>
  );
}
