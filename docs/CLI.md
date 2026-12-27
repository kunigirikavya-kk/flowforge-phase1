# FlowForge CLI

The CLI (`backend/app/cli.py`) drives the API and the Python automation
modules from a terminal. Run from `backend/` with the venv active.

```bash
python -m app.cli --help

# validate / run a demo workflow against the local API
python -m app.cli workflow validate ../demo/workflows/employee_onboarding.json
python -m app.cli workflow run ../demo/workflows/employee_onboarding.json

# Python automation without the API
python -m app.cli document process ../demo/data/employees.csv
python -m app.cli etl run ../demo/data/employees.csv ../runtime/employees.xlsx

# concurrency benchmark (sequential vs asyncio vs thread vs process)
python -m scripts.concurrency_benchmark
```

Environment: `FLOWFORGE_API_URL` (default `http://localhost:8000/api/v1`) and
`FLOWFORGE_TOKEN` (a bearer access token) control API calls.

Common workflow:

1. `streamlit` or the SPA to register/login and create a workflow.
2. Export the token, then `python -m app.cli workflow validate <file>` before
   publishing.
3. `python -m app.cli etl run` for recurring data prep (pair with Celery beat
   or cron).
