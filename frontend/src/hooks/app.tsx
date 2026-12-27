import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, downloadUrl } from "@/lib/api";
import type { AuditEvent } from "@/lib/types";

/* ---------- Theme ---------- */
type Theme = "dark" | "light";
const ThemeCtx = React.createContext<{ theme: Theme; setTheme: (t: Theme) => void; toggle: () => void }>({ theme: "dark", setTheme: () => {}, toggle: () => {} });

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = React.useState<Theme>(() => {
    try {
      return (localStorage.getItem("serpai.theme") as Theme) || "dark";
    } catch {
      return "dark";
    }
  });
  React.useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    try {
      localStorage.setItem("serpai.theme", theme);
    } catch {
      /* ignore */
    }
  }, [theme]);
  const setTheme = React.useCallback((t: Theme) => setThemeState(t), []);
  const toggle = React.useCallback(() => setThemeState((t) => (t === "dark" ? "light" : "dark")), []);
  return <ThemeCtx.Provider value={{ theme, setTheme, toggle }}>{children}</ThemeCtx.Provider>;
}
export const useTheme = () => React.useContext(ThemeCtx);

/* ---------- Current audit (selected in sidebar) ---------- */
const AuditCtx = React.createContext<{ auditId: number | null; setAuditId: (id: number | null) => void }>({ auditId: null, setAuditId: () => {} });

export function CurrentAuditProvider({ children }: { children: React.ReactNode }) {
  const [auditId, setState] = React.useState<number | null>(() => {
    try {
      const v = localStorage.getItem("serpai.currentAudit");
      return v ? Number(v) : null;
    } catch {
      return null;
    }
  });
  const setAuditId = React.useCallback((id: number | null) => {
    setState(id);
    try {
      if (id) localStorage.setItem("serpai.currentAudit", String(id));
      else localStorage.removeItem("serpai.currentAudit");
    } catch {
      /* ignore */
    }
  }, []);
  return <AuditCtx.Provider value={{ auditId, setAuditId }}>{children}</AuditCtx.Provider>;
}
export const useCurrentAudit = () => React.useContext(AuditCtx);

/** Registers the audit from the route as the current audit and returns its query. */
export function useAuditRoute(id: number) {
  const { setAuditId } = useCurrentAudit();
  React.useEffect(() => {
    if (id) setAuditId(id);
  }, [id, setAuditId]);
  return useQuery({
    queryKey: ["audit", id],
    queryFn: () => api.audit(id).then((r) => r.data),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data && ["queued", "running"].includes(q.state.data.status) ? 3000 : false),
  });
}

/* ---------- Live audit events (Server-Sent Events) ---------- */
export function useAuditEvents(auditId: number, enabled = true) {
  const [events, setEvents] = React.useState<AuditEvent[]>([]);
  const [connected, setConnected] = React.useState(false);
  const [ended, setEnded] = React.useState(false);
  const qc = useQueryClient();

  React.useEffect(() => {
    if (!enabled || !auditId) return;
    setEvents([]);
    setEnded(false);
    const es = new EventSource(downloadUrl.events(auditId));
    const seen = new Set<number>();
    const push = (e: MessageEvent) => {
      try {
        const data = JSON.parse(e.data) as AuditEvent;
        if (data.id && seen.has(data.id)) return;
        if (data.id) seen.add(data.id);
        setEvents((prev) => (prev.length > 1500 ? [...prev.slice(-1200), data] : [...prev, data]));
        if (data.type === "agent" || data.type === "stage") {
          qc.invalidateQueries({ queryKey: ["audit-agents", auditId] });
        }
        if (["audit_completed", "audit_failed", "audit_cancelled"].includes(data.type)) {
          qc.invalidateQueries({ queryKey: ["audit", auditId] });
          qc.invalidateQueries({ queryKey: ["audit-agents", auditId] });
          qc.invalidateQueries({ queryKey: ["dashboard"] });
        }
      } catch {
        /* ignore malformed */
      }
    };
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);
    ["stage", "crawl", "agent", "agent_log", "audit_completed", "audit_failed", "audit_cancelled"].forEach((t) => es.addEventListener(t, push as EventListener));
    es.addEventListener("end", () => {
      setEnded(true);
      es.close();
      qc.invalidateQueries({ queryKey: ["audit", auditId] });
    });
    return () => es.close();
  }, [auditId, enabled, qc]);

  return { events, connected, ended };
}

export function useInterval(callback: () => void, ms: number | null) {
  const saved = React.useRef(callback);
  React.useEffect(() => {
    saved.current = callback;
  }, [callback]);
  React.useEffect(() => {
    if (ms === null) return;
    const id = setInterval(() => saved.current(), ms);
    return () => clearInterval(id);
  }, [ms]);
}
