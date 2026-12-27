import * as React from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity, BarChart3, BookOpen, CircleHelp, Boxes, CheckCheck, FileText, FlaskConical, Gauge, LayoutDashboard, ListChecks, Menu, Moon, Plus,
  Settings, Sparkles, Sun, Wand2, X, Files, History, Globe, Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn, shortUrl } from "@/lib/utils";
import { useCurrentAudit, useTheme } from "@/hooks/app";

export function Logo({ className }: { className?: string; compact?: boolean }) {
  return (
    <Link
      to="/"
      className={cn(
        "inline-flex items-center select-none text-[19px] sm:text-[20px] font-semibold tracking-[-0.025em] text-[#151426] dark:text-white transition-opacity hover:opacity-80",
        className,
      )}
      aria-label="SERP AI home"
    >
      SERP AI
    </Link>
  );
}

const MAIN_NAV = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/app/audits/new", label: "Run Site Audit", icon: Plus },
  { to: "/app/audits", label: "Audit History", icon: History, end: true },
  { to: "/app/reports", label: "Reports & Export", icon: FileText },
  { to: "/app/help", label: "Knowledge & Help", icon: CircleHelp },
];

const ADVANCED_NAV = [
  { to: "/app/observatory", label: "Agent Observatory", icon: Boxes },
  { to: "/app/knowledge", label: "Guideline Library", icon: BookOpen },
  { to: "/app/evaluation", label: "Benchmark Evals", icon: FlaskConical },
  { to: "/app/settings", label: "Settings", icon: Settings },
];

function auditNav(id: number) {
  return [
    { to: `/app/audits/${id}`, label: "Executive Report", icon: BarChart3, end: true },
    { to: `/app/audits/${id}/live`, label: "Live Progress", icon: Activity },
    { to: `/app/audits/${id}/recommendations`, label: "Fix Recommendations", icon: Sparkles },
    { to: `/app/audits/${id}/optimization`, label: "Apply Patches", icon: Wand2 },
    { to: `/app/audits/${id}/verification`, label: "Verify Fixes", icon: CheckCheck },
    { to: `/app/audits/${id}/issues`, label: "All Issues", icon: ListChecks },
    { to: `/app/audits/${id}/pages`, label: "Crawled Pages", icon: Files },
    { to: `/app/audits/${id}/details`, label: "Category Analytics", icon: BarChart3 },
  ];
}

function NavItem({ to, label, icon: Icon, end, onClick }: { to: string; label: string; icon: React.ElementType; end?: boolean; onClick?: () => void }) {
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onClick}
      className={({ isActive }) =>
        cn(
          "group relative flex items-center gap-3 rounded-xl px-3 py-2 text-[13px] font-medium transition-all duration-150",
          isActive
            ? "bg-primary/10 text-primary dark:bg-primary/15 font-semibold"
            : "text-muted-foreground hover:bg-muted/70 hover:text-foreground",
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon className={cn("h-4 w-4 shrink-0 transition-colors", isActive ? "text-primary" : "text-muted-foreground group-hover:text-foreground")} />
          <span className="truncate">{label}</span>
          {isActive && (
            <span className="absolute right-2 h-1.5 w-1.5 rounded-full bg-primary" />
          )}
        </>
      )}
    </NavLink>
  );
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { auditId } = useCurrentAudit();
  const audit = useQuery({ queryKey: ["audit", auditId], queryFn: () => api.audit(auditId!).then((r) => r.data), enabled: !!auditId, retry: false });
  return (
    <div className="flex h-full flex-col bg-sidebar/95 backdrop-blur-xl">
      <div className="flex h-16 items-center px-5 border-b border-border/50">
        <Logo />
      </div>
      <nav className="scrollbar-thin flex-1 space-y-6 overflow-y-auto px-3.5 py-4">
        <div>
          <p className="mb-2 px-3 text-[10.5px] font-semibold uppercase tracking-wider text-muted-foreground/70">Navigation</p>
          <div className="space-y-1">
            {MAIN_NAV.map((n) => (
              <NavItem key={n.to} {...n} onClick={onNavigate} />
            ))}
          </div>
        </div>

        {auditId && audit.data && (
          <div>
            <div className="mb-2 px-3">
              <p className="text-[10.5px] font-semibold uppercase tracking-wider text-muted-foreground/70">Active Project</p>
              <div className="mt-1.5 rounded-xl border border-primary/20 bg-primary/5 p-2.5 shadow-xs">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground truncate">
                  <Globe className="h-3.5 w-3.5 text-primary shrink-0" />
                  <span className="truncate" title={audit.data.website.url}>
                    {shortUrl(audit.data.website.url, 24)}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-muted-foreground">
                  <span>Audit #{audit.data.id}</span>
                  <span className={cn("font-medium", audit.data.status === "completed" ? "text-emerald-500" : "text-primary")}>
                    {audit.data.status}
                  </span>
                </div>
              </div>
            </div>
            <div className="mt-2 space-y-1">
              {auditNav(auditId).map((n) => (
                <NavItem key={n.to} {...n} onClick={onNavigate} />
              ))}
            </div>
          </div>
        )}

        <div>
          <p className="mb-2 px-3 text-[10.5px] font-semibold uppercase tracking-wider text-muted-foreground/70">Intelligence</p>
          <div className="space-y-1">
            {ADVANCED_NAV.map((n) => (
              <NavItem key={n.to} {...n} onClick={onNavigate} />
            ))}
          </div>
        </div>
      </nav>

      <div className="border-t border-border/60 p-4">
        <div className="rounded-xl border border-border/70 bg-card/50 p-3 text-[11px] text-muted-foreground">
          <div className="flex items-center gap-1.5 font-medium text-foreground">
            <Zap className="h-3.5 w-3.5 text-primary" /> Multi-Agent Engine
          </div>
          <p className="mt-1 text-[10.5px] leading-relaxed text-muted-foreground/80">
            Explainable AI · 7 specialist agents with closed-loop verification.
          </p>
        </div>
      </div>
    </div>
  );
}

function BackendStatus() {
  const health = useQuery({ queryKey: ["health"], queryFn: () => api.health().then((r) => r.data), refetchInterval: 30000, retry: false });
  const ok = health.data?.database?.ok;
  return (
    <div className="hidden items-center gap-2 rounded-full border border-border/80 bg-card/60 px-3 py-1 text-xs text-muted-foreground sm:flex backdrop-blur-sm" title={health.error ? String(health.error) : undefined}>
      <span className="relative flex h-2 w-2">
        {ok && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />}
        <span className={cn("relative inline-flex h-2 w-2 rounded-full", health.isLoading ? "bg-amber-400" : ok ? "bg-emerald-500" : "bg-red-500")} />
      </span>
      <span className="font-medium text-foreground/80">
        {health.isLoading ? "Connecting…" : ok ? "AI Engine Online" : "Server Disconnected"}
      </span>
    </div>
  );
}

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <button
      onClick={toggle}
      aria-label="Toggle theme"
      className="rounded-xl border border-border/80 bg-card/60 p-2 text-muted-foreground hover:bg-muted hover:text-foreground transition-all duration-200 active:scale-95"
    >
      {theme === "dark" ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-violet-600" />}
    </button>
  );
}

export default function AppLayout() {
  const [open, setOpen] = React.useState(false);
  const location = useLocation();
  React.useEffect(() => setOpen(false), [location.pathname]);
  return (
    <div className="flex min-h-screen bg-background">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 border-r border-border/70 bg-sidebar lg:block">
        <Sidebar />
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-72 border-r border-border bg-sidebar shadow-2xl">
            <button className="absolute right-4 top-5 p-1 text-muted-foreground hover:text-foreground" onClick={() => setOpen(false)} aria-label="Close menu">
              <X className="h-5 w-5" />
            </button>
            <Sidebar onNavigate={() => setOpen(false)} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-border/60 bg-background/80 px-4 backdrop-blur-xl lg:px-8">
          <div className="flex items-center gap-3">
            <button className="rounded-xl border border-border/80 p-2 text-muted-foreground hover:bg-muted lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
              <Menu className="h-4 w-4" />
            </button>
            <div className="lg:hidden">
              <Logo />
            </div>
            <BackendStatus />
          </div>
          <div className="flex items-center gap-2.5">
            <Link
              to="/app/audits/new"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-[0_2px_12px_rgba(139,92,246,0.3)] hover:from-violet-500 hover:to-indigo-500 transition-all duration-200"
            >
              <Gauge className="h-3.5 w-3.5" />
              <span>New Audit</span>
            </Link>
            <ThemeToggle />
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
