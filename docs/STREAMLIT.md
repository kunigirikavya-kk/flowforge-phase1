# Streamlit Analyst Console

The Streamlit app (`backend/streamlit_app.py`) is the Python-first interface to
the same FastAPI backend the React SPA uses — there is no separate database or
business logic.

```bash
cd backend
source .venv/bin/activate
streamlit run streamlit_app.py --server.port 8501
# health probe: curl http://localhost:8501/_stcore/health  ->  ok
```

Point it at a different API with `FLOWFORGE_API_URL`
(default `http://localhost:8000/api/v1`).

## Pages

| Page | What you can do |
|---|---|
| Overview | Live metrics from `/analytics/overview` (workflows, executions, tasks, approvals) |
| Workflows | Create, edit, filter, publish and run workflows |
| Graph Builder | Visual node/edge editor: add nodes from the catalog, connect them, load templates (including `demo/workflows/employee_onboarding.json`), validate, save, publish and execute — with a rendered NetworkX graph preview |
| Executions | Inspect execution status, per-node audit output and errors |
| Documents | Upload pdf/xlsx/csv/json → extracted text, size, SHA-256 |
| Invoice Automation | Upload invoice files → extracted number, vendor, date, amount |
| ETL Pipelines | CSV/Excel/JSON → clean & normalize → export CSV/Excel (`demo/data/employees.csv` demo file) |
| Tasks and Approvals | Work the durable task list; approve/reject waiting executions |
| Analytics | Bar chart of the analytics overview |
| AI Assistant | Generate/explain/analyze workflows (reports unavailable until an LLM credential is configured) |

## Auth behavior

- Sign in / Register tabs (registration accepts an optional invite token flow
  via the API).
- Tokens are kept in Streamlit session state; the `AuthenticatedAPIClient`
  rotates the refresh token and retries once on access-token expiry.
- On session expiry the app shows a clear message and preserves the unsaved
  Graph Builder draft, restoring it only for the same account + organization.

## Automated smoke tests

`backend/tests/test_streamlit_app.py` uses Streamlit's official
`streamlit.testing.v1.AppTest` to render the unauthenticated gate and to assert
the Graph Builder catalog stays in sync with the engine plugin registry.
