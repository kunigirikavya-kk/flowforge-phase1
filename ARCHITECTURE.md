# FlowForge Architecture

FlowForge is a multi-tenant business-automation platform: teams describe a
business process as a directed graph of nodes (trigger → actions → approvals →
terminal), validate and version it, execute it, and track durable side effects
(tasks, notifications, approvals) with full audit history.

It is a **modular monolith**: one FastAPI service owns the HTTP API, the
execution engine, and the worker entrypoints. This keeps deployment simple
while every module has a strict boundary, so heavy execution can be split out
to Celery with a configuration flag, not a rewrite.

---

## 1. System overview

```
 ┌──────────────┐      ┌──────────────┐      ┌───────────────────┐
 │  React SPA   │      │  Streamlit   │      │  Python CLI       │
 │  (Vite dev / │      │  app.py      │      │  cli.py           │
 │   static)    │      │  (analyst UI)│      │  (automation)     │
 └──────┬───────┘      └──────┬───────┘      └────────┬──────────┘
        │  fetch /api/v1      │ requests             │ httpx
        │  (same origin via   │ + refresh cookie     │
        │   Vite proxy)       │                      │
        └──────────┬──────────┴──────────┬───────────┘
                   ▼                     ▼
        ┌─────────────────────────────────────────┐
        │            FastAPI  app.main            │
        │  ┌───────────┐  ┌────────────────────┐  │
        │  │ API layer │  │  Engine (in-proc)  │  │
        │  │ /api/v1/* │──│  graph/validator/  │  │
        │  │ auth,     │  │  executor/plugins  │  │
        │  │ workflows,│  └────────────────────┘  │
        │  │ executions│  ┌────────────────────┐  │
        │  │ tasks, …  │──│ Modules (stdlib    │  │
        │  └───────────┘  │  python-first):    │  │
        │                 │  documents etl     │  │
        │                 │  invoices rules    │  │
        │                 │  concurrency       │  │
        │                 └────────────────────┘  │
        └───────┬───────────────────────┬─────────┘
                │ SQLAlchemy            │ Celery broker/result
                ▼                       ▼
        ┌──────────────┐        ┌──────────────┐
        │  PostgreSQL  │        │    Redis     │
        │ (or SQLite   │        │  (optional   │
        │  in dev/CI)  │        │  worker mode)│
        └──────────────┘        └──────┬───────┘
                                       ▼
                               ┌──────────────┐
                               │ Celery worker│
                               │ execute_     │
                               │ workflow_task│
                               └──────────────┘
```

| Surface | What it is for | Entry point |
|---|---|---|
| React SPA | Team workspace: workflow CRUD, visual graph builder, executions, tasks, analytics | `frontend/` → `npm run dev` |
| Streamlit app | Analyst console over the same API: graph builder, ETL, invoices, AI panel | `backend/streamlit_app.py` |
| Python CLI | Scriptable automation (health, login, workflow ops) | `backend/app/cli.py` |
| FastAPI | Single authoritative REST API | `backend/app/main.py` |
| Celery worker | Asynchronous execution backend | `backend/app/workers/` |

---

## 2. Repository layout

```
flowforge-phase1/
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app factory, CORS, rate limit, static SPA
│   │   ├── config.py           # pydantic-settings (env → Settings)
│   │   ├── database.py         # SQLAlchemy engine + SessionLocal + Base
│   │   ├── models.py           # 17 ORM tables (single source of schema truth)
│   │   ├── schemas*.py         # Pydantic request/response contracts
│   │   ├── routes.py           # /workflows CRUD
│   │   ├── api/
│   │   │   ├── dependencies.py # bearer auth, role guard
│   │   │   └── v1/             # auth, users, orgs, departments, platform,
│   │   │                       # operations, platform_extra, ai, python_modules
│   │   ├── engine/             # ★ pure execution core (no HTTP, no ORM)
│   │   │   ├── graph.py        # WorkflowGraph: parse + cycle detection
│   │   │   ├── validator.py    # structural + config validation
│   │   │   ├── executor.py     # topological async execution, branches, resume
│   │   │   ├── conditions.py   # if_else / business_rule predicates
│   │   │   ├── context.py      # ExecutionContext (${node.field} resolution)
│   │   │   ├── registry.py     # NodeRegistry + plugin base types
│   │   │   ├── plugins.py      # builtin node plugins (task, approval, etl…)
│   │   │   └── builtin_plugins.py
│   │   ├── modules/            # ★ Python-first automation libraries
│   │   │   ├── documents.py    # pdf/xlsx/csv/json → text + sha256 (25 MB cap)
│   │   │   ├── invoices.py     # regex invoice extraction → Decimal
│   │   │   ├── rules.py        # ${} expression rule evaluation
│   │   │   ├── etl.py          # extract (csv/excel/json/REST) → clean → export
│   │   │   └── concurrency.py  # gather_async, fetch_urls, thread/process pools
│   │   ├── core/               # security.py (Argon2, JWT), email.py (SMTP)
│   │   └── workers/            # celery_app.py + workflow_tasks.py
│   ├── alembic/                # migrations 001_phase2, 002_workflow_indexes
│   ├── tests/                  # pytest suite (unit → integration → AppTest)
│   ├── scripts/                # e2e_smoke.py, concurrency_benchmark.py
│   ├── streamlit_app.py        # 9-page analyst UI
│   └── cli.py                  # command-line client
├── frontend/                   # React 19 + Vite 6 SPA
│   ├── src/App.jsx             # workspace shell: workflows CRUD + stats
│   ├── src/api.js              # fetch client: bearer + refresh-cookie rotation
│   ├── src/ui-format.js        # pure UI helpers (unit-tested)
│   └── src/components/AuthScreen.jsx
├── docs/                       # API, testing, deployment, database design…
├── demo/                       # demo workflow JSON + employees.csv
├── docker-compose.yml          # db, redis, backend, worker, beat, frontend,
│                               # mailpit, streamlit
└── .github/workflows/ci.yml    # lint + tests + e2e smoke (backend), tests + build (frontend)
```

**★ Boundary rules**

- `app/engine/` never imports FastAPI, SQLAlchemy, or HTTP clients. The same
  executor runs in-process (sync mode) and inside Celery (async mode).
- `app/modules/` are plain-Python libraries; HTTP endpoints in
  `api/v1/python_modules.py` are thin wrappers, and the Streamlit app calls the
  same functions directly.
- Persistence of execution results lives in exactly one place
  (`api/v1/platform.run_persisted_execution`) shared by both execution backends.

---

## 3. Data model

PostgreSQL is authoritative in production; SQLite is used for tests and the
E2E smoke run. Alembic migrations (`backend/alembic/versions/`) create and
index the schema.

```
organizations 1─┬─* users ─────────────* organization_memberships
                ├─* departments ───────* department_memberships
                ├─* workflows ─1─* workflow_versions (immutable graph_json)
                │        └─1─* workflow_executions
                │                   ├─1─* node_executions
                │                   ├─1─* approvals
                │                   └─ idempotency_key (unique per org+workflow)
                ├─* tasks
                ├─* notifications
                ├─* integrations
                ├─* workflow_templates
                ├─* invitations (hashed token, single-use, expiry)
                ├─* refresh_tokens (hashed, rotating, revoked on reset/logout)
                └─* password_reset_tokens (hashed, one-time)
```

Key design decisions:

| Decision | Rationale |
|---|---|
| Every tenant-owned row carries `organization_id` | Row-level tenant isolation on every query (`WHERE organization_id = :user_org`) |
| `workflow_versions.graph_json` immutable | Published versions are replayable and auditable; executions reference a version, not the mutable workflow |
| `workflow_executions.idempotency_key` | Retried API calls cannot double-run an automation |
| Tokens stored as SHA-256 hashes only | Database disclosure does not leak usable refresh/reset/invitation tokens |
| `node_executions` per node | Per-node status/output/error is the audit trail feeding retries and debugging |

Full column reference: `docs/DATABASE_DESIGN.md`.

---

## 4. Authentication flow

```
 register/login ──► Argon2 verify ──► access JWT (HS256, 15 min, bearer)
                                 └──► refresh token (opaque, 14 days,
                                      HttpOnly cookie on /api/v1/auth,
                                      SHA-256 hash stored)

 client ──fetch──► API with bearer ──401 (expired)──► single-flight
                     ▲                               POST /auth/refresh
                     │                               (rotates token; reuse of
                     └────────── retry ──────────────┘ a rotated token revokes
                                                      the whole family)
 forgot-password ──► one-time hashed token ──► reset ──► all refresh tokens
                                                         revoked
 register(invite_token) ──► invitation lookup by token hash ──► email match,
                              unused, unexpired ──► user joins org with the
                              invited role; invitation marked accepted
```

Details worth knowing:

- Login errors are generic ("Invalid email or password") to avoid enumeration.
- Password-reset emails go through `core/email.py` (SMTP; Mailpit in Docker).
- Every endpoint outside `/auth/*` requires a valid access token (enforced by
  `get_current_user` and proven by `tests/test_endpoint_auth.py`).
- Role guard `require_roles("admin", "manager")` protects mutation endpoints;
  members get read-only access.

---

## 5. Workflow execution lifecycle

```
 POST /workflows/{id}/validate        validator errors (cycle, edges, config)
 POST /workflows/{id}/publish         graph_json frozen as workflow_versions vN
 POST /workflows/{id}/execute
        │
        ├─ sync backend (default)    execution row "running" → executor runs
        │                            in-request → state committed
        └─ celery backend            execution row "queued" → Celery task
                                     execute_workflow_task picks it up
        │
        ▼
 WorkflowExecutor (topological order)
   ├─ trigger node        seeds context
   ├─ action nodes        plugin.execute(config, ctx) → NodeResult
   │                        outputs → context `${node_id.field}`
   │                        effects → task/notification rows (atomic commit)
   ├─ if_else/business_rule  branch chosen → other branch skipped
   ├─ manager_approval      status="waiting"; Approval row + approver
   │                        notification created; execution pauses
   └─ terminal node         success/failure/end
        │
        ▼
 run_persisted_execution (single shared persistence path)
   ├─ workflow_executions.status/context/finished_at
   ├─ node_executions per node (status, input_json, output_json)
   ├─ approvals (one pending per waiting node; row-locked decisions)
   └─ side effects → tasks / notifications

 POST /approvals/{id}/approve|reject  row-locked decision → resume execution
   with completed-node outputs replayed; duplicate side effects suppressed
```

Concurrency and isolation:

- Approval decisions use `SELECT … FOR UPDATE` so two managers cannot both
  resume the same execution.
- Idempotency keys make execute-at-least-once safe (same key ⇒ same execution).
- The executor enforces a per-run timeout (`WorkflowExecutor(timeout_seconds=…)`).

---

## 6. Engine plugin model

Adding a node type is one class:

```python
class ReschedulePlugin(BaseNodePlugin):
    node_type = "reschedule"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        return NodeResult(
            output={"rescheduled": True},
            branch=None,                       # or "true"/"false" for conditionals
            effects=[{"kind": "notification", "title": "Rescheduled"}],
        )

registry.register(ReschedulePlugin())
```

`NodeResult.effects` are declarative records; the persistence layer turns them
into `Task`/`Notification` rows in the same transaction as execution state.
Plugins never touch the database directly — that keeps the engine testable with
no DB and makes side effects idempotent under resume.

The Streamlit Graph Builder catalog is kept in sync with the registry by a test
(`test_node_catalog_stays_in_sync_with_plugin_registry`).

---

## 7. Configuration

`app/config.py` (pydantic-settings, every field overridable via env):

| Setting | Default | Purpose |
|---|---|---|
| `database_url` | PostgreSQL DSN from env | Storage (SQLite accepted for dev/tests) |
| `jwt_secret_key`, token lifetimes | 15 min access / 14 d refresh | Auth |
| `cors_origins` | localhost:5173/5174 | Browser origins |
| `refresh_cookie_secure` | false | Set true behind HTTPS |
| `execution_backend` | `sync` | `celery` queues executions to the worker |
| `redis_url` | redis://localhost:6379/0 | Celery broker/backend |
| `smtp_*` | unset | Password-reset email (Mailpit in Docker) |

`.env.example` documents the full list.

---

## 8. Error handling and resilience

- API: consistent `HTTPException` payloads; the auth router masks validation
  echo (no passwords/tokens reflected in 422 details).
- Client (`frontend/src/api.js`): connection errors mapped to a friendly
  message, single-flight refresh, 401 retry, session-expiry event.
- Engine: node failures capture the error into `node_executions.error`,
  execution status `failed`, and `error` on the execution row; the API never
  leaks stack traces.
- Worker: `autoretry_for` with exponential backoff + jitter, 3 attempts.
- Rate limiting: slowapi on auth endpoints (brute-force mitigation).

---

## 9. Testing strategy

| Layer | Tooling | What it proves |
|---|---|---|
| Engine unit tests | pytest | cycle detection, validation, condition branches, context resolution |
| API integration | pytest + TestClient on SQLite | auth matrix, tenant isolation, approval lifecycle, effects, invitations |
| Worker | pytest + monkeypatched SessionLocal | queued execution completes, skips terminals, fails cleanly |
| Python modules | pytest | documents/invoices/etl/rules/concurrency |
| Streamlit | streamlit.testing AppTest | login gate renders; builder catalog matches registry |
| Frontend | node:test + esbuild + react-dom/server | API client refresh/rotation; UI helpers; AuthScreen render |
| E2E smoke | `scripts/e2e_smoke.py` | boots a real uvicorn server and drives 20 stages over HTTP |

CI (`.github/workflows/ci.yml`) runs lint (`ruff`), all backend tests, the E2E
smoke, frontend tests, and the production build on every push/PR.

---

## 10. Deployment topology

`docker-compose.yml` provides the reference topology:

```
frontend (nginx/Vite build) ──► backend (uvicorn) ──► db (postgres 16)
worker + beat ──► redis ──► backend results      mailpit (SMTP sink)
streamlit ──► backend
```

For production, see `docs/DEPLOYMENT.md` (reverse proxy TLS, `REFRESH_COOKIE_SECURE`,
execution_backend=celery, Alembic upgrade step, health probes).

---

## 11. Performance notes

- Measured (backend/scripts/concurrency_benchmark.py): 100 concurrent tasks —
  sequential ≈ 1.85 s vs asyncio ≈ 0.03 s (≈ 68×).
- Indexes on workflow/execution foreign keys and status columns
  (`alembic/versions/002_workflow_indexes.py`).
- Execution is async throughout the engine; thread/process pools in
  `modules/concurrency.py` cover CPU-bound and blocking-IO automation.
