# FlowForge Architecture

FlowForge is a modular monolith with a React SPA frontend and a FastAPI backend. PostgreSQL is the authoritative persistent store. Redis and Celery provide broker and background-worker infrastructure.

## Runtime
- React/Vite SPA
- FastAPI REST API
- PostgreSQL
- Redis broker
- Celery worker and Beat scheduler
- Optional Mailpit development SMTP

## Core Boundaries
- API endpoints enforce authentication and permissions.
- SQLAlchemy models own persistent state.
- Workflow graphs are stored as JSON authoritative definitions with published immutable versions.
- The execution engine reads published versions and writes execution and node state transactionally.
- Organization ID is used for tenant isolation.
