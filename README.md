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

## 2. Start the backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```
Backend: http://localhost:8000  
Swagger: http://localhost:8000/docs  
Health: http://localhost:8000/health

## 3. Start the frontend
Open a second terminal:
```bash
cd frontend
npm install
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

## Notes
- PostgreSQL is used locally through Docker Compose.
- The backend creates the initial table automatically for this learning foundation. Before production, add Alembic migrations, authentication, authorization, structured logging, rate limiting, and secrets management.
- Redis is provisioned now; Celery workers will be introduced in the automation phase.
