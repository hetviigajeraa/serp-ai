import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, KeyRound, Moon, Sliders, Sparkles, Sun } from "lucide-react";
import { api } from "@/lib/api";
import { useTheme } from "@/hooks/app";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorState, Input, Label, PageHeader, Skeleton, Switch } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";

function SecretField({ label, masked, configured, onSave, onClear, saving }: { label: string; masked: string; configured: boolean; onSave: (v: string) => void; onClear: () => void; saving: boolean }) {
  const [value, setValue] = React.useState("");
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between">
        <Label className="text-xs">{label}</Label>
        {configured ? (
          <Badge tone="green" className="text-[10px]">Connected</Badge>
        ) : (
          <Badge tone="outline" className="text-[10px]">Not Configured</Badge>
        )}
      </div>
      <div className="flex gap-2">
        <Input
          type="password"
          autoComplete="off"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={configured ? masked : "Enter API key"}
          aria-label={label}
          className="font-mono text-xs"
        />
        <Button
          variant="outline"
          size="sm"
          onClick={() => { onSave(value); setValue(""); }}
          disabled={!value.trim()}
          loading={saving}
        >
          Save
        </Button>
        {configured && <Button variant="ghost" size="sm" onClick={onClear} className="text-red-400 hover:text-red-300">Clear</Button>}
      </div>
      <p className="text-[11px] text-muted-foreground/80">Stored securely on the backend only. Key values are never transmitted to the browser.</p>
    </div>
  );
}

export default function SettingsPage() {
  const qc = useQueryClient();
  const { notify } = useToast();
  const { theme, setTheme } = useTheme();
  const q = useQuery({ queryKey: ["settings"], queryFn: () => api.settings().then((r) => r.data) });
  const save = useMutation({
    mutationFn: (values: Record<string, any>) => api.updateSettings(values),
    onSuccess: (r) => { qc.setQueryData(["settings"], r.data); qc.invalidateQueries({ queryKey: ["health"] }); notify("Settings updated successfully"); },
    onError: (e: Error) => notify(e.message, "error"),
  });
  const test = useMutation({ mutationFn: () => api.testGemini(), onSuccess: (r) => notify(r.data.message, r.data.ok ? "success" : "error"), onError: (e: Error) => notify(e.message, "error") });
  const [crawl, setCrawl] = React.useState({ default_max_pages: 50, default_max_depth: 3, rate_limit_seconds: 0.3 });
  const [weights, setWeights] = React.useState({ severity: 0.4, impact: 0.3, frequency: 0.2, confidence: 0.1 });
  const [model, setModel] = React.useState("");

  React.useEffect(() => {
    if (!q.data) return;
    setCrawl({ default_max_pages: q.data.crawl.default_max_pages, default_max_depth: q.data.crawl.default_max_depth, rate_limit_seconds: q.data.crawl.rate_limit_seconds });
    setWeights(q.data.priority_weights);
    setModel(q.data.gemini.model);
  }, [q.data]);

  if (q.isLoading) return <Skeleton className="h-96" />;
  if (q.error) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const s = q.data;
  const weightSum = Object.values(weights).reduce((a, b) => a + Number(b), 0);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        eyebrow="Configuration"
        title="Settings & System Controls"
        description="Integrations, crawl parameters, explainable priority weights and environment preferences."
      />

      {/* AI Intelligence API Key */}
      <Card className="border-border/80">
        <CardHeader
          title={<span className="flex items-center gap-2"><KeyRound className="h-4 w-4 text-primary" />Google Gemini API</span>}
          description="Powers contextual natural-language explanations, intent classification, and automated copywriting. SERP AI works deterministically if omitted."
        />
        <CardBody className="space-y-4">
          <SecretField
            label="Gemini API Key"
            masked={s.gemini.api_key_masked}
            configured={s.gemini.configured}
            saving={save.isPending}
            onSave={(v) => save.mutate({ gemini_api_key: v })}
            onClear={() => save.mutate({ gemini_api_key: null })}
          />
          <div>
            <Label className="text-xs">Model Identifier</Label>
            <div className="flex gap-2">
              <Input
                value={model}
                onChange={(e) => setModel(e.target.value)}
                aria-label="Gemini model"
                className="font-mono text-xs"
              />
              <Button
                variant="outline"
                size="sm"
                onClick={() => save.mutate({ gemini_model: model })}
                disabled={!model.trim() || model === s.gemini.model}
              >
                Save Model
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => test.mutate()}
                loading={test.isPending}
                disabled={!s.gemini.configured}
                className="gap-1.5"
              >
                <Sparkles className="h-3.5 w-3.5 text-primary" /> Test Connection
              </Button>
            </div>
          </div>
        </CardBody>
      </Card>

      {/* PageSpeed */}
      <Card className="border-border/80">
        <CardHeader
          title="Google PageSpeed Insights & Lighthouse"
          description={`Lighthouse CLI: ${s.pagespeed.lighthouse_cli ? "Detected & active" : "Not installed"} · Performance diagnostics are recorded when measured.`}
        />
        <CardBody>
          <SecretField
            label="PageSpeed API Key"
            masked={s.pagespeed.api_key_masked}
            configured={s.pagespeed.configured}
            saving={save.isPending}
            onSave={(v) => save.mutate({ pagespeed_api_key: v })}
            onClear={() => save.mutate({ pagespeed_api_key: null })}
          />
        </CardBody>
      </Card>

      {/* Database */}
      <Card className="border-border/80">
        <CardHeader title={<span className="flex items-center gap-2"><Database className="h-4 w-4 text-primary" />Database Infrastructure</span>} />
        <CardBody className="grid grid-cols-2 gap-4 text-xs">
          <div className="rounded-xl border border-border/60 bg-muted/20 p-3">
            <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-semibold">Connection Status</p>
            <p className="mt-1">{s.database.connected ? <Badge tone="green">Connected & Healthy</Badge> : <Badge tone="red">Unavailable</Badge>}</p>
          </div>
          <div className="rounded-xl border border-border/60 bg-muted/20 p-3">
            <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-semibold">Dialect Engine</p>
            <p className="mt-1 text-sm font-bold font-mono text-foreground capitalize">{s.database.dialect}</p>
          </div>
          <div className="col-span-2 rounded-xl border border-border/60 bg-muted/20 p-3">
            <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-semibold">Data Storage Location</p>
            <p className="mt-1 font-mono text-xs text-foreground/90 break-all">{s.database.location}</p>
          </div>
          {s.database.error && <p className="col-span-2 text-red-400 font-medium">{s.database.error}</p>}
        </CardBody>
      </Card>

      {/* Crawl Defaults */}
      <Card className="border-border/80">
        <CardHeader
          title="Crawler Parameters & Safety"
          description={`User Agent: ${s.crawl.user_agent} · Request Timeout: ${s.crawl.timeout}s · SSRF Network Guardrail: ${s.crawl.allow_private_networks ? "Private access allowed" : "Strict public internet only"}`}
        />
        <CardBody className="space-y-4">
          <div className="grid gap-3.5 sm:grid-cols-3">
            <div>
              <Label className="text-xs">Default Page Limit</Label>
              <Input
                type="number"
                min={1}
                max={s.crawl.hard_max_pages}
                value={crawl.default_max_pages}
                onChange={(e) => setCrawl({ ...crawl, default_max_pages: Number(e.target.value) })}
                className="font-mono text-xs"
              />
            </div>
            <div>
              <Label className="text-xs">Max Crawl Depth</Label>
              <Input
                type="number"
                min={0}
                max={10}
                value={crawl.default_max_depth}
                onChange={(e) => setCrawl({ ...crawl, default_max_depth: Number(e.target.value) })}
                className="font-mono text-xs"
              />
            </div>
            <div>
              <Label className="text-xs" hint="seconds">Politeness Delay</Label>
              <Input
                type="number"
                step="0.1"
                min={0}
                max={10}
                value={crawl.rate_limit_seconds}
                onChange={(e) => setCrawl({ ...crawl, rate_limit_seconds: Number(e.target.value) })}
                className="font-mono text-xs"
              />
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={() => save.mutate(crawl)}>Save Crawl Defaults</Button>
        </CardBody>
      </Card>

      {/* Audit Defaults */}
      <Card className="border-border/80">
        <CardHeader title="Audit Execution Defaults" description="Initial toggle states when starting a new audit" />
        <CardBody className="divide-y divide-border/60">
          <Switch checked={s.defaults.respect_robots} onChange={(v) => save.mutate({ default_respect_robots: v })} label="Honor robots.txt directives" description="Strictly respect Disallow rules set by webmasters" />
          <Switch checked={s.defaults.analyze_content} onChange={(v) => save.mutate({ default_analyze_content: v })} label="Natural language & keyword analysis" description="Run semantic extraction on body text" />
          <Switch checked={s.defaults.run_performance} onChange={(v) => save.mutate({ default_run_performance: v })} label="Core Web Vitals & speed benchmarks" description="Record TTFB and page loading metrics" />
          <Switch checked={s.defaults.ai_enabled} onChange={(v) => save.mutate({ default_ai_enabled: v })} label="Generate AI recommendation copy" description="Use LLM to draft proposed meta tags and patches" />
        </CardBody>
      </Card>

      {/* Priority Weights */}
      <Card className="border-border/80">
        <CardHeader
          title={<span className="flex items-center gap-2"><Sliders className="h-4 w-4 text-primary" />Mathematical Priority Weights</span>}
          description="PS = w₁·Severity + w₂·Impact + w₃·Frequency + w₄·Confidence — sum must equal 1.00. Applied to newly initiated audits."
        />
        <CardBody className="space-y-4">
          <div className="grid gap-3.5 sm:grid-cols-4">
            {(["severity", "impact", "frequency", "confidence"] as const).map((k) => (
              <div key={k}>
                <Label className="text-xs capitalize">{k}</Label>
                <Input
                  type="number"
                  step="0.05"
                  min={0}
                  max={1}
                  value={weights[k]}
                  onChange={(e) => setWeights({ ...weights, [k]: Number(e.target.value) })}
                  className="font-mono text-xs"
                />
              </div>
            ))}
          </div>
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              size="sm"
              disabled={Math.abs(weightSum - 1) > 1e-6}
              onClick={() => save.mutate({ priority_weights: weights })}
            >
              Save Weights
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setWeights({ severity: 0.4, impact: 0.3, frequency: 0.2, confidence: 0.1 })}
            >
              Reset to Defaults
            </Button>
            <span className={Math.abs(weightSum - 1) > 1e-6 ? "text-xs font-mono font-semibold text-red-400" : "text-xs font-mono text-muted-foreground"}>
              Sum = {weightSum.toFixed(2)}
            </span>
          </div>
        </CardBody>
      </Card>

      {/* Appearance */}
      <Card className="border-border/80">
        <CardHeader title="Interface Appearance" description="Switch between high-contrast obsidian dark mode and radiant light mode" />
        <CardBody className="flex gap-2.5">
          <Button
            variant={theme === "dark" ? "primary" : "outline"}
            size="sm"
            onClick={() => { setTheme("dark"); save.mutate({ theme: "dark" }); }}
            className="gap-2"
          >
            <Moon className="h-3.5 w-3.5" /> Dark Theme
          </Button>
          <Button
            variant={theme === "light" ? "primary" : "outline"}
            size="sm"
            onClick={() => { setTheme("light"); save.mutate({ theme: "light" }); }}
            className="gap-2"
          >
            <Sun className="h-3.5 w-3.5" /> Light Theme
          </Button>
        </CardBody>
      </Card>

      {/* System Information */}
      <Card className="border-border/80">
        <CardHeader title="Application Environment" />
        <CardBody className="grid grid-cols-3 gap-3 text-xs">
          <div><p className="text-muted-foreground font-medium">Software</p><p className="mt-0.5 text-sm font-semibold text-foreground">{s.application.name}</p></div>
          <div><p className="text-muted-foreground font-medium">Build Version</p><p className="mt-0.5 text-sm font-mono text-foreground">{s.application.version}</p></div>
          <div><p className="text-muted-foreground font-medium">Environment</p><p className="mt-0.5 text-sm font-mono text-foreground capitalize">{s.application.environment}</p></div>
          <div className="col-span-3 border-t border-border/50 pt-2.5">
            <p className="text-muted-foreground font-medium">CMS Optimization Integration</p>
            <p className="mt-0.5 text-foreground/90">
              {s.integration.configured
                ? `Local site linked at ${s.integration.root} (${s.integration.base_url})`
                : "None configured — fixes are delivered as downloadable code patches."}
            </p>
          </div>
          <div className="col-span-3 pt-1">
            <a href="/docs" target="_blank" rel="noreferrer" className="text-primary hover:underline font-medium">
              View Interactive OpenAPI Documentation (Swagger) →
            </a>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}
