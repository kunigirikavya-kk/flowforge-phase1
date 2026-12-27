"""Platform baseline: workflow, execution, operations and integration tables.

Creates the tables that historically came from Phase 1's metadata.create_all
so a fresh production database (Railway, Render, any cloud Postgres) gets the
complete schema from migrations alone. All steps are guarded, so databases
that already have these tables are untouched.

Revision ID: 003_platform
Revises: 002_workflow_indexes
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "003_platform"
down_revision = "002_workflow_indexes"
branch_labels = None
depends_on = None


def _tables() -> set[str]:
    return set(inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    if "workflows" not in _tables():
        op.create_table(
            "workflows",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=True),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=True),
            sa.Column("category", sa.String(length=100), nullable=True),
            sa.Column("graph_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("tags", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_workflows_organization_id", "workflows", ["organization_id"])
        op.create_index("ix_workflows_department_id", "workflows", ["department_id"])

    if "workflow_versions" not in _tables():
        op.create_table(
            "workflow_versions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id"), nullable=False),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("graph_json", sa.JSON(), nullable=False),
            sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("workflow_id", "version", name="uq_workflow_version"),
        )
        op.create_index("ix_workflow_versions_workflow_id", "workflow_versions", ["workflow_id"])
        op.create_index("ix_workflow_versions_organization_id", "workflow_versions", ["organization_id"])

    if "workflow_executions" not in _tables():
        op.create_table(
            "workflow_executions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id"), nullable=False),
            sa.Column("workflow_version_id", sa.Integer(), sa.ForeignKey("workflow_versions.id"), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
            sa.Column("trigger_type", sa.String(length=30), nullable=False, server_default="manual"),
            sa.Column("context_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("error", sa.Text(), nullable=True),
            sa.Column("idempotency_key", sa.String(length=100), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        for column in ("organization_id", "workflow_id", "workflow_version_id"):
            op.create_index(f"ix_workflow_executions_{column}", "workflow_executions", [column])

    if "node_executions" not in _tables():
        op.create_table(
            "node_executions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id"), nullable=False),
            sa.Column("node_id", sa.String(length=100), nullable=False),
            sa.Column("node_type", sa.String(length=50), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("input_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("output_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("error", sa.Text(), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_node_executions_organization_id", "node_executions", ["organization_id"])
        op.create_index("ix_node_executions_execution_id", "node_executions", ["execution_id"])

    if "tasks" not in _tables():
        op.create_table(
            "tasks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("priority", sa.String(length=20), nullable=False, server_default="medium"),
            sa.Column("assignee_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id"), nullable=True),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_tasks_organization_id", "tasks", ["organization_id"])
        op.create_index("ix_tasks_assignee_id", "tasks", ["assignee_id"])

    if "approvals" not in _tables():
        op.create_table(
            "approvals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id"), nullable=False),
            sa.Column("node_id", sa.String(length=100), nullable=False),
            sa.Column("approver_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("comments", sa.Text(), nullable=True),
            sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_approvals_organization_id", "approvals", ["organization_id"])
        op.create_index("ix_approvals_execution_id", "approvals", ["execution_id"])

    if "notifications" not in _tables():
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_notifications_organization_id", "notifications", ["organization_id"])
        op.create_index("ix_notifications_user_id", "notifications", ["user_id"])

    if "workflow_templates" not in _tables():
        op.create_table(
            "workflow_templates",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("category", sa.String(length=100), nullable=False),
            sa.Column("graph_json", sa.JSON(), nullable=False),
            sa.Column("instructions", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "integrations" not in _tables():
        op.create_table(
            "integrations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("integration_type", sa.String(length=50), nullable=False),
            sa.Column("config_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_integrations_organization_id", "integrations", ["organization_id"])


def downgrade() -> None:
    # Deliberately non-destructive: platform data is preserved.
    pass
