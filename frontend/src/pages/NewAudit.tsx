import * as React from "react";
import { useNavigate } from "react-router-dom";
import { useForm, Controller } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, ChevronDown, Globe, Info, SlidersHorizontal, Sparkles, Zap } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, FieldError, Input, Label, PageHeader, Switch, Textarea } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";
import { useCurrentAudit } from "@/hooks/app";

const URL_RE = /^(https?:\/\/)?([a-z0-9-]+\.)+[a-z]{2,}(:\d+)?([/?#].*)?$/i;

export function normalizeUrl(raw: string): string {
  let v = raw.trim();
  if (!/^https?:\/\//i.test(v)) v = `https://${v}`;
  try {
    const u = new URL(v);
    u.hash = "";
    return u.toString();
  } catch {
    return v;
  }
}

function validPatterns(text: string) {
  for (const line of text.split("\n").map((l) => l.trim()).filter(Boolean)) {
    try {
      new RegExp(line);
    } catch {
      return false;
    }
  }
  return true;
}

export const auditSchema = z.object({
  url: z.string().trim().min(1, "Website URL is required").regex(URL_RE, "Enter a valid website URL, e.g. https://example.com"),
  name: z.string().max(255).optional(),
  max_pages: z.coerce.number().int().min(1, "At least 1 page").max(500, "Maximum 500 pages"),
  max_depth: z.coerce.number().int().min(0).max(10, "Maximum depth is 10"),
  include_patterns: z.string().refine(validPatterns, "One or more patterns are not valid regular expressions"),
  exclude_patterns: z.string().refine(validPatterns, "One or more patterns are not valid regular expressions"),
  respect_robots: z.boolean(),
  analyze_content: z.boolean(),
  run_performance: z.boolean(),
  ai_enabled: z.boolean(),
});
type FormValues = z.infer<typeof auditSchema>;

export default function NewAudit() {
  const navigate = useNavigate();
  const { notify } = useToast();
  const { setAuditId } = useCurrentAudit();
  const settings = useQuery({ queryKey: ["settings"], queryFn: () => api.settings().then((r) => r.data) });
  const [serverError, setServerError] = React.useState<string | null>(null);

  const { register, handleSubmit, control, reset, watch, setValue, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(auditSchema),
    defaultValues: { url: "", name: "", max_pages: 50, max_depth: 3, include_patterns: "", exclude_patterns: "", respect_robots: true, analyze_content: true, run_performance: true, ai_enabled: true },
  });

  React.useEffect(() => {
    if (!settings.data) return;
    const s = settings.data;
    reset((v) => ({ ...v, max_pages: s.crawl.default_max_pages, max_depth: s.crawl.default_max_depth, respect_robots: s.defaults.respect_robots,
      run_performance: s.defaults.run_performance, analyze_content: s.defaults.analyze_content, ai_enabled: s.defaults.ai_enabled }));
  }, [settings.data, reset]);

  const urlValue = watch("url");
  const onSubmit = async (values: FormValues) => {
    setServerError(null);
    try {
      const res = await api.createAudit({
        url: normalizeUrl(values.url), name: values.name || undefined, max_pages: values.max_pages, max_depth: values.max_depth,
        include_patterns: values.include_patterns.split("\n").map((s) => s.trim()).filter(Boolean),
        exclude_patterns: values.exclude_patterns.split("\n").map((s) => s.trim()).filter(Boolean),
        respect_robots: values.respect_robots, analyze_content: values.analyze_content, run_performance: values.run_performance, ai_enabled: values.ai_enabled,
      });
      setAuditId(res.data.id);
      notify(`Audit #${res.data.id} started`);
      navigate(`/app/audits/${res.data.id}/live`);
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : "Could not start the audit";
      setServerError(msg);
      notify(msg, "error");
    }
  };

  const s = settings.data;
  const currentPages = Number(watch("max_pages"));

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        eyebrow="Autonomous Site Crawl"
        title="Check Your Website"
        description="Enter your website domain. Seven specialized agents will crawl your public pages, uncover SEO bottlenecks with HTML evidence, and propose verified fixes."
      />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
        <Card className="border-border/80 shadow-card">
          <CardHeader title="Target Website" description="We crawl public pages like Google does and never alter your website without approval." />
          <CardBody className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <Label htmlFor="url">Website URL</Label>
              <div className="relative">
                <Globe className="absolute left-3.5 top-3 h-4 w-4 text-muted-foreground" />
                <Input id="url" placeholder="https://example.com or yoursite.com" className="pl-10 text-sm font-medium" autoFocus {...register("url")} />
              </div>
              <FieldError message={errors.url?.message} />
              {urlValue && !errors.url && URL_RE.test(urlValue) && (
                <p className="mt-1.5 text-xs text-muted-foreground">
                  Crawler will target <span className="font-mono font-medium text-primary">{normalizeUrl(urlValue)}</span>
                </p>
              )}
            </div>
            <div className="sm:col-span-2">
              <Label htmlFor="name" hint="optional">Project Label</Label>
              <Input id="name" placeholder="e.g. Production Store, Marketing Blog" {...register("name")} />
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Crawl Depth & Breadth" description="Select an audit speed tier or customize pages below." />
          <CardBody className="grid gap-3 sm:grid-cols-3">
            {[
              { pages: 10, title: "Quick Snapshot", text: "10 pages · ~30 seconds", tag: "Fast" },
              { pages: 50, title: "Standard Audit", text: "50 pages · 1–2 minutes", tag: "Recommended" },
              { pages: 150, title: "Deep Health Check", text: "150 pages · 3–5 minutes", tag: "Comprehensive" },
            ].map((o) => {
              const active = currentPages === o.pages;
              return (
                <button
                  key={o.pages}
                  type="button"
                  onClick={() => setValue("max_pages", o.pages)}
                  aria-pressed={active}
                  className={
                    "relative flex flex-col justify-between rounded-xl border p-4 text-left transition-all duration-150 " +
                    (active
                      ? "border-primary bg-primary/10 shadow-glow ring-1 ring-primary/40 text-foreground"
                      : "border-border/80 bg-card/60 hover:bg-muted/60 hover:border-border text-muted-foreground")
                  }
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-semibold text-sm text-foreground">{o.title}</span>
                    <span
                      className={
                        "rounded-full px-2 py-0.5 text-[10px] font-semibold " +
                        (active ? "bg-primary text-white" : "bg-muted text-muted-foreground")
                      }
                    >
                      {o.tag}
                    </span>
                  </div>
                  <span className="text-xs text-muted-foreground">{o.text}</span>
                </button>
              );
            })}
          </CardBody>
        </Card>

        <details className="group rounded-2xl border border-border/80 bg-card/60 backdrop-blur-md overflow-hidden">
          <summary className="flex cursor-pointer items-center justify-between px-6 py-4 text-sm font-semibold hover:bg-muted/40 transition-colors">
            <span className="flex items-center gap-2 text-foreground">
              <SlidersHorizontal className="h-4 w-4 text-primary" />
              Advanced Crawl & Agent Options
            </span>
            <ChevronDown className="h-4 w-4 text-muted-foreground transition-transform duration-200 group-open:rotate-180" />
          </summary>
          <div className="space-y-4 border-t border-border/80 p-5 sm:p-6 bg-card/40">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="max_pages">Page Limit</Label>
                <Input id="max_pages" type="number" min={1} max={500} {...register("max_pages")} />
                <FieldError message={errors.max_pages?.message} />
              </div>
              <div>
                <Label htmlFor="max_depth" hint="link hops from homepage">Max Depth</Label>
                <Input id="max_depth" type="number" min={0} max={10} {...register("max_depth")} />
                <FieldError message={errors.max_depth?.message} />
              </div>
              <div>
                <Label htmlFor="include" hint="regex, one per line">Include URL Patterns</Label>
                <Textarea id="include" rows={3} placeholder="/blog/&#10;/products/" className="font-mono text-xs" {...register("include_patterns")} />
                <FieldError message={errors.include_patterns?.message} />
              </div>
              <div>
                <Label htmlFor="exclude" hint="regex, one per line">Exclude URL Patterns</Label>
                <Textarea id="exclude" rows={3} placeholder={"/tag/\n\\?page="} className="font-mono text-xs" {...register("exclude_patterns")} />
                <FieldError message={errors.exclude_patterns?.message} />
              </div>
            </div>

            <div className="border-t border-border/70 pt-4 divide-y divide-border/60">
              <Controller control={control} name="respect_robots" render={({ field }) => (
                <Switch id="robots" checked={field.value} onChange={field.onChange} label="Respect robots.txt rules" description="Skips pages disallowed by your robots.txt policy (recommended)." />
              )} />
              <Controller control={control} name="analyze_content" render={({ field }) => (
                <Switch id="content" checked={field.value} onChange={field.onChange} label="Autonomous Content Analysis" description="Inspects thin text, duplicates, and intent alignment via TF-IDF." />
              )} />
              <Controller control={control} name="run_performance" render={({ field }) => (
                <Switch id="perf" checked={field.value} onChange={field.onChange} label="Core Web Vitals & Speed"
                  description={s && !s.pagespeed.pagespeed_api && !s.pagespeed.lighthouse_cli ? "No PageSpeed API key configured — field metrics may be unavailable." : "Runs Lighthouse / PageSpeed Insights on primary pages."} />
              )} />
              <Controller control={control} name="ai_enabled" render={({ field }) => (
                <Switch id="ai" checked={field.value} onChange={field.onChange} label="Gemini AI Explanations & Rewrites"
                  description={s && !s.gemini.configured ? "Gemini is not configured — deterministic explanations will be used." : "Generates evidence-grounded copy and plain-English summaries."} />
              )} />
            </div>
          </div>
        </details>

        {serverError && (
          <div className="flex items-start gap-2.5 rounded-xl border border-red-500/25 bg-red-500/5 p-4 text-sm text-red-500">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{serverError}</span>
          </div>
        )}

        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pt-2">
          <p className="text-xs text-muted-foreground flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5 text-primary shrink-0" />
            7 parallel agents · Safe SSRF-protected crawler · No changes without approval
          </p>
          <Button type="submit" size="lg" loading={isSubmitting} className="rounded-xl px-6 py-2.5 font-semibold shrink-0">
            <span>Launch Audit</span>
            <ArrowRight className="h-4 w-4" />
          </Button>
        </div>
      </form>
    </div>
  );
}
