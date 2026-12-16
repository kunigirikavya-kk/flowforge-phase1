# FlowForge – Business Automation Platform

Phase 1 foundation: React + FastAPI + PostgreSQL.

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

## Phase 1 API
- `GET /health`
- `POST /api/v1/workflows`
- `GET /api/v1/workflows`
- `GET /api/v1/workflows/{workflow_id}`
- `PATCH /api/v1/workflows/{workflow_id}`
- `DELETE /api/v1/workflows/{workflow_id}`

## Phase 1 frontend features
- View total, active, and draft workflow counts.
- Create workflows with name and description.
- Edit existing workflows.
- Change workflow status: draft, active, or paused.
- Delete workflows after confirmation.
- Refresh the workflow list and view API error/success messages.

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
