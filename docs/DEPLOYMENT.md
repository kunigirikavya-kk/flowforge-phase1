# Deployment

## Local Docker
```powershell
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

The existing PostgreSQL volume `flowforge_postgres` is reused. Do not run volume deletion commands during routine upgrades.

## Local terminals
```powershell
cd backend
.\\.venv\\Scripts\\Activate.ps1
python -m uvicorn app.main:app --reload
```

```powershell
cd frontend
npm run dev
```
