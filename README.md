<div align="center">

# ⚙️ FlowForge — Business Automation Platform

**Design, version and execute business-process workflows — with approvals, durable tasks, notifications and full audit trails.**

![CI](https://github.com/kunigirikavya-kk/flowforge-phase1/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)
![React](https://img.shields.io/badge/frontend-React%2019-61dafb)
![Tests](https://img.shields.io/badge/tests-80%20backend%20·%2017%20frontend-brightgreen)
![E2E](https://img.shields.io/badge/e2e%20smoke-20%2F20%20stages-success)

[Quick start](#-quick-start) · [Architecture](#-architecture) · [How a workflow runs](#-how-a-workflow-runs) · [API](docs/API_DOCUMENTATION.md) · [Testing](docs/TESTING.md) · [Deployment](docs/DEPLOYMENT.md)

</div>

---

## 🧭 What is FlowForge?

FlowForge turns a company's repetitive manual processes into **automated, trackable workflows**. A user describes a business process as a directed graph of nodes — trigger → actions → conditions → approvals → terminal — then the platform **validates** it, **freezes** it as an immutable version, **executes** it, and records every step with **durable side effects** (real Task and Notification rows), per-node audit records and human-in-the-loop approvals.

The bundled example — *Employee Onboarding*:

```
Manual trigger ──► Create onboarding task ──► Notify HR ──► Manager approval ──► Success
                        │ (writes a Task row)  │ (writes a        │ (execution PAUSES
                        │                      │  Notification)   │  until approved)
```

Three surfaces, one API:

| Surface | Port | Audience |
|---|---|---|
| 🖥️ **React SPA** | `5173` | Team workspace — auth, workflow CRUD, stats, filters |
| 🐍 **Streamlit console** | `8501` | Analysts — visual Graph Builder, documents, invoices, ETL |
| 🔌 **FastAPI REST** | `8000/docs` | Everything else — 59 endpoints, CLI, integrations |

---

## 🏗️ Architecture

FlowForge is a **modular monolith**: one FastAPI service owns the HTTP API, the execution engine and the worker entrypoint. Module boundaries are strict — the engine never touches HTTP or the ORM — so the execution backend can be switched from in-request to Celery with one environment variable.

```mermaid
flowchart LR
    subgraph clients["Clients"]
        UI["🖥️ React SPA<br/>:5173"]
        ST["🐍 Streamlit console<br/>:8501"]
        CLI["⌨️ Python CLI<br/>app.cli"]
        SW["📚 Swagger UI<br/>:8000/docs"]
    end

    subgraph backend["FlowForge backend — FastAPI (modular monolith)"]
        API["HTTP layer<br/>59 REST endpoints · JWT auth · role guards · rate limits"]
        ENG["⚙️ Execution engine<br/>graph · validator · executor · plugin registry"]
        MOD["🧰 Python modules<br/>documents · invoices · etl · rules · concurrency"]
        PERSIST["💾 run_persisted_execution<br/>single shared persistence path<br/>(execution + nodes + effects)"]
    end

    subgraph infra["Infrastructure"]
        PG[("PostgreSQL<br/>17 tables")]
        SQ[("SQLite<br/>dev · tests · e2e")]
        RD[("Redis<br/>Celery broker")]
        MAIL["Mailpit / SMTP<br/>reset emails"]
    end

    WRK["👷 Celery worker<br/>execute_workflow_task"]

    UI -->|"fetch /api/v1<br/>(Vite proxy · same origin)"| API
    ST -->|"requests + refresh cookie"| API
    CLI -->|"httpx"| API
    SW --> API

    API --> ENG
    API --> MOD
    API -->|"sync backend"| PERSIST
    API -->|"celery backend: enqueue"| RD
    RD --> WRK
    WRK --> PERSIST
    PERSIST --> PG
    API --> SQ
    API --> MAIL
```

### Layered code organization

```mermaid
flowchart TB
    subgraph L1["1 · HTTP layer — app/api/v1 · routes.py"]
        R["auth · users · orgs · departments · workflows · platform<br/>operations · templates · integrations · analytics · ai · python"]
    end
    subgraph L2["2 · Domain services"]
        P["platform.py<br/>validate · publish · execute · versions"]
        OPS["operations.py<br/>tasks · approvals · notifications"]
        PE["platform_extra.py<br/>templates · integrations · analytics"]
        PM["python_modules.py<br/>document/invoice/rules endpoints"]
    end
    subgraph L3["3 · Pure-Python core — no HTTP, no ORM"]
        E["engine/<br/>graph · validator · executor · conditions · context · plugins"]
        M["modules/<br/>documents · invoices · rules · etl · concurrency"]
    end
    subgraph L4["4 · Platform layer"]
        DB["models.py — 17 SQLAlchemy tables"]
        W["workers/ — Celery app + execution task"]
        SEC["core/ — Argon2 · JWT · SMTP"]
    end

    R --> P & OPS & PE & PM
    P --> E
    PM --> M
    P --> DB
    W --> P
    SEC --> R
```

**★ Boundary rules** — `app/engine/` never imports FastAPI or SQLAlchemy (the same executor runs in-request and inside Celery); `app/modules/` are plain-Python libraries with thin HTTP wrappers; execution persistence lives in exactly one function shared by both backends.

---

## ▶️ How a workflow runs

```mermaid
flowchart TD
    A["📝 POST /workflows<br/>create draft (graph_json)"] --> B["✅ POST /workflows/id/validate<br/>cycle · edge · per-node config checks"]
    B --> C["🔒 POST /workflows/id/publish<br/>graph frozen as immutable version"]
    C --> D["⚡ POST /workflows/id/execute<br/>optional idempotency key"]
    D --> E{"execution_backend?"}
    E -->|"sync (default)"| F["Executor runs in-request"]
    E -->|"celery"| G["status=queued → Redis → Celery worker"]
    G --> F
    F --> H["Topological walk of the graph"]
    H --> I["create_task · send_notification<br/>→ durable Task / Notification rows"]
    H --> J["if_else · business_rule<br/>→ branch routing (true/false)"]
    H --> K{"manager_approval?"}
    K -->|"needs human"| L["⏸ status = waiting<br/>Approval row + approver notification"]
    L --> M["POST /approvals/id/approve · reject<br/>row-locked decision"]
    M --> N["Resume: replay completed nodes<br/>side effects never duplicated"]
    K -->|"terminal"| O["🏁 status = completed / failed<br/>per-node audit records + analytics"]
    N --> O
```

Everything the executor touches is persisted: `workflow_executions` (status, context, timing), `node_executions` (per-node input/output/error — the audit trail), `approvals` (row-locked decisions) and the side-effect rows. A retried `execute` call with the same idempotency key returns the same execution — safe by design.

### Authentication model

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as FastAPI
    participant DB as PostgreSQL

    U->>A: POST /auth/login (email, password)
    A->>DB: Argon2 verify
    A-->>U: access_token (JWT · 15 min · in memory)
    A-->>U: flowforge_refresh (HttpOnly cookie · 14 days · SHA-256 hashed in DB)

    U->>A: GET /workflows (Bearer token)
    A-->>U: 200 OK

    Note over U,A: …access token expires…
    U->>A: GET /tasks → 401
    U->>A: POST /auth/refresh (cookie) — single-flight, rotated
    A->>DB: revoke old hash · store new hash
    A-->>U: new access_token + rotated cookie
    U->>A: retry GET /tasks
    A-->>U: 200 OK

    Note over U,DB: Reuse of a rotated token revokes the whole family.<br/>Password reset / logout revokes refresh tokens too.
```

---

## 🗃️ Data model

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : members
    ORGANIZATIONS ||--o{ WORKFLOWS : owns
    ORGANIZATIONS ||--o{ TASKS : owns
    ORGANIZATIONS ||--o{ NOTIFICATIONS : owns
    ORGANIZATIONS ||--o{ INVITATIONS : owns
    USERS ||--o{ REFRESH_TOKENS : sessions
    WORKFLOWS ||--o{ WORKFLOW_VERSIONS : versions
    WORKFLOWS ||--o{ WORKFLOW_EXECUTIONS : runs
    WORKFLOW_EXECUTIONS ||--o{ NODE_EXECUTIONS : audit
    WORKFLOW_EXECUTIONS ||--o{ APPROVALS : decisions

    ORGANIZATIONS {
        int id PK
        string name
        string slug
    }
    USERS {
        int id PK
        int organization_id FK
        string email
        string role
        bool is_active
    }
    WORKFLOWS {
        int id PK
        int organization_id FK
        json graph_json "working draft"
        string status
    }
    WORKFLOW_VERSIONS {
        int id PK
        int workflow_id FK
        int version
        json graph_json "immutable once published"
        bool is_published
    }
    WORKFLOW_EXECUTIONS {
        int id PK
        int workflow_version_id FK
        string status "queued running waiting completed failed"
        string idempotency_key "unique per org and workflow"
        json context_json
    }
    NODE_EXECUTIONS {
        int id PK
        int execution_id FK
        string node_id
        string node_type
        json output_json
    }
    TASKS {
        int id PK
        int organization_id FK
        string title
        string priority
        int assignee_id FK
    }
    APPROVALS {
        int id PK
        int execution_id FK
        string node_id
        int approver_id FK
        string status
    }
```

Every tenant-owned row carries `organization_id` — all queries filter by the caller's org, and cross-tenant reads return 404. Tokens (refresh / reset / invitation) are stored only as SHA-256 hashes. Full reference: [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md).

---

## 🚀 Quick start

**Prerequisites:** Python 3.11+ (`py -3.11` on Windows), Node.js 20+.

```powershell
# ── Backend ────────────────────────────────────────────────
cd backend
py -3.11 -m venv .venv                  # Windows; macOS/Linux: python3 -m venv .venv
.venv\Scripts\Activate.ps1              # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
$env:DATABASE_URL = "sqlite:///runtime/flowforge.db"   # zero-dependency dev
python -m uvicorn app.main:app --reload   # → http://localhost:8000 · docs at /docs

# ── Frontend (second terminal) ─────────────────────────────
cd frontend
npm install
npm run dev                             # → http://localhost:5173 (proxies /api)
```

Open **http://localhost:5173** → **Create account** (password 12+ characters) → you're in. For the visual Graph Builder, run `streamlit run streamlit_app.py` from `backend/` (→ :8501).

<details>
<summary><strong>Docker Compose (full stack)</strong></summary>

```bash
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

Services: `db` (postgres) · `redis` · `backend` · `worker` + `beat` (Celery) · `frontend` (nginx, proxies `/api`) · `mailpit` (SMTP sink at :8025) · `streamlit`. Set `EXECUTION_BACKEND=celery` to move executions to the worker. The existing `flowforge_postgres` volume is reused — never delete it.
</details>

<details>
<summary><strong>Local password-reset email</strong></summary>

```dotenv
SMTP_HOST=localhost
SMTP_PORT=1025
SMTP_SENDER=no-reply@flowforge.local
FRONTEND_URL=http://localhost:5173
```
With Compose, Mailpit is wired automatically — open http://localhost:8025 for the inbox. Reset links are single-use, valid 1 hour, and revoke refresh tokens.
</details>

---

## 🧪 Testing & verification

All numbers below are from this exact branch:

| Layer | Command | Result |
|---|---|---|
| Backend suite | `cd backend && python -m pytest tests -q` | **80 passed** |
| Backend lint | `python -m ruff check app tests scripts` | **All checks passed** |
| E2E smoke (real HTTP server) | `python scripts/e2e_smoke.py` | **20/20 stages · ALL GREEN** |
| Frontend tests | `cd frontend && npm test` | **17 passed** |
| Frontend build | `npm run build` | **passed** (248 kB gzip ≈ 77 kB) |
| Concurrency benchmark | `python scripts/concurrency_benchmark.py` | 100 tasks: 1.85 s sequential → **0.03 s async** |

The E2E smoke boots its own uvicorn server on SQLite and drives the entire flow over HTTP: health → register → login → create → validate → publish → execute → **durable side effects** → approve → resume → audit trail → analytics → idempotency → document upload → logout cookie. Tests never touch your local PostgreSQL — they use isolated in-memory SQLite.

---

## 📦 What's implemented

- **Auth & organizations** — register (workspace creation *or* invitation redemption with email-match/expiry/single-use checks), login, rotating refresh tokens with reuse-revocation, password reset, role guards (admin / manager / employee), departments
- **Workflow platform** — CRUD, graph validation (cycles, invalid edges, config), immutable published versions, duplicate/archive, idempotency-keyed execution
- **Execution engine** — async, timeout-guarded, topological; branch routing; approval pause/resume replaying completed nodes; declarative side effects persisted as Tasks/Notifications; per-node audit; optional Celery backend sharing one persistence path
- **Operations** — tasks (assigned/all scopes), row-locked approval decisions, notifications, analytics overview
- **Python automation** — document extraction (pdf/xlsx/csv/json + sha256, 25 MB cap), invoice field extraction, `${}`-expression rules, ETL extract→clean→export, asyncio/thread/process concurrency
- **Frontend SPA** — 4-mode auth screen, dashboard with stats/filters/search, session restore, single-flight refresh
- **Streamlit console** — 10 pages incl. visual Graph Builder with templates, live validation, publish/execute, NetworkX previews

## 📁 Repository layout

```
flowforge-phase1/
├── backend/
│   ├── app/
│   │   ├── api/v1/        # HTTP layer (auth, platform, operations, …)
│   │   ├── engine/        # ★ pure execution core (graph, validator, executor, plugins)
│   │   ├── modules/       # ★ Python automation (documents, invoices, etl, rules)
│   │   ├── workers/       # Celery app + execution task
│   │   ├── core/          # security (Argon2/JWT), email
│   │   ├── models.py      # 17 tables — schema source of truth
│   │   └── main.py        # FastAPI app
│   ├── alembic/           # migrations (001 baseline, 002 indexes)
│   ├── tests/             # 80 tests: unit → integration → AppTest
│   ├── scripts/           # e2e_smoke.py · concurrency_benchmark.py
│   └── streamlit_app.py   # analyst console (10 pages)
├── frontend/              # React 19 + Vite SPA (+ nginx proxy config)
├── docs/                  # API · architecture · testing · deployment · DB design
├── demo/                  # employee_onboarding.json · employees.csv
└── docker-compose.yml     # db · redis · backend · worker · beat · frontend · mailpit · streamlit
```

## 📚 Documentation

| Doc | Contents |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Deep dive: boundaries, flows, plugin model, config, scaling |
| [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) | All 59 endpoints with payloads |
| [docs/TESTING.md](docs/TESTING.md) | Test suites, E2E smoke, CI |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Compose topology, production checklist |
| [docs/DEPLOYMENT_VERCEL_RENDER.md](docs/DEPLOYMENT_VERCEL_RENDER.md) | Free-tier cloud deploy (Vercel SPA + Render API) |
| [docs/DEPLOYMENT_RAILWAY.md](docs/DEPLOYMENT_RAILWAY.md) | Single-platform alternative (Railway) |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Tables, invariants, migrations |
| [docs/PYTHON_ENGINE.md](docs/PYTHON_ENGINE.md) | Engine semantics + how to add a node type |
| [docs/STREAMLIT.md](docs/STREAMLIT.md) · [docs/CLI.md](docs/CLI.md) | Python-first surfaces |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | Verified completion state |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | Phase-by-phase scope + roadmap |

## 🛣️ Roadmap

React drag-and-drop Graph Builder · WebSocket/SSE live execution streaming · scheduled (cron/webhook) triggers via Celery beat · real LLM provider behind the AI endpoints · Playwright browser scenarios.

---

<div align="center">
<sub>Built with FastAPI · React · Streamlit · Celery · PostgreSQL — engineered end-to-end with layered tests and a real-HTTP E2E suite.</sub>
</div>
