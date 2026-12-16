# FlowForge – Business Automation Platform

Business automation platform: React + FastAPI + PostgreSQL, with a Python-first Streamlit interface.

## Prerequisites
- Python 3.11+
- Node.js 20+
- Docker Desktop
- Git

## 1. Start PostgreSQL and Redis
From the project root:
```bash
docker compose up -d
```

The local PostgreSQL credentials configured in `docker-compose.yml` are:
- Database: `flowforge`
- User: `flowforge`
- Password: `flowforge_dev`
- Port: `5432`

If you already created the Docker volume with different credentials, changing the values in Compose will not update the existing database user. Update the PostgreSQL role password or recreate the local volume only if you are comfortable losing its local database data.

## 2. Start the backend
```bash
cd backend
python -m venv .venv
```

Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
copy .env.example .env
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

macOS/Linux:
```bash
source .venv/bin/activate
cp .env.example .env
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Backend: http://localhost:8000  
Swagger: http://localhost:8000/docs  
Health: http://localhost:8000/health

## 3. Start the frontend
Open a second terminal from the project root:
```bash
cd frontend
npm install
```

Optional: copy `.env.example` to `.env.local` if you need to override the API URL.
```powershell
copy .env.example .env.local
```

Start Vite:
```bash
npm run dev
```

Frontend: http://localhost:5173

If Vite reports port 5173 is occupied and starts on 5174 instead, the backend's default CORS allowlist supports both ports. If your existing `backend/.env` defines `CORS_ORIGINS`, update that line to include the exact frontend origin:

```dotenv
CORS_ORIGINS=["http://localhost:5173","http://localhost:5174","http://127.0.0.1:5173","http://127.0.0.1:5174"]
```

Restart FastAPI after changing `.env`. Use the same hostname for frontend and API (prefer `localhost`) so that the refresh cookie works as expected. For a different frontend port, explicitly add its origin and update `FRONTEND_URL` if sending password-reset links. In production replace the development list with your trusted HTTPS frontend origin; do not use a wildcard with credentials.

## Phase 1 API
- `GET /health`
- `POST /api/v1/workflows`
- `GET /api/v1/workflows`
- `GET /api/v1/workflows/{workflow_id}`
- `PATCH /api/v1/workflows/{workflow_id}`
- `DELETE /api/v1/workflows/{workflow_id}`

## Workspace frontend features
- Responsive login, registration, password reset and workspace dashboard.
- View total, active, draft and paused counts, with status filtering and workflow search.
- Create workflows with name and description.
- Edit existing workflows.
- Change workflow status: draft, active, paused, or archived.
- Delete workflows after confirmation.
- Refresh the workflow list and view API error/success messages.


## Authentication and validation

- Registration requires a valid email, full name and organization name (2–150 characters after trimming), and a password of 12–128 characters that is not only whitespace. The web form requires password confirmation; the API independently validates the submitted fields.
- Emails are normalized; duplicate registration returns HTTP 409. Sign-in and password reset can look up existing internal demo addresses such as `.local`; new registrations still require a valid email address. Existing passwords still work even if they predate the new registration minimum. Configure a strong, unique `JWT_SECRET_KEY`.
- Access tokens remain in browser memory and refresh tokens use an HTTP-only cookie. Expired access tokens are refreshed once and the original protected request is retried once; an invalid refresh requires signing in again.
- On HTTPS deployments set `REFRESH_COOKIE_SECURE=true`, configure trusted CORS origins, use a unique secret, and add production-grade authentication rate limiting and monitoring.

### Local password-reset email

Docker Compose connects the existing Mailpit service to the backend automatically. For a backend run directly with Uvicorn, start Mailpit with `docker compose up -d mailpit` and add the following to your existing **backend/.env** (do not replace your database URL or JWT secret):

```dotenv
SMTP_HOST=localhost
SMTP_PORT=1025
SMTP_SENDER=no-reply@flowforge.local
FRONTEND_URL=http://localhost:5173
```

Restart the API, select **Forgot password?** in the web app, and open the message at http://localhost:8025. The link is valid for one hour and is single-use. Resetting a password revokes existing refresh tokens. If SMTP is not configured the API returns a clear unavailable message, rather than claiming an email was sent. Mailpit is a local test inbox, not a real external email service. To use real SMTP, configure the host, sender, port, optional username/password and STARTTLS, and the actual frontend URL.

### Tests

```powershell
cd backend
python -m pytest tests -q
cd ../frontend
npm test
npm run build
```

Authentication API tests use an isolated SQLite database and do not modify your local FlowForge database.

## Notes
- PostgreSQL is used locally through Docker Compose and the existing `flowforge_postgres` volume is preserved.
- Use Alembic for schema changes: `cd backend; .\.venv\Scripts\alembic.exe upgrade head`.
- Authentication uses Argon2 passwords, short-lived bearer access tokens and HTTP-only rotating refresh cookies.
- AI generation remains unavailable until a provider credential is configured.

## Docker
```powershell
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose ps
```

Mailpit is available at http://localhost:8025.

## Python-first interface
Start FastAPI and Streamlit without the React frontend:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload
streamlit run streamlit_app.py --server.port 8501
```
Streamlit: http://localhost:8501

## Typer CLI
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.cli --help
.\.venv\Scripts\python.exe -m app.cli workflow validate ..\demo\workflows\employee_onboarding.json
.\.venv\Scripts\python.exe -m app.cli workflow run ..\demo\workflows\employee_onboarding.json
.\.venv\Scripts\python.exe -m app.cli document process ..\demo\data\employees.csv
.\.venv\Scripts\python.exe -m app.cli etl run ..\demo\data\employees.csv ..\runtime\employees.xlsx
```
