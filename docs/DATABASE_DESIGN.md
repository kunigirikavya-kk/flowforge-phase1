# Database Design

PostgreSQL is the authoritative persistent store. The existing `flowforge_postgres` volume is retained.

Core tenant entities are organizations and users, with organization memberships and department memberships. Existing Phase 1 workflows are assigned to the designated default organization by migration `001_phase2`.

Workflow definitions are authoritative JSON graphs stored on workflows and immutable published workflow versions. Executions reference exact published versions. Tasks, approvals, notifications, integrations and audit-related state use foreign keys and UTC timestamps.
