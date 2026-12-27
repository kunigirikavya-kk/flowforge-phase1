"""Workflow organization indexes.

Revision ID: 002_workflow_indexes
Revises: 001_phase2
"""
from alembic import op
from sqlalchemy import inspect

revision = "002_workflow_indexes"
down_revision = "001_phase2"
branch_labels = None
depends_on = None

def upgrade() -> None:
    inspector = inspect(op.get_bind())
    # On fresh databases the workflows table is created by 003; skip here.
    if "workflows" not in inspector.get_table_names():
        return
    indexes = {item["name"] for item in inspector.get_indexes("workflows")}
    if "ix_workflows_organization_id" not in indexes:
        op.create_index("ix_workflows_organization_id", "workflows", ["organization_id"])
    if "ix_workflows_department_id" not in indexes:
        op.create_index("ix_workflows_department_id", "workflows", ["department_id"])

def downgrade() -> None:
    op.drop_index("ix_workflows_department_id", table_name="workflows")
    op.drop_index("ix_workflows_organization_id", table_name="workflows")
