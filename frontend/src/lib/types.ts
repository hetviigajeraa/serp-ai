export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
export type Category = "technical" | "on_page" | "content" | "keyword" | "performance" | "structural";
export type AuditStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface ApiEnvelope<T> {
  success: boolean;
  data: T;
  error: { message: string; code: number; details?: { field: string; message: string }[] } | null;
  meta: Record<string, any>;
}

export interface Website { id: number; url: string; name: string; root_host: string; created_at: string }

export interface Audit {
  id: number;
  website: Website;
  status: AuditStatus;
  variant: string;
  stage: string;
  progress: number;
  pages_discovered: number;
  pages_processed: number;
  health_score: number | null;
  total_issues: number;
  severity_counts: Partial<Record<Severity, number>>;
  category_counts: Partial<Record<Category, number>>;
  engine: string | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  config: Record<string, any>;
  summary?: Record<string, any>;
  running?: boolean;
}

export interface AgentDefinition {
  code: string;
  name: string;
  responsibility: string;
  description: string;
  technologies: string[];
  input_schema: Record<string, string>;
  output_schema: Record<string, string>;
  issue_codes: string[];
}

export interface AgentExecution {
  id: number;
  agent_code: string;
  agent_name: string;
  status: string;
  tasks_assigned: number;
  tasks_completed: number;
  findings_count: number;
  duration_ms: number;
  attempts: number;
  error: string | null;
  notes: string[];
  latest_activity: string | null;
  started_at: string | null;
  finished_at: string | null;
  metrics: Record<string, any>;
  definition?: AgentDefinition;
}

export interface Priority {
  score: number; severity: number; impact: number; frequency: number; confidence: number;
  weights: Record<string, number>; contributions: Record<string, number>; reason: string;
}

export interface GuidelineRef { doc: string; title: string; publisher: string; source_url: string; section: string; chunk_id: string; passage: string; similarity: number }
export interface Explanation { references?: GuidelineRef[]; retrieval?: string; summary: string; why: string; evidence_summary: string; priority_reason: string; context?: string; source: string; model?: string }

export interface Issue {
  id: number; audit_id: number; page_id: number | null; key: string; code: string; agent: string; agents: string[];
  category: Category; title: string; severity: Severity; url: string; description: string; confidence: number;
  method: string; status: string; rank: number; priority_score: number | null; frequency_pages: number;
  frequency_pct: number; metric: number | null; created_at: string; updated_at: string;
  evidence?: Record<string, any>; html_element?: string | null; related_urls?: string[]; impact?: number;
  why_it_matters?: string; fix_hint?: string; verification_method?: string; explanation?: Explanation;
  relations?: { key: string; label: string; code: string }[]; priority?: Priority | null;
  recommendations?: Recommendation[]; verifications?: Verification[]; related_issues?: Issue[];
}

export interface Recommendation {
  id: number; audit_id: number; issue_id: number; code: string; url: string; title: string;
  original_state: string | null; proposed_state: string | null; edited_state: string | null;
  proposal_type: string; patch: Record<string, any> | null; reason: string; confidence: number;
  approval_required: boolean; verification_method: string; source: string; ai_rationale: string | null;
  notes: string[]; status: string; execution_status: string; created_at: string; updated_at: string;
  issue?: {
    id: number; title: string; severity: Severity; priority_score: number | null; category: Category; status: string;
    description: string; evidence: Record<string, any>; html_element: string | null; why_it_matters: string;
    explanation: Explanation; confidence: number; method: string; priority_reason: string | null;
  };
  history?: { action: string; previous_value: string | null; new_value: string | null; comment: string | null; actor: string; created_at: string }[];
  changes?: Change[];
}

export interface Change {
  id: number; recommendation_id: number; integration: string; status: string; previous_value: string;
  new_value: string | null; details: Record<string, any>; error: string | null; created_at: string; recommendation_title: string | null;
}

export interface Verification {
  id: number; audit_id: number; issue_id: number; recommendation_id: number | null; status: string;
  previous_status: string | null; previous_evidence: Record<string, any> | null; current_evidence: Record<string, any> | null;
  message: string | null; verified_at: string; issue_title: string | null; url: string | null; code: string | null;
}

export interface Page {
  id: number; audit_id: number; url: string; final_url: string; status_code: number | null; depth: number;
  title: string | null; meta_description: string | null; h1: string[]; word_count: number; internal_links: number;
  external_links: number; images: number; inlinks: number; response_ms: number; is_indexable: boolean;
  fetch_error: string | null; render_note: string | null; issue_count: number; max_priority: number;
  features?: Record<string, any>; keywords?: Record<string, any>; issues?: Issue[];
}

export interface AuditEvent {
  id?: number; audit_id: number; ts?: string; type: string; kind?: string; stage?: string; agent?: string;
  status?: string | number; message?: string; level?: string; url?: string; processed?: number; discovered?: number;
  findings?: number; duration_ms?: number; error?: string; plan?: any[]; [k: string]: any;
}
