import { motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { Activity, CheckCircle2, AlertTriangle, Sparkles } from "lucide-react";

export type NodeState = "idle" | "running" | "completed" | "failed" | "skipped" | "partial";

const SPECIALISTS = [
  { code: "A1", label: "Technical", desc: "Status & Crawl" },
  { code: "A2", label: "On-Page", desc: "Meta & Content" },
  { code: "A3", label: "Content", desc: "Thin & Dupes" },
  { code: "A4", label: "Keyword", desc: "TF-IDF & BM25" },
  { code: "A5", label: "Performance", desc: "CWV & LCP" },
  { code: "A6", label: "Structural", desc: "Graph & Links" },
];

function stateClass(s: NodeState) {
  switch (s) {
    case "running":
      return "border-primary/80 bg-primary/10 text-foreground shadow-[0_0_20px_rgba(139,92,246,0.3)] ring-1 ring-primary/40";
    case "completed":
      return "border-emerald-500/40 bg-emerald-500/5 text-foreground hover:border-emerald-500/60";
    case "partial":
      return "border-amber-500/50 bg-amber-500/5 text-foreground";
    case "failed":
      return "border-red-500/60 bg-red-500/5 text-red-500";
    case "skipped":
      return "border-dashed border-border/60 bg-muted/20 text-muted-foreground/60";
    default:
      return "border-border/80 bg-card/60 text-muted-foreground hover:border-border";
  }
}

function Node({ title, sub, state = "idle", className }: { title: string; sub?: string; state?: NodeState; className?: string }) {
  return (
    <div
      className={cn(
        "relative rounded-xl border px-3.5 py-2.5 text-center backdrop-blur-md transition-all duration-300",
        stateClass(state),
        className,
      )}
    >
      {state === "running" && (
        <span className="absolute -right-1 -top-1 flex h-3 w-3 items-center justify-center">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-75" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-primary" />
        </span>
      )}
      {state === "completed" && (
        <span className="absolute -right-1 -top-1 flex h-3 w-3 items-center justify-center rounded-full bg-emerald-500 text-[8px] text-white shadow-xs">
          ✓
        </span>
      )}
      <div className="text-[12.5px] font-semibold tracking-tight leading-tight">{title}</div>
      {sub && <div className="mt-0.5 text-[10.5px] text-muted-foreground">{sub}</div>}
    </div>
  );
}

function Connector({ active }: { active?: boolean }) {
  return (
    <div className="relative mx-auto h-7 w-px bg-gradient-to-b from-border/80 via-border to-border/40">
      {active && (
        <motion.span
          className="absolute left-1/2 h-2.5 w-2.5 -translate-x-1/2 rounded-full bg-gradient-to-r from-violet-500 to-indigo-500 shadow-glow"
          initial={{ top: 0, opacity: 0 }}
          animate={{ top: [0, 22], opacity: [0, 1, 0] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
        />
      )}
    </div>
  );
}

/** User Input → Crawler → Orchestrator → 6 agents → Diagnosis → Recommendations → Approval → Verification */
export function AgentFlow({ states = {}, stage }: { states?: Record<string, NodeState>; stage?: string }) {
  const s = (k: string): NodeState => states[k] ?? "idle";
  return (
    <div className="mx-auto max-w-3xl">
      <div className="grid grid-cols-3 gap-3">
        <Node title="User Input" sub="Target URL & Crawl Spec" state={s("input")} />
        <Node title="Polite Crawler" sub="HTML · Robots · Sitemaps" state={s("crawl")} />
        <Node title="LangGraph Orchestrator" sub="Dynamic Agent Dispatch" state={s("orchestrator")} />
      </div>
      <Connector active={stage === "plan" || Object.values(states).includes("running")} />
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-6">
        {SPECIALISTS.map((a) => (
          <Node key={a.code} title={a.code} sub={a.label} state={s(a.code)} />
        ))}
      </div>
      <Connector active={s("A7") === "running"} />
      <Node
        title="A7 · Explainable Diagnosis Agent"
        sub="Deduplicate · Relate · Prioritize PS = w·(S,I,F,C) · Explain"
        state={s("A7")}
        className="mx-auto max-w-md border-primary/40 bg-primary/5 py-3 shadow-glow"
      />
      <Connector active={s("recommend") === "running"} />
      <div className="grid grid-cols-3 gap-3">
        <Node title="Recommendations" sub="Evidence-Grounded Fixes" state={s("recommend")} />
        <Node title="Human Approval" sub="Approve · Edit · Reject" state={s("approval")} />
        <Node title="Closed-Loop Verification" sub="Re-Crawl & Differential Test" state={s("verify")} />
      </div>
    </div>
  );
}
