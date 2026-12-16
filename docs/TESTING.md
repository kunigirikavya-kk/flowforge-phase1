# Testing

Backend unit tests:
```powershell
cd backend
.\\.venv\\Scripts\\python.exe -m pytest tests -q
```

Frontend production build:
```powershell
cd frontend
npm run build
```

Development database changes must use Alembic and must not reset or recreate the existing PostgreSQL volume.
