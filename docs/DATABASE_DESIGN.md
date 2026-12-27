# Database Design

PostgreSQL is the authoritative persistent store in production; SQLite is used
by the test suite and the E2E smoke run. The existing `flowforge_postgres`
volume is retained — schema changes go through Alembic, never through volume
resets.

Migrations: `backend/alembic/versions/`
- `001_phase2_baseline` — full schema baseline; assigns existing Phase 1
  workflows to the designated default organization.
- `002_workflow_indexes` — indexes on workflow/execution foreign keys and
  status columns.

## Entity overview

```
organizations 1─* users                  (multi-tenant root; every row below carries organization_id)
organizations 1─* organization_memberships
organizations 1─* departments ─* department_memberships
organizations 1─* workflows ─1─* workflow_versions        (immutable graph_json)
                          └─1─* workflow_executions ─1─* node_executions
                                                └─1─* approvals
organizations 1─* tasks                    (assignee → users)
organizations 1─* notifications            (recipient → users)
organizations 1─* integrations             (config_json with secrets masked)
organizations 1─* workflow_templates
organizations 1─* invitations              (token_hash, single-use, expiry)
users          1─* refresh_tokens          (token_hash, rotation chain, revoked_at)
users          1─* password_reset_tokens   (token_hash, used_at)
```

## Key columns and invariants

| Table | Invariant |
|---|---|
| `workflows` | `graph_json` is the working draft; `status` in draft/active/paused/archived |
| `workflow_versions` | unique (`workflow_id`, `version`); `graph_json` immutable once published |
| `workflow_executions` | references the exact `workflow_version_id`; `idempotency_key` unique per (organization, workflow); statuses queued/running/waiting/completed/failed/cancelled |
| `node_executions` | one row per node per execution: `input_json`, `output_json`, `error`, timing |
| `approvals` | one pending row per waiting node; row-locked on decision; decision resumes execution |
| `tasks` | `priority` in low/medium/high; `assignee_id` nullable |
| `refresh_tokens` | only SHA-256 hashes at rest; `replaced_by_hash` forms the rotation chain; `revoked_at` set on logout/reset/reuse |
| `password_reset_tokens` | single-use (`used_at`), hashed, 1-hour expiry; resets revoke all refresh tokens |
| `invitations` | hashed token, unique per org+email, 7-day expiry, `accepted_at` marks redemption |

## Conventions

- All timestamps are UTC (`DateTime(timezone=True)`).
- JSON columns (`graph_json`, `context_json`, `output_json`, `config_json`)
  hold structured payloads validated at the application boundary.
- Tenant isolation: every query filters by the caller's `organization_id`;
  cross-tenant reads return 404.
