# FlowForge Implementation Plan

All phases are complete. This document records the scope of each phase and
where it lives in the codebase. Current state: see [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Completed

### Phase 1 — Foundation
FastAPI service, React SPA shell, PostgreSQL/Redis Compose services, workflow
CRUD, responsive dashboard, Docker setup.
→ `backend/app/main.py`, `backend/app/routes.py`, `frontend/src/`

### Phase 2 — Authentication, authorization and user management
Argon2 passwords; JWT access tokens (15 min) + rotating HttpOnly refresh
tokens (14 days) with reuse-revocation; generic login errors; forgot/reset
with hashed one-time tokens; organizations, memberships, departments,
**invitations with token redemption at registration**; role guards
(admin/manager/employee); Alembic baseline migration.
→ `backend/app/api/v1/auth.py`, `core/security.py`, `api/v1/users.py`,
`api/v1/organizations.py`, `api/v1/departments.py`, `alembic/`

### Phase 3 — Workflow versions, graph validation, visual builders
Immutable published versions (`workflow_versions`), graph validator (cycles,
invalid edges, self-connections, per-node config), duplicate/archive, Streamlit
Graph Builder with templates and NetworkX preview.
→ `backend/app/engine/graph.py`, `validator.py`, `api/v1/platform.py`,
`backend/streamlit_app.py`

### Phase 4 — Execution engine
Async topological executor with overall timeout; branch routing
(`if_else`, `business_rule`); approval pause/resume replaying completed node
outputs; idempotency keys; **two backends**: `sync` (in-request) and `celery`
(queued execution completed by `execute_workflow_task` with retries) sharing a
single persistence path (`run_persisted_execution`).
→ `backend/app/engine/executor.py`, `api/v1/platform.py`,
`backend/app/workers/workflow_tasks.py`

### Phase 5 — Tasks, approvals, notifications
Plugins declare side effects (`NodeResult.effects`) persisted atomically as
Task/Notification rows; approver notification on approval wait; row-locked
approval decisions that resume execution; task scopes (assigned/all);
notification read state.
→ `backend/app/engine/plugins.py`, `api/v1/operations.py`,
`api/v1/platform.py::apply_execution_effect`

### Phase 6 — Templates and integrations
Auth-protected template listing/instantiation; integration registry with
secret masking in stored config.
→ `backend/app/api/v1/platform_extra.py`

### Phase 7 — Analytics and audit
Analytics overview endpoint (workflows/executions/success rate/tasks/
approvals); per-node audit records with input/output/error; execution logs.
→ `backend/app/api/v1/platform_extra.py`, `api/v1/platform.py`

### Phase 8 — AI assistant
Auth-protected generate/explain/analyze/suggest endpoints returning an honest
"provider not configured" contract.
→ `backend/app/api/v1/ai.py`

### Phase 9 — Security, tests, performance
Endpoint auth matrix test (anonymous + tampered tokens), tenant-isolation
404s, token hashing at rest, slowapi rate limits on auth, concurrency
benchmark (asyncio ≈ 68× sequential), layered test suite (80 backend /
17 frontend / 20-stage E2E).
→ `backend/tests/`, `frontend/tests/`, `backend/scripts/`

### Phase 10 — Docker, CI/CD and deployment documentation
Compose topology (db, redis, backend, worker, beat, frontend, mailpit,
streamlit); CI runs ruff + pytest + E2E smoke + frontend tests + build;
deployment guide with production checklist.
→ `docker-compose.yml`, `.github/workflows/ci.yml`, `docs/DEPLOYMENT.md`

## Roadmap (post-phase-10 candidates)

- React drag-and-drop Graph Builder (API + Streamlit builder already exist).
- WebSockets or SSE for live execution progress streaming.
- Scheduled triggers (cron/webhook) wired to Celery beat schedules.
- Real LLM provider behind the AI endpoints when credentials are supplied.
- Playwright browser scenarios for the SPA.
