import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CATEGORY_LABEL, SEVERITIES, SEVERITY_COLOR, cn, healthTone } from "@/lib/utils";

const axis = { stroke: "rgb(var(--muted-foreground) / 0.7)", fontSize: 11, tickLine: false, axisLine: false };

function ChartTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-border/90 bg-card/95 px-3.5 py-2.5 text-xs shadow-xl backdrop-blur-xl">
      {label !== undefined && <p className="mb-1.5 font-medium text-foreground">{label}</p>}
      {payload.map((p: any) => (
        <p key={p.dataKey ?? p.name} className="flex items-center gap-2 py-0.5">
          <span className="h-2 w-2 rounded-full shadow-xs" style={{ background: p.color || p.payload?.fill || "#8B5CF6" }} />
          <span className="text-muted-foreground">{p.name}</span>
          <span className="ml-auto font-semibold tabular-nums text-foreground">{p.value}</span>
        </p>
      ))}
    </div>
  );
}

export function HealthRing({ score, size = 132, label = "Health score" }: { score: number | null | undefined; size?: number; label?: string }) {
  const r = (size - 14) / 2;
  const c = 2 * Math.PI * r;
  const v = score ?? 0;
  return (
    <div className="relative inline-flex items-center justify-center group" style={{ width: size, height: size }}>
      <div className="absolute inset-2 rounded-full bg-primary/5 blur-md -z-10 group-hover:bg-primary/10 transition-colors" />
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(var(--border) / 0.6)" strokeWidth="8" />
        <circle
          cx={size / 2} cy={size / 2} r={r} fill="none" stroke="url(#healthGradient)" strokeWidth="8" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c - (c * v) / 100} style={{ transition: "stroke-dashoffset 900ms ease" }}
        />
        <defs>
          <linearGradient id="healthGradient" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#8B5CF6" />
            <stop offset="100%" stopColor="#6366F1" />
          </linearGradient>
        </defs>
      </svg>
      <div className="absolute text-center">
        <div className={cn("text-3xl font-bold tabular-nums tracking-tight", healthTone(score))}>{score ?? "—"}</div>
        <div className="text-[11px] font-medium text-muted-foreground">{label}</div>
      </div>
    </div>
  );
}

export function SeverityDonut({ counts, height = 200 }: { counts: Record<string, number>; height?: number }) {
  const data = SEVERITIES.map((s) => ({ name: s.charAt(0) + s.slice(1).toLowerCase(), value: counts[s] ?? 0, fill: SEVERITY_COLOR[s] })).filter((d) => d.value > 0);
  const total = data.reduce((a, b) => a + b.value, 0);
  if (!total) return <div className="flex items-center justify-center text-xs text-muted-foreground" style={{ height }}>No issues</div>;
  return (
    <div className="flex items-center gap-6">
      <div style={{ width: height, height }} className="relative shrink-0">
        <ResponsiveContainer>
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius="70%" outerRadius="92%" paddingAngle={3} stroke="none">
              {data.map((d) => <Cell key={d.name} fill={d.fill} />)}
            </Pie>
            <Tooltip content={<ChartTooltip />} />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold tabular-nums tracking-tight">{total}</span>
          <span className="text-[11px] font-medium text-muted-foreground">issues</span>
        </div>
      </div>
      <ul className="space-y-2.5 text-xs">
        {SEVERITIES.map((s) => (
          <li key={s} className="flex items-center gap-2.5">
            <span className="h-2 w-2 rounded-full shadow-xs" style={{ background: SEVERITY_COLOR[s] }} />
            <span className="w-16 font-medium text-muted-foreground">{s.charAt(0) + s.slice(1).toLowerCase()}</span>
            <span className="font-semibold tabular-nums text-foreground">{counts[s] ?? 0}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function CategoryBars({ counts, height = 220, onSelect }: { counts: Record<string, number>; height?: number; onSelect?: (category: string) => void }) {
  const data = Object.keys(CATEGORY_LABEL).map((k) => ({ key: k, name: CATEGORY_LABEL[k], value: counts[k] ?? 0 }));
  return (
    <div style={{ height }}>
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="rgb(var(--border) / 0.5)" strokeDasharray="3 3" />
          <XAxis dataKey="name" {...axis} />
          <YAxis allowDecimals={false} {...axis} />
          <Tooltip content={<ChartTooltip />} cursor={{ fill: "rgb(var(--muted) / 0.5)", radius: 6 }} />
          <Bar dataKey="value" name="Issues" radius={[6, 6, 0, 0]} fill="#8B5CF6" maxBarSize={40}
               onClick={(d: any) => onSelect?.(d.key)} style={{ cursor: onSelect ? "pointer" : "default" }} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function StackedCategorySeverity({ data, height = 240 }: { data: Record<string, Record<string, number>>; height?: number }) {
  const rows = Object.keys(CATEGORY_LABEL).map((k) => ({ name: CATEGORY_LABEL[k], ...(data[k] || {}) }));
  return (
    <div style={{ height }}>
      <ResponsiveContainer>
        <BarChart data={rows} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="rgb(var(--border) / 0.5)" strokeDasharray="3 3" />
          <XAxis dataKey="name" {...axis} />
          <YAxis allowDecimals={false} {...axis} />
          <Tooltip content={<ChartTooltip />} cursor={{ fill: "rgb(var(--muted) / 0.5)", radius: 6 }} />
          {SEVERITIES.map((s, i) => (
            <Bar key={s} dataKey={s} name={s.charAt(0) + s.slice(1).toLowerCase()} stackId="a" fill={SEVERITY_COLOR[s]} maxBarSize={40}
                 radius={i === SEVERITIES.length - 1 ? [6, 6, 0, 0] : [0, 0, 0, 0]} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function HealthLine({ points, height = 220 }: { points: { label: string; health_score: number | null }[]; height?: number }) {
  if (!points.length) return <div className="flex items-center justify-center text-xs text-muted-foreground" style={{ height }}>Complete an audit to see trends</div>;
  return (
    <div style={{ height }}>
      <ResponsiveContainer>
        <LineChart data={points} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="rgb(var(--border) / 0.5)" strokeDasharray="3 3" />
          <XAxis dataKey="label" {...axis} />
          <YAxis domain={[0, 100]} {...axis} />
          <Tooltip content={<ChartTooltip />} />
          <Line type="monotone" dataKey="health_score" name="Health" stroke="#8B5CF6" strokeWidth={2.5} dot={{ r: 3.5, fill: "#8B5CF6", strokeWidth: 1.5, stroke: "#ffffff" }} activeDot={{ r: 6, fill: "#7C3AED" }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function PriorityBreakdown({ priority }: { priority: { severity: number; impact: number; frequency: number; confidence: number; weights: Record<string, number>; contributions: Record<string, number>; score: number } }) {
  const rows = [
    { k: "severity", label: "Severity (S)" },
    { k: "impact", label: "Impact (I)" },
    { k: "frequency", label: "Frequency (F)" },
    { k: "confidence", label: "Confidence (C)" },
  ];
  return (
    <div className="space-y-3">
      {rows.map(({ k, label }) => {
        const value = (priority as any)[k] as number;
        const w = priority.weights[k];
        const c = priority.contributions[k];
        return (
          <div key={k}>
            <div className="mb-1.5 flex justify-between text-xs">
              <span className="font-medium text-muted-foreground">{label}</span>
              <span className="tabular-nums">
                {w.toFixed(2)} × {value.toFixed(0)} = <span className="font-semibold text-foreground">{c.toFixed(1)}</span>
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-muted/80">
              <div className="h-full rounded-full bg-gradient-to-r from-violet-600 to-indigo-600 transition-all duration-300" style={{ width: `${(c / Math.max(1, priority.score)) * 100}%`, opacity: 0.35 + 0.65 * (c / Math.max(1, priority.score)) }} />
            </div>
          </div>
        );
      })}
      <div className="flex items-center justify-between border-t border-border/80 pt-2.5 text-xs">
        <span className="font-mono text-muted-foreground">PS = 0.40·S + 0.30·I + 0.20·F + 0.10·C</span>
        <span className="text-lg font-bold tabular-nums text-primary">{priority.score.toFixed(1)}</span>
      </div>
    </div>
  );
}
