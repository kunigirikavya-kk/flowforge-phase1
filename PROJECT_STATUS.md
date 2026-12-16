# FlowForge Project Status

- **Current phase:** Python-first workflow design and execution
- **Current task:** Authenticated Streamlit session recovery and invoice approval routing
- **Phase 1 status:** Completed and manually tested

## Completed Features
- FastAPI application and health endpoint
- PostgreSQL and Redis Compose services
- Workflow CRUD and status management
- React Phase 1 dashboard
- Argon2 passwords, JWT access tokens and rotating refresh cookies
- Admin/Manager/Employee role guards
- Organizations, memberships, departments and invitations
- Organization-isolated workflow CRUD
- Phase 2 React authentication and protected workspace
- Workflow graph validation and immutable published versions
- Persisted execution, node execution and approval models/APIs
- Task and notification APIs
- Workflow templates and integration APIs
- Real analytics overview API
- Safe unavailable AI provider interface
- Backend/worker/Beat Docker services and Mailpit
- Alembic baseline migration

## Verification Results
- Current backend test suite: **23 passed** (5 PyMuPDF/SWIG deprecation warnings)
- Ruff checks for all modified Python files: **passed**
- Backend Python compile check: **passed**
- Docker Compose configuration: **valid** (`docker compose config -q`)
- `git diff --check`: **passed**
- Backend unit tests: `2 passed`
- Frontend production build: passed
- Alembic migration status: `001_phase2` and `002_workflow_indexes` applied
- Alembic consistency: `No new upgrade operations detected`
- Docker Compose configuration: valid
- Python-first tests: **9 passed**
- Graph Builder tests: cycle, invalid connection, publish and execution coverage
- Complete backend suite: **12 passed**
- Graph Builder targeted Ruff lint: **passed**
- Streamlit Graph Builder health: **HTTP 200**
- Python coverage report: **38% total**, core engine coverage 95%, graph 85%, invoice 93%
- Ruff: **All checks passed**
- Streamlit: live health endpoint returned HTTP 200
- Benchmark: 100 tasks sequential 1.8537 seconds, asyncio 0.0272 seconds

## Auth and Invoice Processing Fixes
- **401 root cause:** Access tokens expire after 15 minutes. Streamlit previously sent only the bearer access token and did not retain/send the login response's HTTP-only `flowforge_refresh` cookie or call `/auth/refresh`.
- Streamlit now stores access and refresh tokens in server-side session state, refreshes once after a 401, captures refresh-token rotation, retries the original request once, and returns to sign-in with an explicit expiry message when recovery fails.
- Unsaved Graph Builder state remains in the same Streamlit session only when the reauthenticated user ID and organization ID match; it is cleared after sign-in as a different principal or explicit sign-out.
- Workflow-list API errors now stop the builder from rendering as an empty workflow list.
- JWT access lifetime remains 15 minutes and refresh lifetime remains 14 days. Compose passes the same `JWT_SECRET_KEY` environment value to backend, worker, and Beat; the stable development fallback is not a production secret.
- **Invoice extraction root cause:** The PDF plugin returned document text and metadata but did not call invoice extraction or populate `invoice.amount`. It now maps extracted amount to a JSON-compatible numeric value at `${invoice.amount}`.
- **Routing/resumption root cause:** The executor ignored plugin branch results and always ran all topologically ordered nodes; approval decisions were persisted without resuming execution. Execution now follows labeled branches, pauses at approval, persists context/node state, and resumes to approved/rejected paths.
- Invoice template now routes amounts strictly greater than `50000` to manager approval, lower/equal amounts directly to success, approved invoices to success, and rejected invoices to failure.
- The Streamlit Tasks and Approvals page now exposes approve/reject actions for assigned pending approvals and reports the resumed execution status.
- Added tests for expired/invalid access tokens, successful refresh and cookie rotation, failed refresh, authenticated workflow requests, token lifetime, numeric PDF invoice mapping, branch routing, approval persistence and resumed approved/rejected execution.

## Python-first Completed Milestone
- Complete Streamlit workflow Graph Builder
- Existing workflow selection and graph loading
- Dynamic node types from the Python plugin registry
- Node creation, configuration and removal
- Connection creation and removal
- NetworkX/Matplotlib graph preview
- Advanced JSON editing, import and export
- Employee Onboarding, Invoice Processing and ETL templates
- Save Draft, Publish and Execute backend actions
- Execution status, node outputs, errors and duration display
- NetworkX DAG validation and topological sorting
- Dynamic execution context and node input/output mapping
- Plugin registry and built-in plugins
- Asyncio gather, aiohttp concurrency and thread/process pool utilities
- PDF, Excel, CSV and JSON document processing
- Synthetic invoice extraction with extracted versus missing field confidence
- Pandas ETL cleaning, batching and CSV/Excel export
- Structured deterministic business rule evaluation
- Typer CLI workflow, execution, document and ETL commands
- Streamlit primary interface with authentication and real API integration
- Synthetic onboarding workflow and employee CSV demo data
- Controlled concurrency benchmark
- Live API smoke test: registration, login, profile and workflow creation passed
- Expanded Python tests: 9 passed
- Actual asyncio benchmark: 100 tasks completed sequentially in 1.8537 seconds and concurrently in 0.0272 seconds
- Typer CLI help: passed
- Streamlit and backend imports: passed
- Docker Compose configuration: valid

## Pending
- No outstanding implementation items for the current authentication and invoice-routing task.
- Production deployments must supply a persistent, high-entropy `JWT_SECRET_KEY` through the environment.

## Database State
- Existing Phase 1 `workflows` records must be preserved.
- No database schema changes were required for the current task.
- The existing `flowforge_postgres` volume must not be deleted.

## Known Limitations
- External AI credentials are optional and no provider should be claimed available until configured.
- Real external email and account integrations remain disabled until credentials are provided.
- Visual React Flow drag-and-drop UI, WebSockets, full Playwright scenarios and full frontend TypeScript migration require subsequent focused implementation.
- The Celery worker scaffold exists; execution API state is persisted synchronously and worker dispatch can be extended transactionally.
