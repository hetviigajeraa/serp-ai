# SERP AI

**Discover. Diagnose. Optimize.**

SERP AI is an explainable, autonomous, multi-agent AI platform that audits websites for search visibility, explains every
finding with evidence from your own pages, proposes corrections that you approve, and verifies fixes by re-crawling.

```
User input → Crawler → Agent Orchestrator (LangGraph)
           → A1 Technical · A2 On-Page · A3 Content · A4 Keyword · A5 Performance · A6 Structural   (parallel)
           → A7 Explainable Diagnosis & Recommendation
           → Recommendations → Human approval → Optimization (patch / authorized integration) → Verification (re-crawl)
```

---

## 1. Project structure

```
serp-ai/
├── backend/                     FastAPI + SQLAlchemy + LangGraph
│   ├── app/
│   │   ├── agents/              A1–A7 (one module per agent)
│   │   ├── analysis/            NLP: tokenization, TF-IDF, BM25, similarity, intent
│   │   ├── api/                 REST + SSE routes (audits.py, issues.py, system.py)
│   │   ├── core/                config, URL normalization + SSRF protection
│   │   ├── crawler/             safe fetcher, HTML parser, robots.txt, sitemaps, crawler
│   │   ├── database/            engine / sessions
│   │   ├── diagnosis/           issue catalog, priority scoring, dedup + relations
│   │   ├── evaluation/          research metrics + experiment runner
│   │   ├── models/              SQLAlchemy ORM models
│   │   ├── optimization/        HTML patcher, authorized integrations
│   │   ├── orchestrator/        LangGraph graph, event bus (real-time progress)
│   │   ├── recommendations/     evidence-grounded recommendation engine
│   │   ├── reporting/           PDF (ReportLab) + CSV exports
│   │   ├── schemas/             request schemas + serializers
│   │   ├── services/            audit lifecycle, Gemini, PageSpeed, settings, optimization
│   │   ├── verification/        closed-loop verification engine
│   │   └── main.py              FastAPI app
│   ├── migrations/              Alembic
│   ├── tests/                   pytest suite (fake in-memory website, no network)
│   ├── requirements.txt         requirements-optional.txt (sentence-transformers, playwright)
│   └── .env.example
├── frontend/                    React + Vite + TypeScript + Tailwind
│   └── src/
│       ├── pages/               Landing, Dashboard, NewAudit, AuditHistory, LiveMonitor, AuditResults,
│       │                        IssueExplorer, Recommendations, Observatory, PageExplorer, Optimization,
│       │                        Verification, Reports, Evaluation, Settings
│       ├── components/          ui/ (shadcn-style primitives), charts/, layout/, AgentFlow, IssueDetail
│       ├── hooks/               theme, current audit, SSE live events
│       └── lib/                 typed API client, types, utils
├── scripts/                     Windows PowerShell + .bat helpers
├── docker-compose.yml           full stack (Postgres + backend + frontend)
└── docker-compose.db.yml        PostgreSQL only (for local development)
```

## 2. Features

| Area | What is implemented |
|---|---|
| Crawler | HTTP/HTTPS, URL normalization, internal link discovery, sitemap discovery + parsing (index, gzip), robots.txt (respected by default), metadata/headings/links/images/canonical/robots/JSON-LD extraction, status + redirect tracking, depth + page limits, include/exclude regex, retries, timeouts, rate limiting, cancellation, response-size limit, duplicate-URL keys, link checking |
| SSRF protection | blocks localhost, private/reserved/link-local/CGNAT/IPv4-mapped addresses, validates DNS, re-validates every redirect hop, rejects credentials and non-HTTP schemes, caps response size, detects redirect loops |
| A1 Technical | 4xx/5xx, broken internal/external links, redirect chains + loops, robots.txt, sitemap presence + URL validity, canonical (missing/multiple/broken), noindex, noindex-in-sitemap, duplicate URL variants, HTTPS + HTTP→HTTPS redirect, mixed content, viewport, lang |
| A2 On-page | missing/duplicate/short/long titles, multiple titles, meta descriptions (missing/duplicate/length), H1 missing/multiple, heading skips, image alt, internal links, title–content relevance (NLP overlap, optionally reviewed by Gemini), Open Graph |
| A3 Content | thin content, exact duplicates (fingerprint), near-duplicates (sentence-transformers embeddings if installed, otherwise TF-IDF cosine + shingles), keyword stuffing, structure, freshness (declared dates only), AI-assisted content gaps + intent alignment (labeled) |
| A4 Keyword | TF-IDF primary/secondary/semantic keywords, BM25, rule-based intent, topic clustering, cannibalization candidates, related-keyword opportunities — all labeled *estimated from on-page text*; no volumes/rankings |
| A5 Performance | PageSpeed Insights API or Lighthouse CLI: performance score, LCP, CLS, INP (field data), opportunities, render-blocking; measured image sizes; explicit *unavailable* status otherwise |
| A6 Structural | NetworkX link graph, click depth, PageRank, orphan candidates, low inlinks, URL structure, JSON-LD validation (schema.org required properties) |
| A7 Diagnosis | aggregation, deduplication, relation rules, priority scoring, deterministic + Gemini explanations, recommendations with approval requirement |
| Priority | `PS = 0.40·S + 0.30·I + 0.20·F + 0.10·C`, all factors 0–100, weights configurable (validated to sum to 1), per-factor contributions and textual reason |
| Workflow | approve / reject / edit / regenerate, approval history, downloadable patch bundle (instructions, diff, patched HTML, JSON-LD), optional *authorized* local static-site integration with backups + rollback |
| Verification | re-crawl affected page(s), re-run the owning agent's detector, compare → resolved / partially resolved / unresolved / verification failed |
| Reports | branded PDF; CSV issue / category / priority / recommendation / verification reports |
| Research | datasets + expert annotations, rule-based vs LLM-only vs full framework, ablations, precision/recall/F1/macro-F1/confusion matrix/NDCG@K/P@K, evidence alignment, explanation completeness, task completion, time, tokens, cost — empty until you run experiments |
| UI | black/white/purple design system, dark (default) + light themes, live SSE monitor, Agent Observatory with live architecture diagram, all data from the API |

## 3. Technology stack

Backend: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL (psycopg 3), HTTPX, BeautifulSoup + lxml,
NetworkX, LangGraph, google-genai (Gemini), ReportLab. Optional: sentence-transformers, Playwright.

Frontend: React 18, Vite 5, TypeScript, Tailwind CSS, shadcn-style components (owned in `src/components/ui`),
Framer Motion, Lucide, Recharts, React Router, TanStack Query, React Hook Form, Zod. Font: Inter.

## 4. API keys (all optional)

| Key | Used for | Without it |
|---|---|---|
| `GEMINI_API_KEY` | contextual explanations, content gap/intent review, title/description copy, LLM-only baseline | deterministic explanations (labeled), AI-only checks skipped |
| `PAGESPEED_API_KEY` | Lighthouse lab data + CrUX field data (INP) | uses local `lighthouse` CLI if installed; otherwise metrics shown as *unavailable* |

Get a Gemini key at https://aistudio.google.com/apikey and a PageSpeed key in Google Cloud Console (enable "PageSpeed
Insights API"). Keys can go in `backend/.env` or be saved on the **Settings** page (stored server-side, never returned to
the browser).

## 5. Database setup

**Option S - Supabase (recommended if you are new to databases).** Create a Supabase project, enable the `vector` extension and
run `backend/sql/001_knowledge_base.sql` to create the knowledge-base tables, the pgvector search function and row level security.
1. Supabase dashboard > *Project Settings > Database*: set or reset the **database password** and copy it.
2. Click **Connect** > **Session pooler** and copy the connection string.
3. In `backend\.env` set `DATABASE_URL=postgresql+psycopg://...` (same string, scheme changed to `postgresql+psycopg://`, password filled in).
4. Start the backend. It creates the application tables itself and enables row level security on all of them.
5. Open **Knowledge Base** in the app and press **Ingest knowledge base** (or run `scripts\ingest-knowledge.ps1`).

**Option A — Docker (easiest):** `docker compose -f docker-compose.db.yml up -d` starts PostgreSQL 16 with user/password/db
`serpai`. This matches the default `DATABASE_URL`.

**Option B — native PostgreSQL for Windows:** install from https://www.postgresql.org/download/windows/, then in *SQL Shell (psql)*:

```sql
CREATE USER serpai WITH PASSWORD 'serpai';
CREATE DATABASE serpai OWNER serpai;
```

Tables are created by `alembic upgrade head` (run automatically by `scripts\start-backend.ps1`).

## 6. Exact Windows commands (PowerShell, from the project folder)

```powershell
# one-time setup: venv, pip install, npm install, .env files, Postgres via Docker if available
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1

# start backend + frontend in two windows
powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1
```

Then open **http://localhost:5173** (API docs: http://127.0.0.1:8000/docs).

Manual equivalent:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# second terminal
cd frontend
npm install
npm run dev
```

You can also double-click `scripts\setup.bat`, then `scripts\start-dev.bat`.

## 7. Running in Antigravity IDE

1. **File → Open Folder** and choose this project folder.
2. Open a terminal (**Terminal → New Terminal**, PowerShell) and run `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`.
3. Open two terminals: run `scripts\start-backend.ps1` in one and `scripts\start-frontend.ps1` in the other (or run `scripts\start-dev.ps1`).
4. Select the interpreter `backend\.venv\Scripts\python.exe` for Python tooling/debugging.
5. Browse to http://localhost:5173.

## 8. Tests

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run-tests.ps1
```

This runs `pytest` (backend), `npm run typecheck`, `npm test` (Vitest) and `npm run build`.

The backend suite uses an in-memory fake website, so it needs no network: URL/SSRF validation, crawler (robots, sitemap,
redirects, limits, cancellation), A1/A2/A4/A6 detection, priority formula, deduplication, the full orchestrated pipeline,
ablation variants, recommendations, patching, verification (resolved / unresolved / partial), PDF/CSV, metrics and the
Gemini service (stubbed client). `tests/test_api.py` exercises the REST API, SQLite persistence, SSE replay, approval →
patch → verification and report endpoints with FastAPI's TestClient.

## 9. Optimization integration (optional)

SERP AI never changes a live website on its own. By default, approved corrections are downloaded as a ZIP (instructions,
unified diff, patched HTML, JSON-LD). If you own a static site, set in `backend/.env`:

```
LOCAL_SITE_ROOT=C:\path\to\your\site\public
LOCAL_SITE_BASE_URL=https://www.your-site.com
```

The **Apply** button then edits the matching HTML file after approval, keeps a `.serpai-<timestamp>.bak` backup and
supports rollback. Deploy the folder, then use **Verification** to re-crawl.

## 9b. Knowledge base (retrieval-grounded explanations)
`backend/knowledge/sources/*.md` holds 15 short **paraphrased** notes of public search-engine guidance (each with its source URL; verify
them before citing in the paper). They are chunked (54 chunks), embedded (384-d) and stored in pgvector. Agent 7 retrieves the passages
mapped to each diagnosed issue type and attaches them to the explanation as references; Gemini may use them as background.
Retrieval never changes detection, severity or scoring. If the database is unavailable it falls back to an in-memory index.
- `python -m app.knowledge.cli ingest | eval [--db] | search "query"`
- Embedder: MiniLM (`pip install sentence-transformers`, ~90 MB download) is the research embedder; without it a deterministic
  hashing baseline is used and labelled "Offline baseline" everywhere. Only report results measured with MiniLM.
- `knowledge/eval/queries.json` has 21 hand-labelled queries (recall@k, MRR). On the offline baseline the in-memory run measured
  recall@5 = 1.00 and MRR = 0.95 - a sanity check on a tiny set, not a research result.

## 10. Known limitations

- JavaScript-rendered pages are analyzed from server HTML; pages that look client-rendered are flagged with a note.
  Playwright rendering is not wired into the crawler yet (`ENABLE_PLAYWRIGHT` is reserved).
- DNS is validated before each request and each redirect, but the HTTP client resolves the hostname again, so a DNS
  rebinding race is theoretically possible. Use a network egress firewall for hardened deployments.
- Severity levels, impact values and the health score are SERP AI's internal heuristics, not Google metrics.
- Keywords are estimated from on-page text; there is no search volume or ranking data.
- SHAP is not used: there is no trained ML model in the scoring path, and SHAP values are never fabricated.
- Recommendation relevance in the evaluation module requires expert ratings and is not auto-computed.
- Audits run as in-process background tasks; an audit interrupted by a server restart is marked failed.
- The only built-in apply integration is a local static-site folder; CMS integrations (WordPress, Shopify, …) are not included.
- The initial Alembic migration creates the baseline schema from the ORM models; generate later migrations with
  `alembic revision --autogenerate`.
