# Deploying FlowForge to Railway

This guide deploys FlowForge to [Railway](https://railway.app) using **3 services** —
Web API, Static frontend (nginx), PostgreSQL — which fits inside Railway's free plan
(1 project, up to 3 services, no credit card required: $5 of usage per month, services
sleep when idle).

Everything below uses files that already exist on this branch:
- `backend/railway.json` — Docker build + `/health` healthcheck + restart policy
- `backend/Dockerfile` + `backend/scripts/start_prod.py` — runs `alembic upgrade head`
  on every deploy, then serves the API on Railway's `$PORT`
- `frontend/Dockerfile` + `frontend/nginx.conf` — nginx serves the built SPA and
  proxies `/api` + `/health` to the backend (same-origin, so no CORS setup)
- `backend/app/config.py` — accepts Railway's `postgresql://` URL and maps it to the
  psycopg-3 driver automatically
- `backend/alembic/versions/003_platform_baseline.py` — the full schema now comes
  from migrations alone (verified: fresh DB → 17 tables, ORM parity check clean)

---

## 1. One-time setup

1. Sign in at **railway.app** with **Login with GitHub** (no card needed on the Free plan).
2. Make sure this repository is pushed to GitHub and `main` contains the latest code.

## 2. Create the project and services

1. Dashboard → **New Project** → **Deploy from GitHub repo** → pick
   `kunigirikavya-kk/flowforge-phase1`.
   Railway creates one service from the repo root; we'll fix its settings next.
2. Rename that service to **`backend`** (Service → Settings → Name).
3. In the service's **Settings**:
   - **Root Directory**: `backend` (Railway builds with `backend/Dockerfile` and reads
     `backend/railway.json` automatically)
   - **Public Networking → Generate Domain**: accept, e.g.
     `flowforge-api-production.up.railway.app` (this is the API domain)
4. **New → Database → PostgreSQL** (Railway names it `Postgres`; leave the name or
   rename to `db`).

## 3. Environment variables (backend service → Variables)

| Variable | Value | Why |
|---|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (reference the Postgres service's variable) | App database; config.py maps it to the psycopg driver |
| `JWT_SECRET_KEY` | run locally: `python -c "import secrets; print(secrets.token_urlsafe(48))"` and paste | Signing secret — never reuse the dev default |
| `REFRESH_COOKIE_SECURE` | `true` | Railway serves HTTPS; refresh cookie needs Secure |
| `CORS_ORIGINS` | `["https://YOUR-FRONTEND-DOMAIN.up.railway.app"]` | Fallback origins; same-origin proxy makes this mostly a formality |
| `FRONTEND_URL` | `https://YOUR-FRONTEND-DOMAIN.up.railway.app` | Used in password-reset links |
| `EXECUTION_BACKEND` | `sync` | Executes inside the API (no Redis/worker needed). To enable Celery later, add Redis + worker and set `celery` |

After editing, Railway redeploys the backend automatically. Check its **Deployments →
View Logs**: you should see `[start_prod] running database migrations` followed by
`Uvicorn running`, and `https://<api-domain>/health` returning
`{"status":"ok","service":"flowforge-api"}`.

## 4. Frontend service

1. **New → GitHub Repo** → the same repo; rename the service to **`backend`**'s
   sibling **`frontend`**.
2. Service **Settings**:
   - **Root Directory**: `frontend` (builds `frontend/Dockerfile`: npm build → nginx)
   - **Public Networking → Generate Domain** — this is the URL you share
3. Service **Variables**:

| Variable | Value | Why |
|---|---|---|
| `BACKEND_HOST` | `backend.railway.internal` | Railway private network DNS for the service named `backend` (nginx envsubst template) |
| `BACKEND_PORT` | `8000` | uvicorn default port in the backend container |

The browser talks only to the frontend domain (nginx proxies `/api/*` and `/health`
to the backend privately), so the SPA needs no API URL configuration at all.

## 5. Verify (post-deploy smoke)

Open `https://YOUR-FRONTEND-DOMAIN.up.railway.app`:

1. **Create account** — register a workspace (password 12+ chars) → lands on the dashboard
2. Create a workflow → sign in to Streamlit? (not deployed; use Swagger instead)
   - `https://<api-domain>/docs` → Authorize with `POST /auth/login` token
   - `POST /workflows/{id}/publish` → `POST /workflows/{id}/execute`
3. Confirm in **backend → Deployments → Logs** that migrations ran and no errors appear
4. Optional: from your machine,
   `curl -s https://<api-domain>/health` → `{"status":"ok","service":"flowforge-api"}`

## 6. Day-to-day

- **Deploy = `git push` to the connected branch**; Railway rebuilds automatically and
  runs migrations on boot (`start_prod.py`). Failed healthchecks roll back per
  `railway.json` restart policy.
- **Sleep on free plan**: after ~15 minutes idle the service sleeps; first request
  takes ~30–60 s to wake. Fine for demos; keep it warm with an uptime pinger
  (e.g. cron-job.org hitting `/health`) if you prefer.
- **Free plan limits**: 1 project / 3 services / 0.5 GB RAM per service — the stack
  above uses exactly 3 (backend, frontend, Postgres).

## 7. Adding Celery + Redis later (optional)

When you want executions to survive API restarts or to schedule work:
1. **New → Database → Redis** (this makes a 4th service → requires the Hobby plan, $5/mo)
2. Backend variables: `EXECUTION_BACKEND=celery`, `REDIS_URL=${{Redis.REDIS_URL}}`
3. Duplicate the backend service as **worker**: same Root Directory, Start Command
   `celery -A app.workers.celery_app.celery_app worker --loglevel=info`, remove its
   public domain
4. `beat` for schedules: another duplicate with
   `celery -A app.workers.celery_app.celery_app beat --loglevel=info`

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| Backend deploy fails at migrations | Check the logs; make sure `DATABASE_URL` references the Postgres variable exactly (`${{Postgres.DATABASE_URL}}`) |
| `/health` OK but frontend shows "Unable to connect" | `BACKEND_HOST` must be `backend.railway.internal` — it must match the backend *service name*; also confirm both services are in the same project/environment |
| Cookie not persisting | `REFRESH_COOKIE_SECURE=true` requires HTTPS — open the app via the `https://` domain, not the http proxy |
| 502 from nginx right after deploy | nginx starts before backend is healthy; Railway restarts the deployment — wait for the backend healthcheck to pass |
