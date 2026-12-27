import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { ArrowRight, Check, ChevronDown, Loader2, Sparkles, X, ExternalLink } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/ui/overlay";
import { useCurrentAudit } from "@/hooks/app";

/* Landing-page-only light palette (scoped to this page via CSS variables). */
const LIGHT_VARS = {
  "--background": "250 250 252",
  "--foreground": "21 20 38",
  "--card": "255 255 255",
  "--sidebar": "252 253 255",
  "--border": "230 230 238",
  "--muted": "241 241 247",
  "--muted-foreground": "108 108 128",
} as React.CSSProperties;

const ACCENT = "#6d5bd6";
const INK = "text-[#151426]";
const SOFT = "text-[#6c6c80]";

const fade = {
  initial: { opacity: 0, y: 18 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: "-60px" },
  transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] as any },
};


type Kind = "available" | "key" | "not-yet";

const KIND_STYLE: Record<Kind, { label: string; cls: string }> = {
  available: { label: "Available", cls: "bg-[#e5f1e8] text-[#3f7a53]" },
  key: { label: "Needs API key", cls: "bg-[#ece9fb] text-[#5a47c8]" },
  "not-yet": { label: "Not yet available", cls: "bg-[#efeff5] text-[#7c7b92]" },
};

function Tag({ kind }: { kind: Kind }) {
  const k = KIND_STYLE[kind];
  return <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${k.cls}`}>{k.label}</span>;
}

const CAPS: { id: string; code: string; name: string; line: string; checks: [string, Kind][] }[] = [
  {
    id: "technical", code: "A1", name: "Technical SEO",
    line: "Can search engines reach, read and index every page?",
    checks: [
      ["Broken internal and external links", "available"],
      ["Redirect chains and loops", "available"],
      ["Indexing: noindex and robots.txt rules", "available"],
      ["Canonical URLs: missing, multiple or broken", "available"],
      ["XML sitemaps: presence and URL validity", "available"],
      ["HTTPS, HTTP→HTTPS redirect and mixed content", "available"],
      ["JavaScript-rendered pages", "not-yet"],
    ],
  },
  {
    id: "onpage", code: "A2", name: "On-page SEO",
    line: "Is every page clearly described to people and search engines?",
    checks: [
      ["Titles: missing, duplicate, too short or too long", "available"],
      ["Meta descriptions: missing, duplicate, length", "available"],
      ["H1 and heading hierarchy", "available"],
      ["Image alt text", "available"],
      ["Internal links and anchors", "available"],
      ["Open Graph tags", "available"],
      ["AI review of title relevance", "key"],
    ],
  },
  {
    id: "content", code: "A3", name: "Content intelligence",
    line: "Is the content original, relevant and complete?",
    checks: [
      ["Thin content", "available"],
      ["Exact and near-duplicate pages", "available"],
      ["Keyword stuffing", "available"],
      ["Content relevance from your actual text", "available"],
      ["AI-assisted content gaps and intent alignment", "key"],
    ],
  },
  {
    id: "keyword", code: "A4", name: "Keyword intelligence",
    line: "What is each page really about, and what is it missing?",
    checks: [
      ["Primary and secondary keywords (TF-IDF, BM25)", "available"],
      ["Search intent, estimated from page text", "available"],
      ["Semantic keyword opportunities", "available"],
      ["Topic clusters and cannibalisation candidates", "available"],
      ["Search volumes and rankings", "not-yet"],
    ],
  },
  {
    id: "performance", code: "A5", name: "Website performance",
    line: "Is the site fast and comfortable on a phone?",
    checks: [
      ["Page speed score, LCP and CLS", "key"],
      ["Interaction to Next Paint (INP) field data", "key"],
      ["Render-blocking resources and heavy images", "available"],
      ["Mobile viewport check", "available"],
      ["Full mobile usability testing", "not-yet"],
    ],
  },
  {
    id: "structure", code: "A6", name: "Structural SEO",
    line: "Is the site organised so pages are easy to find?",
    checks: [
      ["Click depth and site hierarchy", "available"],
      ["Internal link graph and PageRank", "available"],
      ["Orphan pages and low inlinks", "available"],
      ["URL structure", "available"],
      ["Structured data (JSON-LD) validation", "available"],
      ["Menu and navigation audit", "not-yet"],
    ],
  },
];

const SEVERITY = [
  { key: "Critical", color: "#d64545", bg: "#fbe6e6", title: "A key page is blocked from search", S: 95, I: 90, F: 60, C: 95, why: "Visitors and search engines cannot reach it at all." },
  { key: "High", color: "#d9792f", bg: "#fbe9df", title: "Page title is too short to describe the page", S: 75, I: 80, F: 40, C: 90, why: "It hurts how the page appears in results." },
  { key: "Medium", color: "#6d5bd6", bg: "#ece9fb", title: "Several images have no alt text", S: 50, I: 50, F: 50, C: 80, why: "Worth fixing, but nothing is broken." },
  { key: "Low", color: "#8a89a0", bg: "#efeff5", title: "Heading levels skip from H2 to H4", S: 20, I: 25, F: 30, C: 70, why: "A small polish that helps accessibility." },
];
const WEIGHTS = [["Severity", "S", 0.4], ["Impact", "I", 0.3], ["Frequency", "F", 0.2], ["Confidence", "C", 0.1]] as const;

const AVAILABILITY: { group: string; items: [string, Kind][] }[] = [
  {
    group: "Audit and diagnosis",
    items: [
      ["Orchestrator and six specialist agents", "available"],
      ["Diagnosis agent with priority scoring", "available"],
      ["Evidence and plain-language explanations", "available"],
      ["Gemini-written explanations and copy", "key"],
      ["Lighthouse and PageSpeed measurements", "key"],
    ],
  },
  {
    group: "Fix, approve, prove",
    items: [
      ["Recommendations with approve, edit and reject", "available"],
      ["Downloadable patch bundles", "available"],
      ["Apply to a local static site, with backup and undo", "available"],
      ["Re-crawl verification", "available"],
      ["WordPress, Shopify and other CMS apply", "not-yet"],
    ],
  },
  {
    group: "Reporting",
    items: [
      ["Branded PDF audit report", "available"],
      ["CSV: issues, categories, priority, recommendations, verification", "available"],
      ["Search volume and ranking data", "not-yet"],
    ],
  },
];

const PIPELINE = ["Detect", "Diagnose", "Explain", "Recommend", "Approve", "Optimize", "Verify"];

const STEPS = [
  ["01", "Understand your site", "A polite, robots-aware crawl maps your pages, links and technical setup. Six agents analyse it in parallel, each focused on one discipline."],
  ["02", "Decide with confidence", "One diagnosis ranks issues by severity, estimated impact, how many pages are hit and how sure we are, with the weights visible and adjustable."],
  ["03", "Improve and prove it", "Approve a fix and it is applied through your integration. SERP AI then re-reads the live page and records pass or fail against clear criteria."],
];

const PROMISES = [
  ["Measured or labelled", "Every figure is marked measured, estimated or inferred. Anything that needs a data provider says “not connected” instead of showing a made-up value."],
  ["Approval first", "Externally visible changes are proposals until you approve them. SERP AI can draft and explain; it never edits your site on its own."],
  ["Verified on the live site", "A fix is only “verified” when the resulting page state matches. If something overrides your change, it is marked failed, not done."],
];

const FAQ = [
  ["Does SERP AI change my website on its own?", "No. Every fix is a proposal. Nothing on your site changes until you approve it, and you can undo applied changes."],
  ["Do I need SEO knowledge?", "No. Every issue is explained in plain language, with why it matters, how long it takes and who should fix it."],
  ["Is the health grade a Google score?", "No. Google does not publish a score. The grade summarises SERP AI’s own checks and is labelled that way."],
  ["Which features are available today?", "Everything marked Available in the “What is available” section is implemented and working. Items marked Needs API key work once you add an optional key in Settings, and items marked Not yet available are not built."],
  ["Does it show keyword volumes or rankings?", "No. Keywords are estimated from your own page text and labelled that way. SERP AI never shows invented search volumes or positions."],
  ["How long does an audit take?", "Around one to three minutes for 50 pages. You can leave the page; the audit keeps running."],
];

function UrlForm() {
  const [url, setUrl] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const navigate = useNavigate();
  const { notify } = useToast();
  const { setAuditId } = useCurrentAudit();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const value = url.trim();
    if (!/^(https?:\/\/)?[\w.-]+\.[a-z]{2,}([/?#].*)?$/i.test(value)) {
      setError("Enter a valid website address, e.g. example.com");
      return;
    }
    setLoading(true);
    try {
      const res = await api.createAudit({
        url: value,
        max_pages: 50,
        max_depth: 3,
        include_patterns: [],
        exclude_patterns: [],
        respect_robots: true,
        analyze_content: true,
        run_performance: true,
        ai_enabled: true,
      });
      setAuditId(res.data.id);
      navigate(`/app/audits/${res.data.id}/live`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not start the audit";
      setError(msg);
      notify(msg, "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={submit} className="w-full max-w-[640px]">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="yourwebsite.com"
          aria-label="Website address"
          className="h-[48px] w-full min-w-0 flex-1 rounded-[12px] border border-[#dedcec] bg-white px-4 text-[15px] shadow-[0_1px_2px_rgba(30,20,80,0.04)] text-[#151426] outline-none transition placeholder:text-[#a3a2b5] focus:border-[#6d5bd6] focus:ring-4 focus:ring-[#6d5bd6]/15"
        />
        <button
          type="submit"
          disabled={loading}
          className="group relative inline-flex h-[48px] items-center justify-center gap-2 overflow-hidden rounded-[12px] px-6 text-[15px] font-medium text-white shadow-[0_10px_24px_-8px_rgba(109,91,214,0.75),inset_0_1px_0_rgba(255,255,255,0.22)] transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_14px_30px_-8px_rgba(109,91,214,0.85),inset_0_1px_0_rgba(255,255,255,0.25)] active:translate-y-0 disabled:opacity-70 whitespace-nowrap shrink-0"
          style={{ background: ACCENT }}
        >
          <span className="pointer-events-none absolute inset-y-0 -left-1/3 w-1/3 -skew-x-12 bg-white/25 opacity-0 blur-md transition-all duration-700 group-hover:left-[110%] group-hover:opacity-100" />
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          <span className="relative">Analyze website</span>
          <ArrowRight className="relative h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
        </button>
        <a
          href="#how"
          className="inline-flex h-[48px] items-center justify-center rounded-[12px] border border-[#e2e0ef] bg-white px-5 text-[15px] font-medium text-[#151426] shadow-[0_1px_2px_rgba(30,20,80,0.04)] transition duration-200 hover:-translate-y-0.5 hover:border-[#c9c5e6] hover:bg-[#f7f6fc] whitespace-nowrap shrink-0"
        >
          Explore SERP AI
        </a>
      </div>
      {error && <p className="mt-3 text-sm font-medium text-red-600">{error}</p>}
      <div className="mt-3.5 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[13px] text-[#6c6c80]">
        <span className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[#3f7a53]" />Free to try</span>
        <span className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[#3f7a53]" />No credit card required</span>
        <span className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[#3f7a53]" />Approval required for all fixes</span>
      </div>
    </form>
  );
}

function GradientWord({ children }: { children: React.ReactNode }) {
  return (
    <motion.span
      className="bg-clip-text text-transparent"
      style={{
        backgroundImage: "linear-gradient(100deg, #6d5bd6 0%, #8b7bf0 35%, #6d5bd6 70%, #5a47c8 100%)",
        backgroundSize: "220% 100%",
      }}
      animate={{ backgroundPosition: ["0% 50%", "100% 50%", "0% 50%"] }}
      transition={{ duration: 9, repeat: Infinity, ease: "easeInOut" }}
    >
      {children}
    </motion.span>
  );
}

function Eyebrow({ children }: { children: React.ReactNode }) {
  return <p className={`text-[11.5px] font-medium uppercase tracking-[0.12em] ${SOFT}`}>{children}</p>;
}

function H2({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <h2 className={`mt-3 max-w-2xl text-[34px] font-semibold leading-[1.08] tracking-[-0.03em] sm:text-[46px] ${INK} ${className}`}>
      {children}
    </h2>
  );
}

function Lede({ children }: { children: React.ReactNode }) {
  return <p className={`mt-5 max-w-xl text-[17px] leading-relaxed ${SOFT}`}>{children}</p>;
}

function FindingCard() {
  const [step, setStep] = React.useState(0);
  React.useEffect(() => {
    const t = setInterval(() => setStep((s) => (s + 1) % 6), 1400);
    return () => clearInterval(t);
  }, []);
  const labels = ["Detected", "Explained", "Approved", "Applied", "Verified"];
  return (
    <motion.div
      {...fade}
      className="overflow-hidden rounded-[22px] border border-[#e6e4f0] bg-white shadow-[0_40px_80px_-30px_rgba(40,30,100,0.25)]"
    >
      <div className="flex items-center gap-2 border-b border-[#eeedf5] bg-[#fbfbfd] px-5 py-3.5">
        <span className="h-2.5 w-2.5 rounded-full bg-[#dedcee]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#dedcee]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#dedcee]" />
        <span className={`ml-3 text-[12.5px] ${SOFT}`}>Example finding · illustration, not live data</span>
      </div>
      <div className="px-6 py-8 sm:px-9">
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#fbe9df] px-2.5 py-0.5 text-[12px] font-medium text-[#a8571f]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#d9792f]" /> High
          </span>
          <span className="rounded-md border border-[#cfe5d6] px-2 py-0.5 text-[12px] text-[#3f7a53]">measured</span>
        </div>
        <h3 className={`mt-4 text-[26px] font-semibold tracking-[-0.02em] ${INK}`}>Page titles are too short to describe the page</h3>
        <p className={`mt-2 max-w-lg text-[15px] leading-relaxed ${SOFT}`}>
          Your homepage title is the single word “Home”. Search engines and people see this first in results, so it should say what you offer.
        </p>

        <div className="mt-6 flex flex-wrap items-center gap-x-3 gap-y-2 text-[13px] font-medium">
          {labels.map((l, i) => {
            const active = i <= step - 1 || (step === 0 && false);
            const current = i === Math.min(step, 4);
            const done = i < Math.min(step, 5) && !current;
            return (
              <React.Fragment key={l}>
                <span
                  className="inline-flex items-center gap-1.5 transition-colors duration-500"
                  style={{ color: current ? ACCENT : done || active ? "#3f7a53" : "#a3a2b5" }}
                >
                  <span
                    className={`h-2 w-2 rounded-full transition-all duration-500 ${current ? "ring-4 ring-[#6d5bd6]/20" : ""}`}
                    style={{ background: current ? ACCENT : done || active ? "#4a8f64" : "#d4d3e0" }}
                  />
                  {l}
                </span>
                {i < labels.length - 1 && <span className="h-px w-6 bg-[#e3e2ee]" />}
              </React.Fragment>
            );
          })}
        </div>

        <div className="mt-6 max-w-xl space-y-2.5">
          <div className="rounded-lg border border-[#efd9d6] bg-[#f6e6e4] px-4 py-2.5">
            <p className="text-[10.5px] font-medium uppercase tracking-[0.1em] text-[#7a6563]">Before</p>
            <p className={`mt-0.5 text-[14.5px] ${INK}`}>Home</p>
          </div>
          <div className="rounded-lg border border-[#d3e6d9] bg-[#e5f1e8] px-4 py-2.5">
            <p className="text-[10.5px] font-medium uppercase tracking-[0.1em] text-[#5d7566]">Proposed, waiting for your approval</p>
            <p className={`mt-0.5 text-[14.5px] ${INK}`}>Fresh Sourdough, Pastries &amp; Cakes | Acme Bakery</p>
          </div>
        </div>
        <p className={`mt-5 text-[13px] ${SOFT}`}>
          After approval SERP AI applies the change, re-fetches the live page and confirms the new title is really there before calling it fixed.
        </p>
      </div>
    </motion.div>
  );
}

function Pipeline() {
  return (
    <div className="mt-9 flex flex-wrap items-center gap-x-3 gap-y-3 text-[13px] font-medium" style={{ color: ACCENT }}>
      {PIPELINE.map((p, i) => (
        <React.Fragment key={p}>
          <motion.span
            initial={{ opacity: 0, x: -6 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true }}
            transition={{ delay: i * 0.09, duration: 0.45 }}
            className="inline-flex items-center gap-1.5"
          >
            <span className="h-2 w-2 rounded-full ring-4 ring-[#6d5bd6]/15" style={{ background: ACCENT }} />
            {p}
          </motion.span>
          {i < PIPELINE.length - 1 && <span className="h-px w-8 bg-[#dcd9ee]" />}
        </React.Fragment>
      ))}
    </div>
  );
}


/* ---------- Architecture diagram ---------- */
function Architecture() {
  const [stage, setStage] = React.useState(0);
  React.useEffect(() => {
    const t = setInterval(() => setStage((x) => (x + 1) % 6), 1500);
    return () => clearInterval(t);
  }, []);
  const lit = (n: number) => stage === n;
  const node = (on: boolean) =>
    `rounded-xl border px-4 py-3 text-center transition-all duration-500 ${
      on ? "border-[#6d5bd6] bg-white shadow-[0_12px_30px_-12px_rgba(109,91,214,0.55)] -translate-y-0.5" : "border-[#e6e4f0] bg-white/70"
    }`;
  const Wire = ({ on }: { on: boolean }) => (
    <div className="relative mx-auto h-8 w-px bg-[#dcd9ee]">
      <motion.span
        className="absolute left-1/2 h-2 w-2 -translate-x-1/2 rounded-full"
        style={{ background: ACCENT }}
        animate={{ top: on ? [0, 26] : 0, opacity: on ? [0, 1, 0] : 0 }}
        transition={{ duration: 0.9, repeat: on ? Infinity : 0 }}
      />
    </div>
  );
  return (
    <motion.div {...fade} className="mt-12 rounded-[22px] border border-[#e6e4f0] bg-gradient-to-b from-white to-[#f6f5fc] p-6 shadow-[0_30px_70px_-35px_rgba(60,40,160,0.3)] sm:p-9">
      <div className="mx-auto grid max-w-[560px] grid-cols-2 gap-3">
        <div className={node(lit(0))}>
          <p className="text-[13px] font-semibold">Safe crawler</p>
          <p className={`mt-0.5 text-[12px] ${SOFT}`}>Pages, robots.txt, sitemaps</p>
        </div>
        <div className={node(lit(1))}>
          <p className="text-[13px] font-semibold">Orchestrator</p>
          <p className={`mt-0.5 text-[12px] ${SOFT}`}>LangGraph · runs agents in parallel</p>
        </div>
      </div>
      <Wire on={lit(1)} />
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-6">
        {CAPS.map((c) => (
          <div key={c.id} className={node(lit(2))}>
            <p className="font-mono text-[11px]" style={{ color: ACCENT }}>{c.code}</p>
            <p className="mt-0.5 text-[12.5px] font-semibold leading-tight">{c.name}</p>
          </div>
        ))}
      </div>
      <Wire on={lit(2)} />
      <div className={`mx-auto max-w-[460px] ${node(lit(3))}`}>
        <p className="font-mono text-[11px]" style={{ color: ACCENT }}>A7</p>
        <p className="text-[13.5px] font-semibold">Explainable diagnosis</p>
        <p className={`mt-0.5 text-[12px] ${SOFT}`}>Merges findings · links causes · scores priority · writes the explanation</p>
      </div>
      <Wire on={lit(3)} />
      <div className="mx-auto grid max-w-[720px] gap-3 sm:grid-cols-3">
        <div className={node(lit(4))}>
          <p className="text-[13px] font-semibold">Recommendations</p>
          <p className={`mt-0.5 text-[12px] ${SOFT}`}>Grounded in page evidence</p>
        </div>
        <div className={node(lit(4))}>
          <p className="text-[13px] font-semibold">Your approval</p>
          <p className={`mt-0.5 text-[12px] ${SOFT}`}>Approve, edit or reject</p>
        </div>
        <div className={node(lit(5))}>
          <p className="text-[13px] font-semibold">Verification</p>
          <p className={`mt-0.5 text-[12px] ${SOFT}`}>Re-crawl and compare</p>
        </div>
      </div>
    </motion.div>
  );
}

/* ---------- Capability explorer ---------- */
function CapabilityExplorer() {
  const [active, setActive] = React.useState(CAPS[0].id);
  const cap = CAPS.find((c) => c.id === active)!;
  return (
    <motion.div {...fade} className="mt-14">
      <div className="flex flex-wrap gap-2">
        {CAPS.map((c) => (
          <button
            key={c.id}
            onClick={() => setActive(c.id)}
            className={`rounded-full border px-3.5 py-1.5 text-[13.5px] font-medium transition-all duration-200 ${
              active === c.id
                ? "border-transparent text-white shadow-[0_8px_20px_-8px_rgba(109,91,214,0.8)]"
                : "border-[#e2e0ef] bg-white text-[#44435a] hover:border-[#c9c5e6]"
            }`}
            style={active === c.id ? { background: ACCENT } : undefined}
          >
            {c.name}
          </button>
        ))}
      </div>
      <div className="mt-6 grid gap-8 border-t border-[#ecebf3] pt-8 md:grid-cols-[260px_1fr]">
        <div>
          <p className="font-mono text-[12px]" style={{ color: ACCENT }}>Agent {cap.code}</p>
          <h3 className="mt-2 text-[24px] font-semibold tracking-[-0.02em]">{cap.name}</h3>
          <p className={`mt-2 text-[15px] leading-relaxed ${SOFT}`}>{cap.line}</p>
        </div>
        <motion.ul key={cap.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="divide-y divide-[#ecebf3] rounded-2xl border border-[#e6e4f0] bg-white">
          {cap.checks.map(([label, kind]) => (
            <li key={label} className="flex items-center justify-between gap-4 px-5 py-3.5">
              <span className={`text-[14.5px] ${kind === "not-yet" ? "text-[#8a89a0]" : INK}`}>{label}</span>
              <Tag kind={kind} />
            </li>
          ))}
        </motion.ul>
      </div>
    </motion.div>
  );
}

/* ---------- Explainable evidence + prioritisation demo ---------- */
function EvidencePriority() {
  const [i, setI] = React.useState(1);
  const sev = SEVERITY[i];
  const score = WEIGHTS.reduce((a, [, k, w]) => a + w * (sev as any)[k], 0);
  return (
    <motion.div {...fade} className="mt-12 grid gap-6 lg:grid-cols-[1.1fr_1fr]">
      <div className="rounded-[20px] border border-[#e6e4f0] bg-white p-6 shadow-[0_30px_60px_-35px_rgba(60,40,160,0.3)] sm:p-7">
        <div className="flex flex-wrap gap-2">
          {SEVERITY.map((x, n) => (
            <button
              key={x.key}
              onClick={() => setI(n)}
              className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[12.5px] font-medium transition-all"
              style={{
                background: i === n ? x.bg : "transparent",
                color: i === n ? x.color : "#8a89a0",
                boxShadow: i === n ? `inset 0 0 0 1px ${x.color}33` : "inset 0 0 0 1px #e6e4f0",
              }}
            >
              <span className="h-1.5 w-1.5 rounded-full" style={{ background: x.color }} />
              {x.key}
            </button>
          ))}
        </div>
        <motion.div key={sev.key} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }}>
          <h3 className="mt-5 text-[21px] font-semibold tracking-[-0.02em]">{sev.title}</h3>
          <p className={`mt-1.5 text-[14.5px] ${SOFT}`}>{sev.why}</p>
          <dl className="mt-5 space-y-3 text-[14px]">
            <div className="grid grid-cols-[96px_1fr] gap-3">
              <dt className={SOFT}>Evidence</dt>
              <dd className="rounded-lg border border-[#ecebf3] bg-[#fafafc] px-3 py-2 font-mono text-[12.5px]">{"<title>Home</title>"} on /</dd>
            </div>
            <div className="grid grid-cols-[96px_1fr] gap-3">
              <dt className={SOFT}>Reason</dt>
              <dd>Search results and browser tabs show this text first.</dd>
            </div>
            <div className="grid grid-cols-[96px_1fr] gap-3">
              <dt className={SOFT}>Correction</dt>
              <dd>Write a title that says what the page offers, then approve it.</dd>
            </div>
          </dl>
        </motion.div>
        <p className={`mt-5 text-[12px] ${SOFT}`}>Illustration with sample values, not live data.</p>
      </div>

      <div className="rounded-[20px] border border-[#e6e4f0] bg-gradient-to-b from-white to-[#f6f5fc] p-6 sm:p-7">
        <div className="flex items-end justify-between">
          <div>
            <Eyebrow>Priority score</Eyebrow>
            <motion.p key={score} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="mt-1 text-[44px] font-semibold leading-none tracking-[-0.04em]" style={{ color: sev.color }}>
              {score.toFixed(1)}
            </motion.p>
          </div>
          <span className="rounded-full px-2.5 py-1 text-[12px] font-medium" style={{ background: sev.bg, color: sev.color }}>{sev.key}</span>
        </div>
        <div className="mt-6 space-y-4">
          {WEIGHTS.map(([name, k, w]) => {
            const v = (sev as any)[k] as number;
            return (
              <div key={k}>
                <div className="mb-1.5 flex justify-between text-[12.5px]">
                  <span className={SOFT}>{name} ({k})</span>
                  <span className="font-mono">{w.toFixed(2)} × {v} = {(w * v).toFixed(1)}</span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-[#eeedf6]">
                  <motion.div className="h-full rounded-full" style={{ background: sev.color }} animate={{ width: `${v}%` }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }} />
                </div>
              </div>
            );
          })}
        </div>
        <p className={`mt-6 text-[12.5px] leading-relaxed ${SOFT}`}>
          PS = 0.40·S + 0.30·I + 0.20·F + 0.10·C. The weights are visible and adjustable in Settings. Severity and the score are SERP AI’s own heuristics, not Google metrics.
        </p>
      </div>
    </motion.div>
  );
}

/* ---------- Recommendation, approval and verification demo ---------- */
function ApprovalDemo() {
  const [state, setState] = React.useState<"proposed" | "approved" | "applied" | "verified" | "rejected">("proposed");
  const steps = ["proposed", "approved", "applied", "verified"] as const;
  const idx = steps.indexOf(state as any);
  React.useEffect(() => {
    if (state === "approved") {
      const t = setTimeout(() => setState("applied"), 1100);
      return () => clearTimeout(t);
    }
    if (state === "applied") {
      const t = setTimeout(() => setState("verified"), 1400);
      return () => clearTimeout(t);
    }
  }, [state]);
  return (
    <motion.div {...fade} className="mt-12 overflow-hidden rounded-[22px] border border-[#e6e4f0] bg-white shadow-[0_40px_80px_-30px_rgba(40,30,100,0.25)]">
      <div className="flex items-center gap-2 border-b border-[#eeedf5] bg-[#fbfbfd] px-5 py-3.5">
        <span className="h-2.5 w-2.5 rounded-full bg-[#dedcee]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#dedcee]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#dedcee]" />
        <span className={`ml-3 text-[12.5px] ${SOFT}`}>Interactive illustration · try approving the fix</span>
      </div>
      <div className="grid gap-8 p-6 sm:p-9 md:grid-cols-[1fr_300px]">
        <div>
          <p className={`text-[12px] font-medium uppercase tracking-[0.12em] ${SOFT}`}>Recommendation</p>
          <h3 className="mt-2 text-[22px] font-semibold tracking-[-0.02em]">Add a meta description to the homepage</h3>
          <p className={`mt-2 text-[14.5px] leading-relaxed ${SOFT}`}>
            Grounded in what the page says today: it has no description, so search engines pick a random snippet.
          </p>
          <div className="mt-5 space-y-2.5">
            <div className="rounded-lg border border-[#efd9d6] bg-[#f6e6e4] px-4 py-2.5">
              <p className="text-[10.5px] font-medium uppercase tracking-[0.1em] text-[#7a6563]">Before</p>
              <p className="mt-0.5 text-[14px] text-[#7a6563]">(no meta description)</p>
            </div>
            <div className="rounded-lg border border-[#d3e6d9] bg-[#e5f1e8] px-4 py-2.5">
              <p className="text-[10.5px] font-medium uppercase tracking-[0.1em] text-[#5d7566]">
                {state === "proposed" ? "Proposed, waiting for your approval" : state === "rejected" ? "Proposal rejected" : "Approved change"}
              </p>
              <p className="mt-0.5 text-[14px]">Fresh sourdough, pastries and cakes baked daily in Bristol.</p>
            </div>
          </div>
          <div className="mt-6 flex flex-wrap items-center gap-3">
            {state === "proposed" && (
              <>
                <button onClick={() => setState("approved")} className="h-10 rounded-[10px] px-5 text-[14px] font-medium text-white shadow-[0_8px_20px_-8px_rgba(109,91,214,0.8)] transition hover:-translate-y-0.5" style={{ background: ACCENT }}>
                  Approve fix
                </button>
                <button onClick={() => setState("rejected")} className="h-10 rounded-[10px] border border-[#e2e0ef] bg-white px-5 text-[14px] font-medium transition hover:bg-[#f7f6fc]">
                  Reject
                </button>
              </>
            )}
            {(state === "verified" || state === "rejected") && (
              <button onClick={() => setState("proposed")} className="h-10 rounded-[10px] border border-[#e2e0ef] bg-white px-5 text-[14px] font-medium transition hover:bg-[#f7f6fc]">
                Start over
              </button>
            )}
            {(state === "approved" || state === "applied") && (
              <span className="inline-flex items-center gap-2 text-[14px]" style={{ color: ACCENT }}>
                <Loader2 className="h-4 w-4 animate-spin" />
                {state === "approved" ? "Applying through your integration…" : "Re-crawling the live page…"}
              </span>
            )}
            {state === "verified" && (
              <span className="inline-flex items-center gap-1.5 text-[14px] font-medium text-[#3f7a53]">
                <Check className="h-4 w-4" /> Resolved: new description found on the live page
              </span>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-[#ecebf3] bg-[#fafafc] p-5">
          <p className={`text-[12px] font-medium uppercase tracking-[0.12em] ${SOFT}`}>Status</p>
          <ol className="mt-4 space-y-4">
            {["Proposed", "Approved", "Applied", "Verified"].map((l, n) => {
              const done = state !== "rejected" && n <= idx;
              return (
                <li key={l} className="flex items-center gap-3 text-[14px]">
                  <span
                    className={`flex h-5 w-5 items-center justify-center rounded-full text-white transition-all duration-500 ${done ? "scale-100" : "scale-90"}`}
                    style={{ background: done ? (n === 3 ? "#4a8f64" : ACCENT) : "#dedcee" }}
                  >
                    {done && <Check className="h-3 w-3" />}
                  </span>
                  <span className={done ? "font-medium" : "text-[#8a89a0]"}>{l}</span>
                </li>
              );
            })}
          </ol>
          <p className={`mt-5 text-[12px] leading-relaxed ${SOFT}`}>
            Verification results: resolved, partially resolved, unresolved or verification failed.
          </p>
        </div>
      </div>
    </motion.div>
  );
}

/* ---------- Reporting preview ---------- */
function ReportPreview() {
  const dist = [["Critical", 0, "#d64545"], ["High", 12, "#d9792f"], ["Medium", 41, "#6d5bd6"], ["Low", 23, "#8a89a0"]] as const;
  const max = 41;
  return (
    <motion.div {...fade} className="mt-12 grid gap-6 lg:grid-cols-[1.4fr_1fr]">
      <div className="rounded-[20px] border border-[#e6e4f0] bg-white p-6 shadow-[0_30px_60px_-35px_rgba(60,40,160,0.3)] sm:p-7">
        <div className="flex items-center justify-between">
          <p className="text-[15px] font-semibold">Audit summary</p>
          <span className={`text-[12px] ${SOFT}`}>Sample numbers, not live data</span>
        </div>
        <div className="mt-5 grid grid-cols-3 gap-4 border-b border-[#ecebf3] pb-5">
          {[["Health", "82"], ["Issues", "76"], ["Pages", "50"]].map(([l, v]) => (
            <div key={l}>
              <p className={`text-[12px] ${SOFT}`}>{l}</p>
              <p className="text-[28px] font-semibold tracking-[-0.03em]">{v}</p>
            </div>
          ))}
        </div>
        <p className="mt-5 text-[13px] font-medium">Issue distribution</p>
        <div className="mt-3 space-y-3">
          {dist.map(([l, n, c]) => (
            <div key={l} className="grid grid-cols-[64px_1fr_28px] items-center gap-3 text-[13px]">
              <span className={SOFT}>{l}</span>
              <div className="h-2 overflow-hidden rounded-full bg-[#eeedf6]">
                <motion.div className="h-full rounded-full" style={{ background: c }} initial={{ width: 0 }} whileInView={{ width: `${(n / max) * 100}%` }} viewport={{ once: true }} transition={{ duration: 1, ease: [0.22, 1, 0.36, 1] }} />
              </div>
              <span className="text-right font-mono">{n}</span>
            </div>
          ))}
        </div>
        <div className="mt-6 grid grid-cols-2 gap-4 border-t border-[#ecebf3] pt-5 text-[13px]">
          <div><p className={SOFT}>Recommendations</p><p className="mt-0.5 text-[18px] font-semibold">64 proposed</p></div>
          <div><p className={SOFT}>Verification</p><p className="mt-0.5 text-[18px] font-semibold text-[#3f7a53]">9 resolved</p></div>
        </div>
      </div>
      <div className="space-y-3">
        {[
          ["Branded PDF report", "Summary, charts, ranked issues, evidence, recommendations and verification history."],
          ["CSV exports", "Issues, categories, priority factors, recommendations and verification results."],
        ].map(([t, d]) => (
          <div key={t} className="rounded-2xl border border-[#e6e4f0] bg-white p-5 transition hover:-translate-y-0.5 hover:border-[#c9c5e6]">
            <div className="flex items-center justify-between">
              <h3 className="text-[16px] font-semibold">{t}</h3>
              <Tag kind="available" />
            </div>
            <p className={`mt-2 text-[14px] leading-relaxed ${SOFT}`}>{d}</p>
          </div>
        ))}
      </div>
    </motion.div>
  );
}

function Availability() {
  return (
    <div className="mt-12 grid gap-8 md:grid-cols-3">
      {AVAILABILITY.map((g, n) => (
        <motion.div key={g.group} {...fade} transition={{ duration: 0.55, delay: n * 0.08 }}>
          <h3 className="border-b border-[#ecebf3] pb-3 text-[15px] font-semibold">{g.group}</h3>
          <ul className="divide-y divide-[#ecebf3]">
            {g.items.map(([label, kind]) => (
              <li key={label} className="flex items-start justify-between gap-3 py-3.5">
                <span className={`text-[14px] leading-snug ${kind === "not-yet" ? "text-[#8a89a0]" : ""}`}>{label}</span>
                <span className="shrink-0"><Tag kind={kind} /></span>
              </li>
            ))}
          </ul>
        </motion.div>
      ))}
    </div>
  );
}

function Columns({ items, check = false }: { items: string[][]; check?: boolean }) {
  return (
    <div className="mt-12 grid border-t border-[#ecebf3] md:grid-cols-3">
      {items.map((it, i) => (
        <motion.div
          key={it[0]}
          {...fade}
          transition={{ duration: 0.55, delay: i * 0.08 }}
          className="border-[#ecebf3] py-8 md:border-l md:px-8 md:first:border-l-0 md:first:pl-0"
        >
          {!check && <p className="mb-5 text-[13px]" style={{ color: ACCENT }}>{it[0]}</p>}
          <h3 className={`flex items-center gap-2 text-[18px] font-semibold tracking-[-0.01em] ${INK}`}>
            {check && <Check className="h-4 w-4 text-[#3f7a53]" />}
            {check ? it[0] : it[1]}
          </h3>
          <p className={`mt-2 text-[15px] leading-relaxed ${SOFT}`}>{check ? it[1] : it[2]}</p>
        </motion.div>
      ))}
    </div>
  );
}

const LEGAL_CONTENT: Record<
  "privacy" | "terms" | "cookies",
  { title: string; subtitle: string; sections: { heading: string; body: string }[] }
> = {
  privacy: {
    title: "Privacy Policy",
    subtitle: "How SERP AI processes, protects, and respects your website and audit data.",
    sections: [
      {
        heading: "1. Scope of Crawling",
        body: "SERP AI only crawls public, accessible URLs explicitly provided by you. We strictly adhere to standard robots.txt directives, obey crawl-delay parameters, and never access password-protected or restricted pages.",
      },
      {
        heading: "2. Data Ownership & Confidentiality",
        body: "All audit data, detected issues, crawl history, and recommendation patches remain your exclusive property. We do not sell, rent, or monetize your website data to any third party.",
      },
      {
        heading: "3. AI Processing & Model Grounding",
        body: "Diagnostic explanations and recommendation suggestions are generated strictly using grounded evidence extracted from your own page DOM. Your proprietary data is never used to train public foundation models.",
      },
      {
        heading: "4. Data Retention & Deletion",
        body: "You can delete your audits, crawl caches, and recommendations at any time directly from the SERP AI application dashboard.",
      },
    ],
  },
  terms: {
    title: "Terms of Service",
    subtitle: "Rules and commitments for using the SERP AI auditing and optimization platform.",
    sections: [
      {
        heading: "1. Diagnostic & Analytical Tool",
        body: "SERP AI operates as an analytical diagnostics suite providing evidence-grounded insights, issue detection, and optimization recommendations. All health grades and scores are proprietary heuristics, not search engine metrics.",
      },
      {
        heading: "2. Human Approval Requirement",
        body: "No changes to your website or code are applied autonomously. SERP AI drafts proposed modifications (such as title or meta tag improvements); you retain full discretionary control to approve, edit, or reject each proposal.",
      },
      {
        heading: "3. Safe Integrations & Rollback",
        body: "When applying approved changes through local or connected integrations, SERP AI generates timestamped backups allowing instant rollback should you choose to revert changes.",
      },
      {
        heading: "4. Fair Usage",
        body: "You agree not to use SERP AI for malicious crawling, denial-of-service attempts, or harvesting data from sites you do not own or are not authorized to evaluate.",
      },
    ],
  },
  cookies: {
    title: "Cookie Policy",
    subtitle: "Information about local storage and session state in SERP AI.",
    sections: [
      {
        heading: "1. Essential Session State Only",
        body: "SERP AI uses minimal, essential local storage and session tokens strictly necessary for active workspace authentication, theme preferences, and audit state persistence.",
      },
      {
        heading: "2. No Third-Party Advertising Cookies",
        body: "We do not deploy third-party advertising, cross-site tracking, or behavioral profiling cookies. Your interactions with SERP AI remain private to your session.",
      },
      {
        heading: "3. Managing Your Preferences",
        body: "You can clear your local browser storage at any time via your browser settings or directly via the SERP AI Settings panel.",
      },
    ],
  },
};

export default function Landing() {
  const [legalModal, setLegalModal] = React.useState<"privacy" | "terms" | "cookies" | null>(null);
  return (
    <div className={`min-h-screen bg-[#fafafc] antialiased selection:bg-[#6d5bd6]/20 ${INK}`} style={LIGHT_VARS}>
      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-[#ecebf3] bg-[#fafafc]/85 backdrop-blur-xl">
        <div className="mx-auto flex h-14 max-w-[1280px] items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link
            to="/"
            className="inline-flex items-center select-none text-[20px] sm:text-[21px] font-semibold tracking-[-0.025em] text-[#151426] transition-opacity hover:opacity-80"
            aria-label="SERP AI home"
          >
            SERP AI
          </Link>
          <nav className={`hidden items-center gap-8 text-[14px] md:flex ${SOFT}`}>
            {[["How it works", "#how"], ["Agents", "#agents"], ["Evidence", "#evidence"], ["Reports", "#reports"], ["FAQ", "#faq"]].map(([l, h]) => (
              <a key={h} href={h} className="transition-colors hover:text-[#151426]">{l}</a>
            ))}
          </nav>
          <div className="flex items-center gap-3 sm:gap-4">
            <Link to="/login" className="text-[14px] font-medium text-[#44435a] transition-colors hover:text-[#6d5bd6]">
              Log in
            </Link>
            <Link
              to="/signup"
              className="rounded-lg px-3.5 py-1.5 text-[14px] font-medium text-white shadow-[0_6px_16px_-6px_rgba(109,91,214,0.7)] transition hover:brightness-110"
              style={{ background: ACCENT }}
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        {/* Background: soft violet wash, faint grid and drifting glow */}
        <div className="pointer-events-none absolute inset-x-0 top-0 h-[560px]">
          <div
            className="absolute inset-0"
            style={{
              background:
                "radial-gradient(70% 90% at 78% 0%, rgba(109,91,214,0.20) 0%, rgba(109,91,214,0.07) 45%, rgba(250,250,252,0) 75%), radial-gradient(45% 60% at 10% 0%, rgba(150,130,240,0.10) 0%, rgba(250,250,252,0) 70%)",
            }}
          />
          <div
            className="absolute inset-0 opacity-60"
            style={{
              backgroundImage:
                "linear-gradient(rgba(109,91,214,0.07) 1px, transparent 1px), linear-gradient(90deg, rgba(109,91,214,0.07) 1px, transparent 1px)",
              backgroundSize: "56px 56px",
              WebkitMaskImage: "radial-gradient(60% 80% at 70% 0%, black 0%, transparent 75%)",
              maskImage: "radial-gradient(60% 80% at 70% 0%, black 0%, transparent 75%)",
            }}
          />
          <motion.div
            className="absolute right-[6%] top-[-120px] h-[340px] w-[460px] rounded-full bg-[#7c6be6]/20 blur-[110px]"
            animate={{ x: [0, -30, 0], y: [0, 18, 0], opacity: [0.7, 1, 0.7] }}
            transition={{ duration: 12, repeat: Infinity, ease: "easeInOut" }}
          />
          <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-b from-transparent to-[#fafafc]" />
        </div>

        <div className="relative mx-auto grid max-w-[1280px] items-center gap-10 px-4 pb-20 pt-12 sm:px-6 sm:pt-16 lg:grid-cols-[1.08fr_1fr] lg:gap-12 xl:gap-14 lg:px-8 lg:pb-24 lg:pt-20">
          <div className="min-w-0 flex flex-col justify-center">
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6 }}
              className="inline-flex items-center gap-2 rounded-full border border-[#dedcec] bg-white/90 px-3.5 py-1 shadow-[0_1px_3px_rgba(30,20,80,0.04)] backdrop-blur w-fit"
            >
              <Sparkles className="h-3.5 w-3.5 text-[#6d5bd6]" />
              <span className="text-[12px] font-semibold uppercase tracking-[0.12em] text-[#5a47c8]">Seven AI Agents · Explainable SEO</span>
            </motion.div>

            <h1 className="mt-5 text-[clamp(2.75rem,5.2vw,5.5rem)] font-bold leading-[1.0] tracking-[-0.045em] text-[#151426]">
              {["Your website", "deserves an"].map((line, i) => (
                <span key={line} className="block overflow-hidden pb-[0.08em]">
                  <motion.span
                    className="block"
                    initial={{ y: "105%" }}
                    animate={{ y: 0 }}
                    transition={{ duration: 0.85, delay: 0.1 + i * 0.12, ease: [0.22, 1, 0.36, 1] }}
                  >
                    {line}
                    {i === 1 && (
                      <>
                        {" "}
                        <GradientWord>AI</GradientWord>
                      </>
                    )}
                  </motion.span>
                </span>
              ))}
              <span className="block overflow-hidden pb-[0.14em]">
                <motion.span
                  className="block"
                  initial={{ y: "105%" }}
                  animate={{ y: 0 }}
                  transition={{ duration: 0.85, delay: 0.34, ease: [0.22, 1, 0.36, 1] }}
                >
                  <GradientWord>growth team.</GradientWord>
                </motion.span>
              </span>
            </h1>

            <motion.p
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.55, duration: 0.7 }}
              className="mt-6 max-w-[620px] text-[18px] leading-[1.58] text-[#44435a] sm:text-[20px]"
            >
              SERP AI audits your site with six specialised agents, explains every finding in plain language, proposes fixes for your approval, and checks the live page to prove each one worked.
            </motion.p>

            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.68, duration: 0.7 }}
              className="mt-8"
            >
              <UrlForm />
            </motion.div>
          </div>

          {/* SEO dashboard visual */}
          <motion.div
            initial={{ opacity: 0, y: 24, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ delay: 0.5, duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
            className="relative w-full min-w-0"
            aria-hidden
          >
            {/* Ambient decorative glow */}
            <div className="pointer-events-none absolute -inset-4 sm:-inset-6 -z-10 rounded-[44px] bg-gradient-to-tr from-[#6d5bd6]/20 via-[#8b7bf0]/10 to-[#9a8cf0]/20 blur-3xl" />

            <motion.div
              animate={{ y: [0, -6, 0] }}
              transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
              className="overflow-hidden rounded-[24px] border border-[#e4e2ef] bg-white shadow-[0_32px_74px_-24px_rgba(45,30,120,0.22),0_12px_32px_-12px_rgba(20,15,60,0.08)]"
            >
              {/* Window Chrome Header with simulated URL bar */}
              <div className="flex items-center justify-between border-b border-[#eeedf5] bg-[#fafafc] px-4 py-3 sm:px-5">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#ff5f57]/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-[#febc2e]/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-[#28c840]/80" />
                  <div className="ml-3 hidden sm:flex items-center gap-1.5 rounded-md border border-[#e3e2ec] bg-white px-2.5 py-0.5 text-[11px] font-mono text-[#6c6c80] shadow-[0_1px_1px_rgba(0,0,0,0.02)]">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#3f7a53]" />
                    <span>serp-ai.app/audits/live</span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-[#ece9fb] px-2.5 py-0.5 text-[11px] font-medium text-[#5a47c8]">
                    <span className="relative flex h-1.5 w-1.5">
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#6d5bd6] opacity-75" />
                      <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-[#6d5bd6]" />
                    </span>
                    6 Agents Active
                  </span>
                </div>
              </div>

              {/* Main Command Dashboard Content */}
              <div className="p-5 sm:p-6 lg:p-7 space-y-5">
                {/* Top Health Section & Key Metrics */}
                <div className="grid grid-cols-[auto_1fr] items-center gap-5 sm:gap-6">
                  {/* Health Radial Gauge */}
                  <div className="relative h-[116px] w-[116px] sm:h-[132px] sm:w-[132px] shrink-0">
                    <svg viewBox="0 0 120 120" className="h-full w-full -rotate-90">
                      <circle cx="60" cy="60" r="50" fill="none" stroke="#eeedf6" strokeWidth="10" />
                      <motion.circle
                        cx="60" cy="60" r="50" fill="none" stroke="url(#heroRing)" strokeWidth="10" strokeLinecap="round"
                        strokeDasharray={314}
                        initial={{ strokeDashoffset: 314 }}
                        animate={{ strokeDashoffset: 314 - 314 * 0.82 }}
                        transition={{ delay: 0.9, duration: 1.6, ease: [0.22, 1, 0.36, 1] }}
                      />
                      <defs>
                        <linearGradient id="heroRing" x1="0" y1="0" x2="1" y2="1">
                          <stop offset="0%" stopColor="#6d5bd6" />
                          <stop offset="100%" stopColor="#9a8cf0" />
                        </linearGradient>
                      </defs>
                    </svg>
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <span className="text-[32px] sm:text-[38px] font-bold leading-none tracking-[-0.03em] text-[#151426]">82</span>
                      <span className="mt-1 text-[11px] font-medium text-[#6c6c80]">Health Score</span>
                      <span className="mt-0.5 rounded bg-[#e5f1e8] px-1.5 py-0.2 text-[9.5px] font-semibold text-[#3f7a53]">Grade A-</span>
                    </div>
                  </div>

                  {/* 3 Metric Cards */}
                  <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
                    {[
                      ["Pages", "50", "100% crawl"],
                      ["Issues", "76", "0 Critical"],
                      ["Resolved", "9", "Verified"],
                    ].map(([l, v, sub]) => (
                      <div key={l} className="rounded-xl border border-[#ecebf3] bg-[#fafafc] p-2.5 sm:p-3">
                        <p className="text-[11px] font-medium text-[#8a89a0]">{l}</p>
                        <p className="text-[20px] sm:text-[22px] font-bold tracking-[-0.02em] text-[#151426]">{v}</p>
                        <p className="mt-0.5 text-[10px] text-[#3f7a53] font-medium">{sub}</p>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Agent Activity Bar */}
                <div className="rounded-xl border border-[#ebe9f6] bg-[#f8f7fd] px-3.5 py-2.5 text-[12px]">
                  <div className="flex items-center justify-between text-[#5a47c8] font-medium">
                    <span className="flex items-center gap-1.5">
                      <span className="h-1.5 w-1.5 rounded-full bg-[#6d5bd6]" />
                      LangGraph Orchestrator
                    </span>
                    <span className="text-[11px] text-[#7c7b92]">Parallel execution</span>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {[
                      "Technical A1",
                      "On-Page A2",
                      "Content A3",
                      "Keyword A4",
                      "Speed A5",
                      "Structure A6",
                    ].map((agent) => (
                      <span
                        key={agent}
                        className="rounded-md border border-[#dedcee] bg-white px-2 py-0.5 text-[10.5px] font-medium text-[#44435a] shadow-[0_1px_1px_rgba(0,0,0,0.02)]"
                      >
                        {agent}
                      </span>
                    ))}
                  </div>
                </div>

                {/* Severity Breakdown Bars */}
                <div className="space-y-2 rounded-xl border border-[#ecebf3] bg-[#fbfbfd] p-3.5">
                  <div className="flex items-center justify-between text-[11.5px] font-medium text-[#6c6c80] mb-1">
                    <span>Severity Breakdown</span>
                    <span>76 Total Issues</span>
                  </div>
                  {[
                    ["Critical", 0, "#d64545"],
                    ["High", 12, "#d9792f"],
                    ["Medium", 41, "#6d5bd6"],
                    ["Low", 23, "#8a89a0"],
                  ].map(([l, n, c]) => (
                    <div key={l as string} className="grid grid-cols-[60px_1fr_28px] items-center gap-2.5 text-[11.5px]">
                      <span className="font-medium text-[#6c6c80]">{l}</span>
                      <div className="h-1.5 overflow-hidden rounded-full bg-[#eeedf6]">
                        <motion.div
                          className="h-full rounded-full"
                          style={{ background: c as string }}
                          initial={{ width: 0 }}
                          animate={{ width: `${((n as number) / 41) * 100}%` }}
                          transition={{ delay: 1.1, duration: 1.2, ease: [0.22, 1, 0.36, 1] }}
                        />
                      </div>
                      <span className="text-right font-mono font-medium text-[#44435a]">{n as number}</span>
                    </div>
                  ))}
                </div>

                {/* Live Finding Mini Card with Before/After Diff */}
                <div className="rounded-xl border border-[#dedcee] bg-white p-3.5 shadow-[0_2px_8px_-3px_rgba(0,0,0,0.04)]">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#fbe9df] px-2 py-0.5 text-[10.5px] font-semibold text-[#a8571f]">
                      <span className="h-1.5 w-1.5 rounded-full bg-[#d9792f]" /> High Priority Fix
                    </span>
                    <span className="text-[11px] font-medium text-[#3f7a53] bg-[#e5f1e8] px-2 py-0.5 rounded">
                      Measured Evidence
                    </span>
                  </div>
                  <p className="mt-2 text-[13px] font-semibold text-[#151426] line-clamp-1">
                    Page title is too short to describe the page
                  </p>
                  <div className="mt-2.5 grid grid-cols-2 gap-2 text-[11px]">
                    <div className="rounded-lg border border-[#efd9d6] bg-[#fdf2f1] px-2.5 py-1.5">
                      <span className="text-[9.5px] font-bold uppercase tracking-wider text-[#a8571f]">Before</span>
                      <p className="font-mono text-[#7a6563] truncate">Home</p>
                    </div>
                    <div className="rounded-lg border border-[#d3e6d9] bg-[#f0f8f3] px-2.5 py-1.5">
                      <span className="text-[9.5px] font-bold uppercase tracking-wider text-[#3f7a53]">Proposed</span>
                      <p className="font-medium text-[#2d573b] truncate">Sourdough Bakery &amp; Cafe</p>
                    </div>
                  </div>
                </div>
              </div>
            </motion.div>

            {/* Floating verification badge */}
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: [0, 6, 0] }}
              transition={{ opacity: { delay: 1.3, duration: 0.6 }, y: { delay: 1.3, duration: 6, repeat: Infinity, ease: "easeInOut" } }}
              className="absolute -bottom-5 left-3 sm:-left-4 flex items-center gap-2.5 rounded-xl border border-[#d3e6d9] bg-white px-3.5 py-2.5 shadow-[0_16px_36px_-12px_rgba(30,100,60,0.25)]"
            >
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#e5f1e8] text-[#3f7a53]">
                <Check className="h-3.5 w-3.5 stroke-[2.5]" />
              </span>
              <div>
                <p className="text-[12.5px] font-semibold leading-tight text-[#151426]">Verified on live page</p>
                <p className="text-[11px] text-[#6c6c80]">Re-crawl confirmed: 100% resolved</p>
              </div>
            </motion.div>

            {/* Floating human approval badge on top right */}
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 1.5, duration: 0.5 }}
              className="hidden sm:flex absolute -top-3.5 -right-3 items-center gap-1.5 rounded-full border border-[#dedcee] bg-white px-3 py-1 shadow-[0_8px_20px_-6px_rgba(20,15,60,0.12)] text-[11.5px] font-medium text-[#151426]"
            >
              <span className="h-2 w-2 rounded-full bg-[#6d5bd6]" />
              <span>Human Approval Required</span>
            </motion.div>
          </motion.div>
        </div>
      </section>

      {/* Example finding */}
      <section className="border-b border-[#ecebf3] pb-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <FindingCard />
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>How it works</Eyebrow>
            <H2>From “what’s wrong?” to “it’s fixed, and here’s the proof.”</H2>
            <Lede>Every finding follows the same path, so you can always see where it stands.</Lede>
          </motion.div>
          <Pipeline />
          <Columns items={STEPS} />
        </div>
      </section>

      {/* Architecture + agents */}
      <section id="agents" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>Multi-agent architecture</Eyebrow>
            <H2>One orchestrator. Seven specialists. One explainable diagnosis.</H2>
            <Lede>The orchestrator runs six audit agents in parallel with timeouts and retries. A seventh agent resolves conflicts between them, scores priority and writes the explanation.</Lede>
          </motion.div>
          <Architecture />
          <CapabilityExplorer />
        </div>
      </section>

      {/* Explainable AI + prioritisation */}
      <section id="evidence" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>Explainable AI and prioritisation</Eyebrow>
            <H2>Every issue comes with evidence, a reason and a fix.</H2>
            <Lede>Findings are ranked Critical, High, Medium or Low, then scored with a formula you can read. Pick a level to see how the score is built.</Lede>
          </motion.div>
          <EvidencePriority />
        </div>
      </section>

      {/* Recommendations, approval, verification */}
      <section id="workflow" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>Recommendations, approval and verification</Eyebrow>
            <H2>Suggestions you approve. Results we check.</H2>
            <Lede>Recommendations are grounded in what your pages actually say. Nothing is applied until you approve it, and afterwards SERP AI re-crawls the page to see whether the issue is really gone.</Lede>
          </motion.div>
          <ApprovalDemo />
        </div>
      </section>

      {/* Reporting */}
      <section id="reports" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>SEO reporting</Eyebrow>
            <H2>Reports you can hand to anyone.</H2>
            <Lede>Audit summaries, issue distribution, recommendations and verification results, exported as a branded PDF or as CSV files.</Lede>
          </motion.div>
          <ReportPreview />
        </div>
      </section>

      {/* Availability */}
      <section id="available" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>What is available</Eyebrow>
            <H2>What works today, and what does not yet.</H2>
            <Lede>We label every capability plainly. Available means built and working. Needs API key means it works once you add an optional key. Not yet available means it is not built.</Lede>
          </motion.div>
          <Availability />
        </div>
      </section>

      {/* Promises */}
      <section id="promises" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>Our promises</Eyebrow>
            <H2>Honest by design.</H2>
            <Lede>Plenty of SEO tools fill the screen with numbers nobody can trace. SERP AI shows only what it can stand behind.</Lede>
          </motion.div>
          <Columns items={PROMISES} check />
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="border-b border-[#ecebf3] py-24">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <motion.div {...fade}>
            <Eyebrow>FAQ</Eyebrow>
            <H2>Questions, answered plainly.</H2>
          </motion.div>
          <div className="mt-10 max-w-2xl border-t border-[#ecebf3]">
            {FAQ.map(([q, a]) => (
              <details key={q} className="group border-b border-[#ecebf3] py-5">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-[16.5px] font-medium">
                  {q}
                  <ChevronDown className="h-4 w-4 shrink-0 text-[#8a89a0] transition-transform duration-300 group-open:rotate-180" />
                </summary>
                <p className={`mt-3 max-w-xl text-[15px] leading-relaxed ${SOFT}`}>{a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* Final Pre-Footer CTA */}
      <section className="relative overflow-hidden border-b border-[#ecebf3] py-24 sm:py-32">
        {/* Soft violet backdrop accents */}
        <div className="pointer-events-none absolute inset-0">
          <div
            className="absolute inset-0 opacity-80"
            style={{
              background:
                "radial-gradient(65% 75% at 50% 0%, rgba(109,91,214,0.12) 0%, rgba(109,91,214,0.03) 50%, rgba(250,250,252,0) 80%)",
            }}
          />
          <div
            className="absolute inset-0 opacity-40"
            style={{
              backgroundImage:
                "linear-gradient(rgba(109,91,214,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(109,91,214,0.06) 1px, transparent 1px)",
              backgroundSize: "48px 48px",
              maskImage: "radial-gradient(60% 70% at 50% 30%, black 0%, transparent 80%)",
            }}
          />
        </div>

        <motion.div
          {...fade}
          className="relative mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8"
        >
          <div className="relative mx-auto max-w-4xl overflow-hidden rounded-[28px] border border-[#e4e2ef] bg-white p-8 sm:p-12 lg:p-16 text-center shadow-[0_36px_80px_-24px_rgba(45,30,120,0.18),0_12px_32px_-12px_rgba(20,15,60,0.06)]">
            {/* Ambient decorative glow */}
            <div className="pointer-events-none absolute -top-24 left-1/2 h-56 w-96 -translate-x-1/2 rounded-full bg-[#6d5bd6]/15 blur-3xl" />

            <div className="inline-flex items-center gap-2 rounded-full border border-[#dedcec] bg-[#f8f7fd] px-3.5 py-1 text-[12px] font-semibold uppercase tracking-[0.12em] text-[#5a47c8]">
              <Sparkles className="h-3.5 w-3.5 text-[#6d5bd6]" />
              Start Free Audit
            </div>

            <h2 className="mt-5 text-[34px] font-bold leading-[1.08] tracking-[-0.035em] sm:text-[48px] lg:text-[54px] text-[#151426]">
              Your website.
              <br />
              <GradientWord>Understood. Improved. Growing.</GradientWord>
            </h2>

            <p className="mx-auto mt-5 max-w-xl text-[16px] leading-relaxed text-[#6c6c80] sm:text-[18px]">
              Deploy six specialist AI agents in parallel to audit technical SEO, content gaps, keywords, and Core Web Vitals with explainable evidence and verified fixes.
            </p>

            <div className="mt-8 flex justify-center">
              <UrlForm />
            </div>

            <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-[13px] text-[#6c6c80] border-t border-[#f0eff6] pt-6">
              <span className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[#3f7a53]" /> 2-minute autonomous crawl</span>
              <span className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[#3f7a53]" /> 100% human-approved changes</span>
              <span className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[#3f7a53]" /> Closed-loop verification</span>
            </div>
          </div>
        </motion.div>
      </section>

      {/* Footer */}
      <footer className="relative border-t border-[#dedcec] bg-gradient-to-b from-[#fafafc] via-[#f5f4fb] to-[#eeebf8] pt-20 pb-12 overflow-hidden text-[#151426]">
        {/* Subtle decorative glow */}
        <div className="pointer-events-none absolute -top-32 left-1/2 h-64 w-[680px] -translate-x-1/2 rounded-full bg-[#6d5bd6]/8 blur-3xl" />

        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 gap-12 sm:grid-cols-2 md:grid-cols-12 lg:gap-14">
            {/* Brand column */}
            <div className="sm:col-span-2 md:col-span-4 lg:col-span-4 max-w-sm space-y-4">
              <Link
                to="/"
                className="inline-flex items-center select-none text-[21px] sm:text-[23px] font-semibold tracking-[-0.025em] text-[#151426] transition-opacity hover:opacity-80"
                aria-label="SERP AI home"
              >
                SERP AI
              </Link>
              <p className="text-[13.5px] font-semibold text-[#5a47c8]">
                Discover. Diagnose. Optimize.
              </p>
              <p className="text-[13.5px] leading-relaxed text-[#6c6c80]">
                An explainable, multi-agent AI platform that audits websites for search visibility, explains findings with verifiable page evidence, proposes human-approved fixes, and re-crawls to confirm results.
              </p>
              <div className="pt-2">
                <div className="inline-flex items-center gap-2 rounded-full border border-[#dedcec] bg-white/80 px-3 py-1 text-[11.5px] font-medium text-[#44435a] shadow-[0_1px_2px_rgba(0,0,0,0.02)] backdrop-blur">
                  <span className="relative flex h-2 w-2">
                    <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#3f7a53] opacity-75" />
                    <span className="relative inline-flex h-2 w-2 rounded-full bg-[#3f7a53]" />
                  </span>
                  <span>All 7 AI Agents Operational</span>
                </div>
              </div>
            </div>

            {/* Product links */}
            <div className="sm:col-span-1 md:col-span-2 lg:col-span-2 space-y-3.5">
              <p className="text-[12px] font-bold uppercase tracking-[0.14em] text-[#151426]">Product</p>
              <ul className="space-y-2.5 text-[13.5px]">
                <li>
                  <Link to="/app/audits/new" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Website Audit
                  </Link>
                </li>
                <li>
                  <a href="#agents" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    AI Agents (A1–A7)
                  </a>
                </li>
                <li>
                  <a href="#workflow" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    SEO Recommendations
                  </a>
                </li>
                <li>
                  <a href="#how" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    How It Works
                  </a>
                </li>
                <li>
                  <Link to="/app" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Audit Dashboard
                  </Link>
                </li>
                <li>
                  <Link to="/app/audits" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Audit History
                  </Link>
                </li>
              </ul>
            </div>

            {/* Resources */}
            <div className="sm:col-span-1 md:col-span-2 lg:col-span-2 space-y-3.5">
              <p className="text-[12px] font-bold uppercase tracking-[0.14em] text-[#151426]">Resources</p>
              <ul className="space-y-2.5 text-[13.5px]">
                <li>
                  <a href="/docs" target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    <span>API Documentation</span>
                    <ExternalLink className="h-3 w-3 opacity-70" />
                  </a>
                </li>
                <li>
                  <a href="#faq" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Frequently Asked Questions
                  </a>
                </li>
                <li>
                  <Link to="/app/knowledge" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    SEO Knowledge Base
                  </Link>
                </li>
                <li>
                  <Link to="/app/help" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Help Center &amp; Guides
                  </Link>
                </li>
                <li>
                  <Link to="/app/observatory" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Issue Observatory
                  </Link>
                </li>
              </ul>
            </div>

            {/* Company */}
            <div className="sm:col-span-1 md:col-span-2 lg:col-span-2 space-y-3.5">
              <p className="text-[12px] font-bold uppercase tracking-[0.14em] text-[#151426]">Company</p>
              <ul className="space-y-2.5 text-[13.5px]">
                <li>
                  <a href="#promises" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    About Us &amp; Promises
                  </a>
                </li>
                <li>
                  <a href="#agents" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Our Technology
                  </a>
                </li>
                <li>
                  <Link to="/app/evaluation" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Research &amp; Evaluation
                  </Link>
                </li>
                <li>
                  <a href="#available" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    What is Available
                  </a>
                </li>
                <li>
                  <a href="mailto:support@serpai.io" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Contact Us
                  </a>
                </li>
              </ul>
            </div>

            {/* Legal */}
            <div className="sm:col-span-1 md:col-span-2 lg:col-span-2 space-y-3.5">
              <p className="text-[12px] font-bold uppercase tracking-[0.14em] text-[#151426]">Legal &amp; Trust</p>
              <ul className="space-y-2.5 text-[13.5px]">
                <li>
                  <button onClick={() => setLegalModal("privacy")} className="text-left text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Privacy Policy
                  </button>
                </li>
                <li>
                  <button onClick={() => setLegalModal("terms")} className="text-left text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Terms of Service
                  </button>
                </li>
                <li>
                  <button onClick={() => setLegalModal("cookies")} className="text-left text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Cookie Policy
                  </button>
                </li>
                <li>
                  <a href="#promises" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Safe Crawl Guarantee
                  </a>
                </li>
                <li>
                  <a href="#workflow" className="text-[#6c6c80] transition-colors hover:text-[#6d5bd6]">
                    Human Approval Workflow
                  </a>
                </li>
              </ul>
            </div>
          </div>

          {/* Bottom Bar */}
          <div className="mt-16 flex flex-col items-center justify-between gap-4 border-t border-[#dedcec] pt-8 text-[12.5px] text-[#8a89a0] sm:flex-row">
            <p>
              &copy; {new Date().getFullYear()} SERP AI Platform. All rights reserved.
            </p>

            <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
              <button onClick={() => setLegalModal("privacy")} className="hover:text-[#6d5bd6] transition-colors">
                Privacy Policy
              </button>
              <span className="text-[#dedcec]">&bull;</span>
              <button onClick={() => setLegalModal("terms")} className="hover:text-[#6d5bd6] transition-colors">
                Terms of Service
              </button>
              <span className="text-[#dedcec]">&bull;</span>
              <button onClick={() => setLegalModal("cookies")} className="hover:text-[#6d5bd6] transition-colors">
                Cookie Policy
              </button>
              <span className="text-[#dedcec]">&bull;</span>
              <a href="#how" className="hover:text-[#6d5bd6] transition-colors">
                Back to top &uarr;
              </a>
            </div>
          </div>
        </div>
      </footer>

      {/* Legal Policy Modal */}
      <AnimatePresence>
        {legalModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-[#151426]/40 backdrop-blur-sm"
              onClick={() => setLegalModal(null)}
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 12 }}
              transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
              className="relative w-full max-w-2xl overflow-hidden rounded-[24px] border border-[#dedcec] bg-white shadow-[0_32px_80px_-20px_rgba(20,15,60,0.25)]"
              role="dialog"
              aria-modal="true"
            >
              <div className="flex items-center justify-between border-b border-[#eeedf5] bg-[#fafafc] px-6 py-4">
                <div className="flex items-center gap-2.5">
                  <span className="text-[16px] font-semibold tracking-[-0.025em] text-[#151426]">
                    SERP AI
                  </span>
                  <span className="text-[#dedcec]">&bull;</span>
                  <h3 className="text-[15px] font-semibold text-[#5a47c8]">
                    {LEGAL_CONTENT[legalModal].title}
                  </h3>
                </div>
                <button
                  onClick={() => setLegalModal(null)}
                  className="rounded-lg p-1.5 text-[#8a89a0] transition-colors hover:bg-[#eeedf5] hover:text-[#151426]"
                  aria-label="Close dialog"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="max-h-[65vh] overflow-y-auto px-6 py-6 space-y-5 text-[14px] leading-relaxed text-[#44435a]">
                <p className="text-[13px] font-medium text-[#6d5bd6]">
                  {LEGAL_CONTENT[legalModal].subtitle}
                </p>
                {LEGAL_CONTENT[legalModal].sections.map((sec) => (
                  <div key={sec.heading} className="rounded-xl border border-[#ecebf3] bg-[#fbfbfd] p-4">
                    <h4 className="text-[14px] font-semibold text-[#151426] mb-1.5">
                      {sec.heading}
                    </h4>
                    <p className="text-[13.5px] text-[#6c6c80] leading-relaxed">
                      {sec.body}
                    </p>
                  </div>
                ))}
              </div>

              <div className="flex justify-end border-t border-[#eeedf5] bg-[#fafafc] px-6 py-3.5">
                <button
                  onClick={() => setLegalModal(null)}
                  className="rounded-xl px-5 py-2 text-[13.5px] font-medium text-white shadow-[0_4px_12px_-3px_rgba(109,91,214,0.6)] transition hover:brightness-110"
                  style={{ background: ACCENT }}
                >
                  Got it, close
                </button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
