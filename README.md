# Foundry

**A personal AI-powered startup discovery and founder-outreach workspace targeting pre-seed to Series C startups.**

Foundry is a single-user personal Agentic AI engineering portfolio project—not a multi-user SaaS product. Upload your **PDF resume** once, review and edit your extracted profile, and Foundry persists your profile, discovers relevant startups from live public sources, researches their products, funding, and hiring signals, identifies founders and publicly available contact details, retrieves grounded evidence via SQLite FTS5 RAG, calculates explainable match scores, and drafts personalized outreach emails for manual review and sending.

---

## 1. What Foundry Does

1. **Extracts & edits candidate intelligence:** Parses skills, experience, education, and projects from a PDF resume (`PyMuPDF` + `LLMProvider`) with grounded evidence validation and inline profile editing (`PUT`/`PATCH /api/candidates/{id}/profile`).
2. **Discovers pre-seed to Series C startups:** Searches real public startup sources (`YC OSS`, `SEC EDGAR Form D`, `TechCrunch`/`EU-Startups`/`GeekWire`/`Inc42` RSS, `Remotive`, `Remote OK`, `Greenhouse`, `Lever`, `Ashby`, and official company websites) or an explicit sample dataset (`DATA_MODE=demo`).
3. **Analyzes company, funding, and hiring signals:** Researches company descriptions, recent funding evidence, and hiring signals with source URLs and timestamps.
4. **Classifies Active vs. Hidden opportunities:**
   - **Active opportunities:** Verified relevant public job openings exist.
   - **Hidden opportunities:** No relevant public opening was found, but credible product/growth/founder evidence supports reaching out. *(Funding alone is never treated as proof of hiring.)*
5. **Identifies founders & public emails:** Records founders and publicly published professional emails with explicit provenance and verification status, keeping generic company contact addresses (`support@`, `hello@`, etc.) strictly separated in `company_contact_email`.
6. **Retrieves evidence with RAG & scores deterministically:** Uses local **SQLite FTS5** lexical retrieval (`evidence_documents_fts`) and reproducible weighted scoring (`fit_v1`, `rank_v2`) to explain why each startup matches your profile.
7. **Drafts personalized outreach (manual send only):** Runs an 8-node **LangGraph** outreach workflow with claim-level evidence grounding, draft editing with optimistic concurrency (`expected_version`), regeneration, clipboard copy, and `draft` → `reviewed` → `approved` → `archived` lifecycle tracking. **Foundry never sends emails automatically.**

---

## 2. Architecture

### Workspace & API Flow

```text
Next.js App Router UI (Overview · My Profile · Discover Startups · Outreach)
  ├── GET  /api/workspace                     (hydrates saved profile, discovery, matches & drafts)
  ├── POST /api/runs                          (validates & stores PDF resume under UPLOAD_DIR)
  ├── POST /api/runs/{run_id}/process         (PyMuPDF + LLMProvider profile extraction)
  ├── PUT  /api/candidates/{id}/profile       (persists manual profile edits)
  ├── GET  /api/sources                       (live public source registry & availability)
  ├── POST /api/discovery                     (startup discovery, research, funding, hiring, founders)
  ├── POST /api/matching-runs                 (SQLite FTS5 RAG + 11-node LangGraph matching)
  └── POST /api/outreach-drafts/generate      (8-node LangGraph evidence-grounded email drafting)
```

### Orchestrated Matching & Outreach Pipelines

```text
PDF Resume → CandidateProfile → Startup Discovery → Company Research / Funding / Hiring / Founders
  → SQLite FTS5 Evidence Retrieval → Deterministic Fit Scoring (fit_v1) + Ranking (rank_v2)
  → Personalized Founder Outreach Drafts (Human Review & Manual Send)
```

---

## 3. Technology Stack

- **Frontend:** Next.js `16.4.6` (App Router), React `19.3.0`, TypeScript `5`, Tailwind CSS `4.3.3`
- **Backend:** Python `>=3.12,<3.14` managed with `uv`, FastAPI, Pydantic v2, `pydantic-settings`
- **Database & Retrieval:** SQLAlchemy `2.x`, SQLite (with `PRAGMA foreign_keys=ON` and `PRAGMA busy_timeout=15000`), Alembic (`20261127_0001` → `20261128_0008`), SQLite FTS5 BM25 local RAG
- **AI & PDF Processing:** LangGraph, LangChain, `google-genai` (`gemini-3.1-flash-lite` default), PyMuPDF

---

## 4. Local Setup (Windows PowerShell)

### Prerequisites

- **Python** `3.12` or `3.13`
- **uv** (`winget install --id=astral-sh.uv -e`)
- **Node.js** `20+` and `npm`

### Backend Setup

```powershell
cd C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend
Copy-Item .env.example .env
uv sync --python 3.12
uv run alembic upgrade head
```

Edit `backend/.env` and set your Gemini API key if using live AI extraction and outreach drafting:

```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=your_actual_key_here
GEMINI_MODEL=gemini-3.1-flash-lite
DATA_MODE=real
```

> **Note:** Keep `backend/.env` private and never commit it. Without a Gemini API key, set `AI_PROVIDER=demo` to use deterministic offline responses.

### Frontend Setup

```powershell
cd C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\frontend
npm install
```

Optional frontend environment override (`frontend/.env.local`, defaults to `http://localhost:8000`):

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

---

## 5. Daily Startup Guide (Windows PowerShell)

Open two PowerShell terminals:

**Terminal 1 — Backend API (`http://127.0.0.1:8000`):**

```powershell
cd C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Frontend UI (`http://localhost:3000`):**

```powershell
cd C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\frontend
npm run dev -- --port 3000
```

Open `http://localhost:3000` in your browser. Returning sessions automatically hydrate your saved profile, latest discovery run, matches, and outreach drafts from `GET /api/workspace` without triggering automatic discovery or Gemini calls on page load.

---

## 6. Environment Variables Reference

All backend settings are defined in `backend/app/core/config.py` and templated in `backend/.env.example`:

| Variable | Default | Purpose |
|---|---|---|
| `APP_NAME` | `Foundry Backend` | Service display name |
| `APP_VERSION` | `0.1.0` | Service version reported by `/api/health` |
| `FOUNDRY_DATA_DIR` | *(unset)* | Optional persistent data directory (e.g., `FOUNDRY_DATA_DIR=/data` on Railway); derives `<FOUNDRY_DATA_DIR>/foundry.db` and `<FOUNDRY_DATA_DIR>/uploads` when `DATABASE_URL`/`UPLOAD_DIR` are not explicitly set |
| `DATABASE_URL` | `sqlite:///./foundry.db` | SQLAlchemy database connection URL |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed frontend origins |
| `MAX_RESUME_SIZE_MB` | `5` | Maximum uploaded PDF size in MB |
| `UPLOAD_DIR` | `./uploads` | Directory where uploaded PDF resumes are stored |
| `AI_PROVIDER` | `demo` | `gemini` for live Gemini API or `demo` for deterministic offline mode |
| `GEMINI_API_KEY` | *(empty)* | Google Gemini API key (server-side only; never exposed to frontend) |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Gemini model ID |
| `LLM_TIMEOUT_SECONDS` | `30.0` | Request timeout for LLM calls |
| `LLM_MAX_RETRIES` | `1` | Bounded retry count for transient LLM failures |
| `DEMO_MODE` | `false` | Legacy demo toggle |
| `DATA_MODE` | `demo` | Discovery data mode (`real`, `demo`, or `test`) |
| `DISCOVERY_PROVIDER` | `demo` | Discovery adapter selection when `DATA_MODE=demo` |
| `COMPANY_RESEARCH_PROVIDER` | `demo` | Company research adapter selection |
| `FUNDING_PROVIDER` | `demo` | Funding signal adapter selection |
| `HIRING_SIGNAL_PROVIDER` | `demo` | Hiring signal adapter selection |
| `FOUNDER_PROVIDER` | `demo` | Founder discovery adapter selection |
| `PROVIDER_TIMEOUT_SECONDS` | `15.0` | Timeout for external public data HTTP requests |
| `PROVIDER_MAX_RETRIES` | `1` | Bounded retry count for external HTTP requests |
| `DEFAULT_FUNDING_WINDOW_DAYS` | `30` | Default recent funding lookback window (`7`, `30`, `90`, `180`) |
| `HTTP_USER_AGENT` | `FoundryResearchAgent/0.1 (research@foundry.local)` | User-Agent header for public HTTP fetching |
| `HTTP_RATE_LIMIT_SECONDS` | `0.25` | Minimum delay between outbound requests per host |
| `RECENTFUNDING_API_KEY` | *(empty)* | Optional RecentFunding API key |
| `CRUNCHBASE_API_KEY` | *(empty)* | Optional Crunchbase API key |
| `MATCHING_SCORING_VERSION` | `fit_v1` | Deterministic fit scoring version |
| `MATCHING_RANKING_VERSION` | `rank_v2` | Deterministic ranking policy version |
| `RETRIEVAL_DEFAULT_LIMIT` | `12` | Maximum evidence chunks retrieved per company |

---

## 7. Database, Storage & Alembic Migrations

- **SQLite Database:** `backend/foundry.db` (relative to `backend/` when `DATABASE_URL=sqlite:///./foundry.db`)
- **Resume Uploads:** `backend/uploads/` (relative to `backend/` when `UPLOAD_DIR=./uploads`)
- **Alembic Migrations:**

```powershell
cd C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend
uv run alembic current
uv run alembic upgrade head
```

---

## 8. Backup and Restoration (Windows PowerShell)

Stop the backend server before backing up or restoring so SQLite is idle, and always back up **all three** items together (`foundry.db`, `uploads/`, and `.env`):

### Backup

```powershell
$backupDir = "C:\Users\deepa\OneDrive\Desktop\foundry_backups\$(Get-Date -Format 'yyyyMMdd_HHmmss')"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
Copy-Item "C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend\foundry.db" "$backupDir\foundry.db"
Copy-Item "C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend\uploads" "$backupDir\uploads" -Recurse
Copy-Item "C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend\.env" "$backupDir\.env"
```

### Restore

```powershell
$backupDir = "C:\Users\deepa\OneDrive\Desktop\foundry_backups\<timestamp>"
Copy-Item "$backupDir\foundry.db" "C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend\foundry.db" -Force
Copy-Item "$backupDir\uploads\*" "C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend\uploads\" -Recurse -Force
Copy-Item "$backupDir\.env" "C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend\.env" -Force
```

---

## 9. Testing Commands

### Backend Tests (PowerShell)

```powershell
cd C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\backend
uv run pytest -v
```

### Frontend Checks (PowerShell)

```powershell
cd C:\Users\deepa\OneDrive\Desktop\foundry_project_docs\Foundry\frontend
npm test
npm run lint
npx tsc --noEmit
npx next build --webpack
```

---

## 10. Private Deployment Readiness

Foundry is designed as a **single-user private workspace** with no built-in login or multi-user authentication. Before hosting outside `localhost`:

- **Next.js Frontend Hosting:** Can be hosted privately (e.g., behind Cloudflare Access, Tailscale, or a private reverse proxy) with `NEXT_PUBLIC_API_BASE_URL` pointing to the HTTPS backend URL.
- **FastAPI Backend Hosting:** Requires a persistent VM or container host with **durable disk storage** (e.g., a Railway Volume mounted at `/data` with `FOUNDRY_DATA_DIR=/data`).
- **Why Ephemeral Storage Is Unsuitable:** Serverless/ephemeral platforms (e.g., Vercel Functions, Cloud Run without persistent volume, ephemeral Heroku dynos) wipe local filesystem state on restart/redeploy, which would destroy `foundry.db` and `uploads/`.
- **SQLite Suitability:** SQLite + SQLite FTS5 is ideal for single-user personal deployment on a persistent single-node disk. If Foundry is later moved to multi-instance or ephemeral backend hosting, replace SQLite with managed PostgreSQL (plus full-text search) and object storage (e.g., S3/GCS) for resume PDFs.
- **HTTPS & Access Protection:** Never expose the FastAPI backend or Next.js UI directly to the public internet without HTTPS and external access control (Tailscale, VPN, Cloudflare Access, or reverse-proxy basic/OIDC auth), as candidate resumes and draft outreach are stored on the backend.
- **Gemini API Access & Backups:** Keep `GEMINI_API_KEY` only in server environment variables, restrict `CORS_ORIGINS` to your exact frontend origin, and schedule automated snapshots of the persistent volume holding `foundry.db` and `uploads/`.

---

## 11. Known Limitations

- **Single-user local architecture:** No built-in multi-user accounts or authentication; relies on localhost binding or external private access control.
- **Public source availability:** Real-world discovery depends on public feeds and job boards; sources marked unavailable/blocked in `GET /api/sources` (e.g., FinSMEs 403, Entrackr 404, LinkedIn/Wellfound/Crunchbase/Dealroom without API keys) are skipped transparently without fabricating data.
- **Scanned PDFs:** Image-only or scanned PDFs without selectable text are flagged for manual review rather than OCR-parsed.
- **Manual outreach sending:** Foundry drafts, versions, and tracks approval status for founder outreach emails, but intentionally does not send emails automatically.

See [`docs/PRD.md`](docs/PRD.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/TASKS.md`](docs/TASKS.md), and [`docs/PROGRESS.md`](docs/PROGRESS.md) for historical design and milestone records.
