"""Phase 2 baseline: auth and organization schema.

Revision ID: 001_phase2
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "001_phase2"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    if "organizations" not in tables:
        op.create_table(
            "organizations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("slug", sa.String(length=150), nullable=False),
            sa.Column("settings_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=True)

    if "departments" not in tables:
        op.create_table(
            "departments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "name", name="uq_department_name"),
        )
        op.create_index("ix_departments_organization_id", "departments", ["organization_id"])

    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("full_name", sa.String(length=150), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False, server_default="employee"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=True),
            sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)
        op.create_index("ix_users_organization_id", "users", ["organization_id"])

    for table_name, create in (
        ("organization_memberships", lambda: op.create_table(
            "organization_memberships",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False, server_default="employee"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "user_id", name="uq_org_membership"),
        )),
        ("department_memberships", lambda: op.create_table(
            "department_memberships",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("is_manager", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.UniqueConstraint("department_id", "user_id", name="uq_department_membership"),
        )),
    ):
        if table_name not in inspector.get_table_names():
            create()

    if "invitations" not in inspector.get_table_names():
        op.create_table(
            "invitations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "refresh_tokens" not in inspector.get_table_names():
        op.create_table(
            "refresh_tokens",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("replaced_by_hash", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "password_reset_tokens" not in inspector.get_table_names():
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "workflows" in inspector.get_table_names():
        workflow_columns = {column["name"] for column in inspector.get_columns("workflows")}
        for name, column in (
            ("organization_id", sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=True)),
            ("created_by_id", sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True)),
            ("department_id", sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=True)),
            ("category", sa.Column("category", sa.String(length=100), nullable=True)),
            ("graph_json", sa.Column("graph_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'"))),
            ("tags", sa.Column("tags", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))),
        ):
            if name not in workflow_columns:
                op.add_column("workflows", column)
        op.execute("""
            INSERT INTO organizations (name, slug, settings_json, created_at, updated_at)
            SELECT 'Default Organization', 'default-organization', '{}'::json, now(), now()
            WHERE NOT EXISTS (SELECT 1 FROM organizations WHERE slug = 'default-organization')
        """)
        op.execute("""
            UPDATE workflows
            SET organization_id = (SELECT id FROM organizations WHERE slug = 'default-organization')
            WHERE organization_id IS NULL
        """)

def downgrade() -> None:
    # Phase 2 migration is deliberately non-destructive. Downgrade only a compatibility version,
    # never deleting existing organizations or workflows.
    pass
