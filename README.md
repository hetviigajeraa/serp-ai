# SERP AI

[![checks](https://github.com/hetviigajeraa/serp-ai/actions/workflows/checks.yml/badge.svg)](https://github.com/hetviigajeraa/serp-ai/actions/workflows/checks.yml)

SEO audits that show their evidence. Seven agents inspect a site, explain each finding, and check whether an approved fix worked.

*Research prototype for a paper in preparation: "An Explainable Agentic AI Framework for Automated SEO Auditing and Website Optimization".*

![SERP AI landing page](docs/screenshots/landing.webp)

SERP AI is a multi-agent web application that audits a website for search visibility. It explains every finding with evidence from the crawled pages, proposes fixes that a person must approve, and re-crawls the site to check whether each fix actually took effect.

```mermaid
flowchart LR
  U[URL] --> C[Safe crawler] --> O[Orchestrator<br/>LangGraph]
  O --> A1[Technical] & A2[On-page] & A3[Content] & A4[Keyword] & A5[Performance] & A6[Structural]
  A1 & A2 & A3 & A4 & A5 & A6 --> A7[Explainable diagnosis]
  A7 --> H{Human approval}
  H -->|approved| P[Patch or apply]
  P --> V[Re-crawl and verify]
```

## The problem

Most audit tools return a long list of warnings with a score. They rarely show where a finding came from, why it ranks above another, or whether the fix changed anything.

## What it does

- **Safe crawler.** robots.txt and sitemap support, depth/page limits, rate limiting, cancellation. SSRF protection blocks private, loopback and link-local addresses and re-checks every redirect.
- **Six specialist agents** run in parallel. They are mostly deterministic detectors: TF-IDF/BM25 keyword analysis, near-duplicate detection, a NetworkX link graph with click depth and PageRank, JSON-LD validation, and PageSpeed/Lighthouse metrics when available.
- **Explainable diagnosis (A7).** Findings are de-duplicated and ranked with a transparent priority score, `PS = 0.40·S + 0.30·I + 0.20·F + 0.10·C` (severity, impact, frequency, confidence). Each score comes with its per-factor breakdown and the crawl evidence behind it.
- **Retrieval-grounded explanations.** A small knowledge base of paraphrased search-guidance notes is embedded (MiniLM, or an offline hashing baseline) and stored in pgvector. Relevant passages are attached to each issue as references.
- **Optional LLM layer.** Google Gemini can reword explanations and review content gaps and search intent. Detection and scoring never depend on it, and it is off without an API key.
- **Human-in-the-loop optimisation.** Approve, reject or edit recommendations. Download a patch bundle (diff, patched HTML, JSON-LD), or apply it to an owner-configured local static site with automatic backup and rollback.
- **Closed-loop verification.** Re-crawls the affected pages, re-runs the owning agent and reports *resolved / partially resolved / unresolved*.
- **Research tooling.** Ablation variants (full, no explainability, no keyword/content, no orchestration, rule-based only, LLM-only baseline) and metrics: precision/recall/F1, NDCG@K, cost and time.
- **Reports** in PDF and CSV, plus a live progress monitor using Server-Sent Events.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, HTTPX, BeautifulSoup + lxml, NetworkX, LangGraph, google-genai, ReportLab |
| Data | PostgreSQL 16 (+ pgvector for the knowledge base); SQLite in tests |
| Frontend | React 18, Vite 5, TypeScript, Tailwind CSS, TanStack Query, React Hook Form + Zod, Recharts, Framer Motion |
| Testing | pytest (in-memory fake website, no network), Vitest |
| Ops | Docker Compose (Postgres + API + nginx-served frontend) |

## Getting started

```bash
# Database
docker compose -f docker-compose.db.yml up -d

# Backend
cd backend
python -m venv .venv && .venv/Scripts/activate      # or source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload                         # http://127.0.0.1:8000/docs

# Frontend (second terminal)
cd frontend && npm install && npm run dev             # http://localhost:5173
```

Or run the whole stack with `docker compose up`. Windows helper scripts are in `scripts/`. Detailed setup notes are in [`docs/SETUP.md`](docs/SETUP.md).

**Optional keys** (`backend/.env`): `GEMINI_API_KEY` (LLM explanations), `PAGESPEED_API_KEY` (Lighthouse/CrUX data). Without them, the app uses deterministic explanations and marks performance data as unavailable.

## Tests

```bash
cd backend && pip install -r requirements-dev.txt && pytest          # crawler, SSRF guard, agents, scoring, pipeline, verification, reports, API
cd frontend && npm test
```

## Scope and limitations

This is a **research prototype**. It does **not** claim to improve rankings or traffic.
- Severity, impact and the priority score are transparent heuristics, not Google metrics.
- Keyword analysis is estimated from on-page text. There is no search-volume or ranking data.
- Pages are analysed from server HTML; JavaScript rendering is not implemented.
- The only built-in "apply" integration is a local static-site folder. There is no CMS integration.
- The evaluation framework is included, but evaluation results are not part of this repository.

## Author

**Hetvi Gajera** · [Portfolio](https://hetvi-gajera.vercel.app/) · [LinkedIn](https://www.linkedin.com/in/hetvi-gajera-687953258/) · [GitHub](https://github.com/hetviigajeraa)

## License

**All rights reserved.** © 2026 Hetvi Gajera.
This repository is public for portfolio and academic review only. No license is granted to use, copy, modify or distribute the code until the associated research paper is published.
