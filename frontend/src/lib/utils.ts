import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { Category, Severity } from "./types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const SEVERITIES: Severity[] = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
export const CATEGORIES: Category[] = ["technical", "on_page", "content", "keyword", "performance", "structural"];

export const SEVERITY_COLOR: Record<Severity, string> = {
  CRITICAL: "#EF4444",
  HIGH: "#F97316",
  MEDIUM: "#8B5CF6",
  LOW: "#A1A1AA",
};

export const CATEGORY_LABEL: Record<string, string> = {
  technical: "Technical",
  on_page: "On-page",
  content: "Content",
  keyword: "Keyword",
  performance: "Performance",
  structural: "Structural",
};

export const AGENT_LABEL: Record<string, string> = {
  A1: "Technical SEO",
  A2: "On-Page SEO",
  A3: "Content Analysis",
  A4: "Keyword Intelligence",
  A5: "Performance",
  A6: "Structural SEO",
  A7: "Diagnosis & Recommendation",
};

export const METHOD_LABEL: Record<string, string> = {
  rule: "Rule-based",
  nlp: "NLP-based",
  ai: "AI-assisted",
  measured: "Measured",
};

/** Parse a server timestamp as UTC even when the timezone marker is missing (SQLite drops it). */
export function parseUtc(iso: string): Date {
  return new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(iso) ? iso : `${iso}Z`);
}

export function formatDate(iso?: string | null, withTime = true) {
  if (!iso) return "—";
  const d = parseUtc(iso);
  return d.toLocaleString(undefined, withTime ? { dateStyle: "medium", timeStyle: "short" } : { dateStyle: "medium" });
}

export function timeAgo(iso?: string | null) {
  if (!iso) return "—";
  const s = Math.round((Date.now() - parseUtc(iso).getTime()) / 1000);
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}

export function formatMs(ms?: number | null) {
  if (ms === null || ms === undefined) return "—";
  if (ms < 1000) return `${ms} ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)} s`;
  return `${Math.floor(ms / 60000)}m ${Math.round((ms % 60000) / 1000)}s`;
}

export function shortUrl(url: string, max = 60) {
  try {
    const u = new URL(url);
    const s = `${u.hostname.replace(/^www\./, "")}${u.pathname === "/" ? "" : u.pathname}${u.search}`;
    return s.length > max ? s.slice(0, max - 1) + "…" : s;
  } catch {
    return url.length > max ? url.slice(0, max - 1) + "…" : url;
  }
}

export function pct(v?: number | null, digits = 0) {
  if (v === null || v === undefined) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function healthTone(score?: number | null) {
  if (score === null || score === undefined) return "text-muted-foreground";
  if (score >= 80) return "text-emerald-500";
  if (score >= 50) return "text-primary";
  return "text-orange-500";
}

export function copyText(text: string) {
  return navigator.clipboard?.writeText(text);
}
