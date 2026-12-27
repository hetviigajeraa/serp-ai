import * as React from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";
import { cn, SEVERITY_COLOR, METHOD_LABEL } from "@/lib/utils";
import type { Severity } from "@/lib/types";

/* ---------- Card ---------- */
export function Card({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-border/80 bg-card/85 backdrop-blur-md shadow-card dark:shadow-card-dark transition-all duration-200 hover:border-border",
        className,
      )}
      {...p}
    />
  );
}
export function CardHeader({
  title,
  description,
  action,
  className,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex items-start justify-between gap-4 px-6 pt-5 pb-3.5", className)}>
      <div className="min-w-0">
        <h3 className="text-sm font-semibold tracking-tight text-foreground">{title}</h3>
        {description && <p className="mt-0.5 text-xs text-muted-foreground">{description}</p>}
      </div>
      {action}
    </div>
  );
}
export function CardBody({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-6 pb-6", className)} {...p} />;
}

/* ---------- Badge ---------- */
export function Badge({
  className,
  tone = "default",
  children,
}: {
  className?: string;
  tone?: "default" | "purple" | "green" | "red" | "orange" | "outline";
  children: React.ReactNode;
}) {
  const tones = {
    default: "bg-muted/80 text-muted-foreground border-border/80",
    purple: "bg-primary/15 text-primary border-primary/30 dark:bg-primary/20",
    green: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
    red: "bg-red-500/15 text-red-600 dark:text-red-400 border-red-500/30",
    orange: "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30",
    outline: "bg-card/40 text-muted-foreground border-border/80 hover:border-border",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium leading-4 tracking-tight shadow-xs transition-colors",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: Severity | string }) {
  const color = SEVERITY_COLOR[severity as Severity] ?? "#A1A1AA";
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-border/80 bg-card/60 px-2.5 py-0.5 text-[11px] font-medium shadow-xs">
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: color, boxShadow: `0 0 6px ${color}80` }} />
      {severity.charAt(0) + severity.slice(1).toLowerCase()}
    </span>
  );
}

export function MethodBadge({ method }: { method: string }) {
  return <Badge tone={method === "ai" ? "purple" : "outline"}>{METHOD_LABEL[method] ?? method}</Badge>;
}

const STATUS_TONE: Record<string, "default" | "purple" | "green" | "red" | "orange" | "outline"> = {
  completed: "green",
  resolved: "green",
  approved: "purple",
  applied: "green",
  running: "purple",
  queued: "default",
  failed: "red",
  unresolved: "red",
  rejected: "outline",
  cancelled: "outline",
  partially_resolved: "orange",
  partial: "orange",
  verification_failed: "orange",
  in_progress: "purple",
  open: "default",
  pending: "default",
  skipped: "outline",
  downloaded: "purple",
  rolled_back: "outline",
  ignored: "outline",
};
export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge tone={STATUS_TONE[status] ?? "default"}>
      {status === "running" && <span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulseDot" />}
      {status.replace(/_/g, " ")}
    </Badge>
  );
}

/* ---------- Form controls ---------- */
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...p }, ref) => (
    <input
      ref={ref}
      className={cn(
        "h-10 w-full rounded-xl border border-border/80 bg-card/70 px-3.5 text-sm placeholder:text-muted-foreground/60 transition-all focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/15 disabled:opacity-50",
        className,
      )}
      {...p}
    />
  ),
);
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...p }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        "w-full rounded-xl border border-border/80 bg-card/70 px-3.5 py-2.5 text-sm placeholder:text-muted-foreground/60 transition-all focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/15",
        className,
      )}
      {...p}
    />
  ),
);
Textarea.displayName = "Textarea";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, ...p }, ref) => (
    <select
      ref={ref}
      className={cn(
        "h-10 rounded-xl border border-border/80 bg-card/80 px-3 text-sm transition-all focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/15",
        className,
      )}
      {...p}
    >
      {children}
    </select>
  ),
);
Select.displayName = "Select";

export function Label({
  children,
  htmlFor,
  hint,
  className,
}: {
  children: React.ReactNode;
  htmlFor?: string;
  hint?: React.ReactNode;
  className?: string;
}) {
  return (
    <label htmlFor={htmlFor} className={cn("mb-1.5 block text-xs font-semibold text-foreground/90", className)}>
      {children}
      {hint && <span className="ml-1.5 font-normal text-muted-foreground">{hint}</span>}
    </label>
  );
}

export function Switch({
  checked,
  onChange,
  label,
  description,
  id,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  description?: string;
  id?: string;
}) {
  return (
    <label htmlFor={id} className="flex cursor-pointer items-start justify-between gap-4 py-2.5">
      <span>
        <span className="block text-sm font-medium">{label}</span>
        {description && <span className="block text-xs text-muted-foreground">{description}</span>}
      </span>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative mt-0.5 h-5 w-9 shrink-0 rounded-full border transition-colors",
          checked ? "border-primary bg-primary" : "border-border bg-muted",
        )}
      >
        <span
          className={cn(
            "absolute top-0.5 h-3.5 w-3.5 rounded-full bg-white transition-transform shadow-xs",
            checked ? "translate-x-[18px]" : "translate-x-0.5",
          )}
        />
      </button>
    </label>
  );
}

export function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return <p className="mt-1 text-xs text-red-500 font-medium">{message}</p>;
}

/* ---------- Feedback ---------- */
export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-xl bg-muted/80", className)} />;
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-4 w-4 animate-spin text-primary", className)} />;
}

export function Progress({ value, className }: { value: number; className?: string }) {
  return (
    <div className={cn("h-2 w-full overflow-hidden rounded-full bg-muted/80", className)}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-violet-600 to-indigo-600 transition-[width] duration-500 ease-out shadow-[0_0_8px_rgba(139,92,246,0.4)]"
        style={{ width: `${Math.max(0, Math.min(100, value))}%` }}
      />
    </div>
  );
}

export function EmptyState({
  icon: Icon = Inbox,
  title,
  description,
  action,
  className,
}: {
  icon?: React.ElementType;
  title: string;
  description?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center px-6 py-16 text-center", className)}>
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-primary/20 bg-primary/10 shadow-glow">
        <Icon className="h-6 w-6 text-primary" />
      </div>
      <p className="text-base font-semibold">{title}</p>
      {description && <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-muted-foreground">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof Error ? error.message : "Something went wrong";
  return (
    <div className="flex items-start gap-3.5 rounded-2xl border border-red-500/25 bg-red-500/5 p-5 text-sm">
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-500" />
      <div className="flex-1">
        <p className="font-semibold text-red-500">Couldn't load this data</p>
        <p className="mt-0.5 text-xs text-muted-foreground">{message}</p>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded-lg border border-red-500/30 px-3 py-1 text-xs font-medium text-red-500 hover:bg-red-500/10 transition-colors"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone,
}: {
  label: string;
  value: React.ReactNode;
  hint?: React.ReactNode;
  icon?: React.ElementType;
  tone?: string;
}) {
  return (
    <Card className="group relative overflow-hidden p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-glow">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-muted-foreground">{label}</p>
        {Icon && (
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-primary/10 text-primary transition-transform duration-200 group-hover:scale-110">
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>
      <p className={cn("mt-3 text-2xl sm:text-3xl font-bold tracking-tight tabular-nums", tone)}>{value}</p>
      {hint && <p className="mt-1 text-[11px] text-muted-foreground/80">{hint}</p>}
    </Card>
  );
}

export function CodeBlock({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <pre
      className={cn(
        "scrollbar-thin overflow-auto whitespace-pre-wrap break-all rounded-xl border border-border/80 bg-background/90 p-3.5 font-mono text-[11.5px] leading-relaxed text-foreground/90 shadow-inner",
        className,
      )}
    >
      {children}
    </pre>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  eyebrow,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  eyebrow?: React.ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow && (
          <div className="mb-2 inline-flex items-center gap-1.5 rounded-full border border-primary/25 bg-primary/10 px-2.5 py-0.5 text-[11px] font-semibold text-primary">
            {eyebrow}
          </div>
        )}
        <h1 className="truncate text-2xl sm:text-3xl font-bold tracking-tight text-foreground">{title}</h1>
        {description && <p className="mt-1 text-sm text-muted-foreground max-w-2xl">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function Tabs<T extends string>({
  value,
  onChange,
  items,
}: {
  value: T;
  onChange: (v: T) => void;
  items: { value: T; label: React.ReactNode }[];
}) {
  return (
    <div className="inline-flex rounded-xl border border-border/80 bg-muted/40 p-1 backdrop-blur-sm">
      {items.map((it) => (
        <button
          key={it.value}
          onClick={() => onChange(it.value)}
          className={cn(
            "rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all duration-150",
            value === it.value
              ? "bg-card text-foreground shadow-sm font-semibold"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {it.label}
        </button>
      ))}
    </div>
  );
}
