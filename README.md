# FlowForge – Business Automation Platform

FlowForge lets teams describe a business process as a visual workflow graph —
triggers, actions, conditions, approvals, ETL and document processing — then
validate it, version it, execute it, and track every task, notification and
approval it produces.

**Stack:** React 19 + Vite (SPA) · FastAPI (modular monolith) · PostgreSQL /
SQLite · Streamlit analyst UI · Celery + Redis (optional async execution) ·
pure-Python automation modules (documents, invoices, ETL, rules, concurrency).

| Document | What is inside |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | System diagrams, engine design, data model, auth + execution flows |
| [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) | Every endpoint (59 routes) with payloads |
| [docs/TESTING.md](docs/TESTING.md) | Test suites, E2E smoke, CI |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Docker Compose, production hardening |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Tables, columns, indexes, migrations |
| [docs/PYTHON_ENGINE.md](docs/PYTHON_ENGINE.md), [docs/STREAMLIT.md](docs/STREAMLIT.md), [docs/CLI.md](docs/CLI.md) | Python-first surfaces |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | Current completion state and verification numbers |

## Quick start (development)

Prerequisites: Python 3.11+, Node.js 20+.

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # defaults work with SQLite-free dev? see note
python -m uvicorn app.main:app --reload
```

- API: http://localhost:8000 · Swagger: http://localhost:8000/docs · Health: http://localhost:8000/health
- By default the API uses the `DATABASE_URL` from `backend/.env`. With Docker
  Compose running (next section) that is PostgreSQL; for a zero-dependency
  dev server set `DATABASE_URL=sqlite:///runtime/flowforge.db`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend: http://localhost:5173 — the Vite dev server proxies `/api` and
`/health` to `http://127.0.0.1:8000`, so no CORS setup is needed. To point the
SPA at another API host set `VITE_API_URL` (see `frontend/.env.example`).

### 3. PostgreSQL + Redis (optional, Docker)

```bash
docker compose up -d          # db, redis, mailpit (or the full stack)
docker compose ps
```

Local PostgreSQL credentials live in `docker-compose.yml` (flowforge /
flowforge_dev / port 5432). If you already created the Docker volume with
different credentials, changing Compose values will not update the existing
database user — update the PostgreSQL role password or recreate the volume.

### 4. Streamlit analyst UI

```bash
cd backend
source .venv/bin/activate
streamlit run streamlit_app.py
```

Ten pages: Overview, Workflows, Graph Builder (visual node/edge editor),
Executions, Documents, Invoice Automation, ETL Pipelines, Tasks and
Approvals, Analytics, AI Assistant.

### 5. Run the tests

```bash
cd backend && python -m pytest tests -q && python scripts/e2e_smoke.py
cd ../frontend && npm test && npm run build
```

See [docs/TESTING.md](docs/TESTING.md) for the full matrix.

## What is implemented

- **Auth & organizations** — register (with invitation redemption), login,
  rotating refresh tokens in HttpOnly cookies, password reset, role guard
  (admin/manager/employee), departments.
- **Workflow platform** — CRUD, graph validation (cycles, edges, config),
  immutable published versions, manual execution with idempotency keys,
  duplicate/archive, per-node audit records.
- **Execution engine** — async, timeout-guarded, topological; branch routing
  (`if_else`, `business_rule`), approvals pause/resume, declarative side
  effects persisted as Tasks and Notifications; optional Celery backend
  (`EXECUTION_BACKEND=celery`).
- **Operations** — tasks (assigned/all scopes), approval decisions
  (row-locked), notifications (read/unread), analytics overview.
- **Python automation** — document text extraction (pdf/xlsx/csv/json, sha256,
  size cap), invoice field extraction, `${}`-expression rule evaluation, ETL
  extract→clean→export, async/thread/process concurrency helpers.
- **Frontend SPA** — auth screen (login/register/forgot/reset), workspace
  dashboard with stats/filters/search, session restore, single-flight token
  refresh.
- **Streamlit app** — visual graph builder with templates, live validation and
  publish/execute; document, invoice and ETL consoles.

Full endpoint inventory: [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md).

## Authentication notes

- Access tokens live in browser memory (15 min); refresh tokens are HttpOnly
  cookies with rotation and reuse detection (14 days).
- Login errors are generic; reset/invitation tokens are stored hashed and are
  single-use; resetting a password revokes refresh tokens.
- On HTTPS deployments set `REFRESH_COOKIE_SECURE=true`, restrict
  `CORS_ORIGINS` to trusted origins, and use a unique `JWT_SECRET_KEY`.

### Local password-reset email

Docker Compose wires Mailpit to the backend automatically. For a bare uvicorn
dev server start Mailpit (`docker compose up -d mailpit`) and add to
`backend/.env`:

```dotenv
SMTP_HOST=localhost
SMTP_PORT=1025
SMTP_SENDER=no-reply@flowforge.local
FRONTEND_URL=http://localhost:5173
```

Open http://localhost:8025 for the inbox. Reset links are valid one hour,
single-use, and revoking refresh tokens on reset. Without SMTP configured the
API clearly reports email as unavailable.

## Docker Compose (full stack)

```bash
docker compose up -d --build
```

Services: `db` (postgres), `redis`, `backend`, `worker` + `beat` (Celery),
`frontend` (nginx-served SPA), `mailpit` (SMTP sink), `streamlit`.

## Notes

- Use Alembic for schema changes: `cd backend && alembic upgrade head`.
  Never reset or recreate the existing `flowforge_postgres` volume.
- Demo material: `demo/workflows/employee_onboarding.json` and
  `demo/data/employees.csv` feed the Streamlit Graph Builder and ETL demos.
