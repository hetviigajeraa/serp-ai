import type { AgentDefinition, AgentExecution, ApiEnvelope, Audit, Change, Issue, Page, Recommendation, Verification, Website } from "./types";

export const API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "";

export class ApiError extends Error {
  status: number;
  details?: { field: string; message: string }[];
  constructor(message: string, status: number, details?: { field: string; message: string }[]) {
    super(message);
    this.status = status;
    this.details = details;
  }
}

type Params = Record<string, string | number | boolean | undefined | null | (string | number)[]>;

function qs(params?: Params): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => sp.append(k, String(x)));
    else sp.append(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

async function request<T>(method: string, path: string, body?: unknown, params?: Params): Promise<{ data: T; meta: Record<string, any> }> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}${qs(params)}`, {
      method,
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Cannot reach the SERP AI backend. Is it running on port 8000?", 0);
  }
  let payload: ApiEnvelope<T> | null = null;
  try {
    payload = await res.json();
  } catch {
    /* non-JSON */
  }
  if (!res.ok || !payload || payload.success === false) {
    const err = payload?.error;
    throw new ApiError(err?.message || `Request failed (${res.status})`, res.status, err?.details);
  }
  return { data: payload.data, meta: payload.meta || {} };
}

const get = <T>(p: string, params?: Params) => request<T>("GET", p, undefined, params);
const post = <T>(p: string, body?: unknown) => request<T>("POST", p, body ?? {});
const put = <T>(p: string, body?: unknown) => request<T>("PUT", p, body);
const patch = <T>(p: string, body?: unknown) => request<T>("PATCH", p, body);
const del = <T>(p: string) => request<T>("DELETE", p);

export interface AuditPayload {
  url: string; name?: string; max_pages: number; max_depth: number; include_patterns: string[]; exclude_patterns: string[];
  respect_robots: boolean; analyze_content: boolean; run_performance: boolean; ai_enabled: boolean; variant?: string;
}

export const api = {
  health: () => get<any>("/api/health"),
  dashboard: () => get<any>("/api/dashboard"),
  websites: () => get<(Website & { audit_count: number; last_audit: Audit | null })[]>("/api/websites"),
  deleteWebsite: (id: number) => del<any>(`/api/websites/${id}`),

  createAudit: (p: AuditPayload) => post<Audit>("/api/audits", p),
  audits: (params?: Params) => get<Audit[]>("/api/audits", params),
  audit: (id: number) => get<Audit>(`/api/audits/${id}`),
  cancelAudit: (id: number) => post<any>(`/api/audits/${id}/cancel`),
  deleteAudit: (id: number) => del<any>(`/api/audits/${id}`),
  auditSummary: (id: number) => get<any>(`/api/audits/${id}/summary`),
  auditAgents: (id: number) => get<AgentExecution[]>(`/api/audits/${id}/agents`),
  auditLogs: (id: number, params?: Params) => get<any[]>(`/api/audits/${id}/logs`, params),

  pages: (auditId: number, params?: Params) => get<Page[]>(`/api/audits/${auditId}/pages`, params),
  page: (id: number) => get<Page>(`/api/pages/${id}`),

  issues: (params: Params) => get<Issue[]>("/api/issues", params),
  issue: (id: number) => get<Issue>(`/api/issues/${id}`),
  updateIssue: (id: number, status: string) => patch<Issue>(`/api/issues/${id}`, { status }),
  verifyIssue: (id: number) => post<Verification>(`/api/issues/${id}/verify`),
  verifyApproved: (auditId: number) => post<Verification[]>(`/api/audits/${auditId}/verify`),
  verifications: (auditId: number) => get<Verification[]>("/api/verifications", { audit_id: auditId }),

  recommendations: (params: Params) => get<Recommendation[]>("/api/recommendations", params),
  recommendation: (id: number) => get<Recommendation>(`/api/recommendations/${id}`),
  approve: (id: number, comment?: string) => post<Recommendation>(`/api/recommendations/${id}/approve`, { comment }),
  reject: (id: number, comment?: string) => post<Recommendation>(`/api/recommendations/${id}/reject`, { comment }),
  editRecommendation: (id: number, proposed_state: string, patch_value?: string | null) =>
    put<Recommendation>(`/api/recommendations/${id}`, { proposed_state, patch_value }),
  regenerate: (id: number) => post<Recommendation>(`/api/recommendations/${id}/regenerate`),
  apply: (id: number) => post<Change>(`/api/recommendations/${id}/apply`),
  rollback: (changeId: number) => post<Change>(`/api/changes/${changeId}/rollback`),
  optimizations: (auditId: number) => get<{ recommendations: Recommendation[]; changes: Change[]; integration: any }>("/api/optimizations", { audit_id: auditId }),

  agents: () => get<AgentDefinition[]>("/api/agents"),
  agentsActivity: (auditId?: number) => get<any>("/api/agents/activity", { audit_id: auditId }),
  issueCatalog: () => get<any[]>("/api/catalog/issues"),

  settings: () => get<any>("/api/settings"),
  updateSettings: (values: Record<string, any>) => put<any>("/api/settings", { values }),
  testGemini: () => post<any>("/api/settings/test-gemini"),

  overview: (id: number) => get<any>(`/api/audits/${id}/overview`),
  knowledgeStatus: () => get<any>("/api/knowledge/status"),
  knowledgeIngest: () => post<any>("/api/knowledge/ingest"),
  knowledgeSearch: (q: string, k = 5) => get<any>("/api/knowledge/search", { q, k }),
  knowledgeEvaluate: (body: { k: number; use_database: boolean; embedder?: string }) => post<any>("/api/knowledge/evaluate", body),
  evalVariants: () => get<any>("/api/evaluation/variants"),
  datasets: () => get<any[]>("/api/evaluation/datasets"),
  createDataset: (name: string, description?: string) => post<any>("/api/evaluation/datasets", { name, description }),
  deleteDataset: (id: number) => del<any>(`/api/evaluation/datasets/${id}`),
  addItem: (datasetId: number, url: string, max_pages: number) => post<any>(`/api/evaluation/datasets/${datasetId}/items`, { url, max_pages }),
  deleteItem: (id: number) => del<any>(`/api/evaluation/items/${id}`),
  addAnnotation: (itemId: number, body: { code: string; page_url: string; relevance: number; annotator?: string }) =>
    post<any>(`/api/evaluation/items/${itemId}/annotations`, body),
  deleteAnnotation: (id: number) => del<any>(`/api/evaluation/annotations/${id}`),
  evalRuns: () => get<any[]>("/api/evaluation/runs"),
  createEvalRun: (dataset_id: number, variants: string[]) => post<any>("/api/evaluation/runs", { dataset_id, variants }),
  optimizationImpact: () => get<any>("/api/evaluation/optimization-impact"),
};

export const downloadUrl = {
  pdf: (auditId: number) => `${API_BASE}/api/reports/${auditId}/pdf`,
  csv: (auditId: number, type: string) => `${API_BASE}/api/reports/${auditId}/csv?type=${type}`,
  patch: (recId: number) => `${API_BASE}/api/recommendations/${recId}/patch`,
  events: (auditId: number) => `${API_BASE}/api/audits/${auditId}/events`,
};
