# API Documentation

Interactive OpenAPI documentation: `http://localhost:8000/docs`
(ReDoc at `/redoc`). All business endpoints require
`Authorization: Bearer <access_token>`; the token comes from
`POST /api/v1/auth/login` (or `/register`). The refresh token travels in an
HttpOnly cookie scoped to `/api/v1/auth`.

Base URL: `http://localhost:8000/api/v1` unless noted. Every response example
is JSON.

## Health

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness probe → `{"status":"ok","service":"flowforge-api"}` |

## Auth (`/auth`)

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/auth/register` | `{email, full_name, password, organization_name}` or `{email, full_name, password, invite_token}` | 201 → user + access token; creates organization + admin, or redeems an invitation (email must match, single-use, 7-day expiry) |
| POST | `/auth/login` | `{email, password}` | 200 → `{access_token}`; sets refresh cookie. Generic errors prevent enumeration |
| POST | `/auth/refresh` | — (cookie) | Rotates the refresh token; reusing a rotated token revokes the family |
| POST | `/auth/logout` | — (cookie) | Revokes the refresh token, clears cookie |
| GET | `/auth/me` | — | Current principal `{id, email, full_name, role, organization_id}` |
| POST | `/auth/forgot-password` | `{email}` | Always 200; sends reset email when SMTP configured |
| POST | `/auth/reset-password` | `{token, password}` | One-time hashed token; revokes refresh tokens |
| POST | `/auth/change-password` | `{current_password, new_password}` | Requires auth |

Validation errors return `422` with `detail: [{loc, msg, type}]` and never
echo submitted passwords.

## Users & organizations

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/users` | any member | Organization users |
| GET | `/users/{user_id}` | any member | One user |
| PATCH | `/users/{user_id}` | admin | Update profile fields |
| PATCH | `/users/{user_id}/role` | admin | Change role (`admin`/`manager`/`employee`) |
| GET | `/organizations` | any member | The caller's organization |
| POST | `/organizations/{org_id}/invitations` | admin | `{email, role}` → 200 with one-time `invite_token` |
| GET | `/departments` · POST `/departments` · PATCH `/departments/{id}` | member / admin | Department tree |

## Workflows (`/workflows`)

| Method | Path | Role | Description |
|---|---|---|---|
| POST | `/workflows` | admin, manager | `{name, description?, graph_json?, category?, tags?}` → 201 |
| GET | `/workflows` | any member | List (newest first) |
| GET | `/workflows/{id}` | any member | One workflow |
| PATCH | `/workflows/{id}` | admin, manager | Update name/description/graph/status |
| DELETE | `/workflows/{id}` | admin, manager | Delete |
| POST | `/workflows/{id}/validate` | admin, manager | Runs the validator → `{errors: []}` |
| POST | `/workflows/{id}/publish` | admin, manager | Freezes graph as immutable version → `{published, version}` |
| GET | `/workflows/{id}/versions` | any member | Version history |
| POST | `/workflows/{id}/duplicate` | admin, manager | Copy → 201 |
| POST | `/workflows/{id}/archive` | admin, manager | Set status archived |
| POST | `/workflows/{id}/execute` | admin, manager | Optional `?idempotency_key=`; runs published version → `{id, status, duration_seconds, backend}` |
| GET | `/workflow-node-types` | any member | Node catalog for builders |

Graph JSON shape:

```json
{
  "nodes": [
    {"id": "trigger", "type": "manual_trigger", "name": "Manual", "config": {}},
    {"id": "task", "type": "create_task", "name": "Provision", "config": {"title": "Provision laptop", "priority": "high"}},
    {"id": "approval", "type": "manager_approval", "name": "Approval", "config": {}},
    {"id": "done", "type": "success", "name": "Done", "config": {}}
  ],
  "edges": [
    {"id": "e1", "source": "trigger", "target": "task"},
    {"id": "e2", "source": "task", "target": "approval"},
    {"id": "e3", "source": "approval", "target": "done"}
  ]
}
```

Node types: `manual_trigger`, `create_task`, `send_notification`,
`transform_data`, `delay`, `if_else`, `business_rule`, `pdf_extraction`,
`csv_processing`, `excel_processing`, `manager_approval`, `success`,
`failure`, `end`.

## Executions (`/executions`)

| Method | Path | Description |
|---|---|---|
| GET | `/executions` | List executions (newest first) |
| GET | `/executions/{id}` | Execution detail incl. `context_json` |
| GET | `/executions/{id}/nodes` | Per-node audit: `{node_id, node_type, status, output_json, error}` |
| GET | `/executions/{id}/logs` | Execution log entries |
| POST | `/executions/{id}/retry` | Re-run a failed execution |
| POST | `/executions/{id}/cancel` | Cancel a queued/running execution |

Execution statuses: `queued` (celery backend) → `running` → `waiting`
(approval) → `completed` / `failed` / `cancelled`.

## Tasks / approvals / notifications

| Method | Path | Description |
|---|---|---|
| GET | `/tasks?scope=assigned\|all` | `all` requires admin/manager |
| POST | `/tasks` | Create task `{title, description?, priority?, assignee_id?}` |
| GET | `/tasks/{id}` | Task detail |
| POST | `/tasks/{id}/complete` | Mark completed |
| GET | `/approvals` | Approvals for the organization (pending first) |
| POST | `/approvals/{id}/approve` | `{comments?}` — row-locked; resumes the execution |
| POST | `/approvals/{id}/reject` | `{comments?}` — resumes on the rejected branch |
| GET | `/notifications` | Caller's notifications |
| PATCH | `/notifications/{id}/read` | Mark read |

Templates and integrations:

| Method | Path | Description |
|---|---|---|
| GET | `/templates` | Workflow templates |
| POST | `/templates/{id}/instantiate` | Create a workflow from a template |
| GET/POST | `/integrations` | Registry of integrations (secrets masked in config) |
| DELETE | `/integrations/{id}` | Remove integration (admin) |

## Analytics

| Method | Path | Description |
|---|---|---|
| GET | `/analytics/overview` | `{total_workflows, total_executions, successful_executions, failed_executions, assigned_tasks, pending_approvals, workflow_success_rate}` |

## Python automation (`/python`)

| Method | Path | Description |
|---|---|---|
| POST | `/python/documents/process` | multipart `file` → `{suffix, size_bytes, sha256, text_preview, metadata}` (pdf/xlsx/csv/json; 25 MB cap) |
| POST | `/python/invoices/extract` | multipart `file` → `{invoice_number, vendor, invoice_date, amount, confidence, text_preview}` |
| POST | `/python/rules/evaluate` | `{rule, context}` → `{matched}` (`${field}` expressions) |

## AI assistant (`/ai`)

| Method | Path | Description |
|---|---|---|
| POST | `/ai/generate-workflow` | `{prompt}` → `{available, detail, draft}` |
| POST | `/ai/explain-workflow` | `{workflow_id}` → `{available, explanation}` |
| POST | `/ai/analyze-execution` | `{execution_id}` → `{available, analysis}` |
| POST | `/ai/suggest-improvements` | `{workflow_id}` → `{available, suggestions}` |

All AI endpoints require auth and currently report `available: false` with a
clear configuration message until an LLM provider credential is configured.

## Error contract

| Status | Meaning |
|---|---|
| 401 | Missing/invalid/expired access token (`Authentication required`, `Invalid or expired token`) |
| 403 | Role insufficient (`Insufficient permissions`) |
| 404 | Not found **or** owned by another organization (tenants are indistinguishable) |
| 409 | Conflict (duplicate email, publish state, missing published version) |
| 422 | Validation error (`detail[].loc`/`msg`) |
| 429 | Rate limited (slowapi on auth endpoints) |
