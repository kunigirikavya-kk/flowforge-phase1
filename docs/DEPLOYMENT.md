# Deployment Guide

**Cloud (free tiers):** pick one of the verified paths —
- [DEPLOYMENT_VERCEL_RENDER.md](DEPLOYMENT_VERCEL_RENDER.md) — **recommended combo**: Vercel serves the SPA (same-origin `/api` rewrites) + Render runs the Dockerized API with migrations on boot; Blueprint included.
- [DEPLOYMENT_RAILWAY.md](DEPLOYMENT_RAILWAY.md) — single-platform alternative (3 Railway services: API + nginx SPA + Postgres).

## Topology

```
            ┌──────────────┐
 browser ──►│ frontend     │  static SPA (nginx) or Vite preview
            └──────┬───────┘
                   │ /api/* (reverse proxy)
                   ▼
            ┌──────────────┐     ┌────────────┐
            │ backend      │───► │ postgres   │
            │ (uvicorn)    │     └────────────┘
            └──────┬───────┘     ┌────────────┐
                   │             │ redis      │◄──── celery worker + beat
                   ▼             └────────────┘        (EXECUTION_BACKEND=celery)
            ┌──────────────┐
            │ mailpit/SMTP │  password-reset email
            └──────────────┘
```

## Docker Compose (recommended)

```bash
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

Services: `db` (postgres), `redis`, `backend`, `worker`, `beat`, `frontend`,
`mailpit`, `streamlit`. The existing PostgreSQL volume `flowforge_postgres` is
reused — never run volume-deletion commands during routine upgrades.

Health probes: `GET /health` (backend), `GET /_stcore/health` (Streamlit).

## Production checklist

| Area | Setting |
|---|---|
| Transport | Terminate TLS at the reverse proxy; set `REFRESH_COOKIE_SECURE=true` |
| Origins | `CORS_ORIGINS=["https://your-domain"]` — never a wildcard with credentials |
| Secrets | Unique `JWT_SECRET_KEY`; database credentials from a secret store |
| Storage | Keep PostgreSQL (`DATABASE_URL=postgresql+psycopg://…`); SQLite is for dev/tests only |
| Execution | Set `EXECUTION_BACKEND=celery` and run `worker` (+ `beat` for scheduled work) so executions survive API restarts |
| Email | Real SMTP host/credentials + correct `FRONTEND_URL` so reset links point at your domain |
| Rate limits | slowapi guards auth endpoints; add proxy-level limits for public traffic |
| Migrations | Run `alembic upgrade head` in the release step before switching traffic |
| Logs/monitoring | Ship uvicorn + Celery logs; alert on `/health` failures and failed executions (`GET /api/v1/executions?status=failed`) |

## Bare-metal / VM

```bash
# backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000     # via systemd / supervisor

# worker (if EXECUTION_BACKEND=celery)
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info

# frontend
cd ../frontend && npm ci && npm run build
# serve dist/ behind nginx; proxy /api and /health to 127.0.0.1:8000
```

## SPA behind the same origin

The frontend ships with a relative API base (`/api/v1`), so serving `dist/`
from the same host as the reverse proxy to the backend avoids CORS entirely.
When the SPA is served from a different origin, set `VITE_API_URL` at build
time and add that origin to `CORS_ORIGINS`.

## Scaling notes

- API is stateless (JWT + DB) — scale horizontally behind the proxy.
- Celery worker scales independently; execution state is in the database, so
  workers are replaceable.
- Postgres: connection pooling via SQLAlchemy defaults; tune `pool_size` for
  many uvicorn workers. Indexes on workflow/execution foreign keys and status
  columns are included in migration `002_workflow_indexes`.
