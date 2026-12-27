# Testing Guide

FlowForge tests every layer, from the pure execution engine to a real HTTP
server driven end-to-end. All commands assume the repository root.

## 1. Backend (pytest)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m pytest tests -q            # full suite
python -m pytest tests -q --cov=app  # with coverage (pytest-cov)
python -m ruff check app tests scripts
```

The suite uses an isolated in-memory SQLite database per test — nothing touches
your local PostgreSQL volume. Test groups:

| File | Covers |
|---|---|
| `test_auth_routes.py` | register/login validation, refresh rotation + reuse revocation, forgot/reset one-time tokens, inactive users |
| `test_invitations.py` | invitation creation, redemption on register, email match, expiry, single use, member-role denial |
| `test_graph_builder.py` | graph cycle/edge/config validation, publish + execute, approval resume to correct terminal |
| `test_execution_effects.py` | task/notification side effects persisted, approver notified, resume does not duplicate, invalid payloads ignored |
| `test_worker.py` | Celery task completes queued executions, skips terminals, fails cleanly on missing version |
| `test_endpoint_auth.py` | every business endpoint rejects anonymous and tampered tokens |
| `test_api_client.py` | frontend API contract: refresh single-flight, rotation, retry |
| `test_python_engine.py`, `test_documents_etl_rules.py`, `test_invoice.py`, `test_concurrency.py`, `test_validator.py`, `test_cors.py` | engine + modules + CORS |
| `test_streamlit_app.py` | Streamlit AppTest: login gate renders; builder catalog matches engine registry |

## 2. End-to-end smoke (real HTTP)

Boots its own uvicorn server on SQLite (no external services) and drives 20
stages: health → register → login → create → validate → publish → execute →
durable side effects → approval → resume → node audit → analytics →
idempotency → document upload → logout cookie.

```bash
cd backend
python scripts/e2e_smoke.py          # exit code 0 = all stages green
python scripts/e2e_smoke.py --port 8020
```

## 3. Frontend (node:test)

```bash
cd frontend
npm install
npm test            # unit tests + AuthScreen render smoke tests
npm run build       # production build must succeed
```

The render tests bundle `AuthScreen.jsx` with esbuild (the same transform Vite
uses) and render it with `react-dom/server`.

## 4. Streamlit app

```bash
cd backend
streamlit run streamlit_app.py      # interactive
curl http://localhost:8501/_stcore/health   # -> ok
```

Automated smoke coverage lives in `backend/tests/test_streamlit_app.py`
(Streamlit's official `AppTest` framework).

## 5. Concurrency benchmark (optional)

```bash
cd backend
python scripts/concurrency_benchmark.py
```

## 6. CI

`.github/workflows/ci.yml` runs on every push and pull request:

- **backend** — `ruff check app tests scripts` → `pytest tests -q` → `python scripts/e2e_smoke.py`
- **frontend** — `npm ci` → `npm test` → `npm run build`

## 7. Database migrations

Tests never migrate the real database. For development database changes:

```bash
cd backend
alembic upgrade head
```

Always add Alembic migrations for schema changes; never reset or recreate the
existing PostgreSQL volume (`flowforge_postgres`).
