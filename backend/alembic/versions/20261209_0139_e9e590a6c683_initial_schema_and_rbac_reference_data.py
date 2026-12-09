"""initial schema and rbac reference data

Revision ID: e9e590a6c683
Revises:
Create Date: 2026-12-09 01:39:41.717237+00:00

Creates every table from docs/SPEC.md "Data model" and inserts the RBAC reference data
(roles, permissions, grants) from the SPEC "RBAC" table.

Reference data values are FROZEN here on purpose: this file must never import app code.
Keep app/access/permissions.py in step with it; a test compares the two.

Hand edits after autogenerate:
- users.role -> roles.code FK: autogenerate put it inline in create_table('users'), where
  use_alter is ignored and roles does not exist yet. It is added with create_foreign_key
  after roles exists and the reference data is in, and dropped first on downgrade.
- Tables reordered: users, roles, permissions, role_permissions, reference data, then the
  project tables.
- Reference data inserts (bulk_insert with frozen UUIDs).
- CHECK constraints and server_defaults were checked: autogenerate emitted all of them.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e9e590a6c683"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# --- Frozen reference data -------------------------------------------------------------------

ROLES = [
    {
        "id": "3ec4e3cc-239c-41be-adcf-93372b32ec50",
        "code": "ADMIN",
        "name": "Administrator",
        "description": "Sees every project; assigns managers and adds members anywhere.",
    },
    {
        "id": "eda0319d-e014-49ca-96db-637d645a2ee6",
        "code": "PM",
        "name": "Project manager",
        "description": "Creates and manages projects; adds members to projects they manage.",
    },
    {
        "id": "b83d87bd-0c94-45dc-8d7a-40a84b89b013",
        "code": "MEMBER",
        "name": "Member",
        "description": "Logs time on the projects they are assigned to.",
    },
]

PERMISSIONS = [
    {
        "id": "7b60934f-567e-4069-bde5-3d733d421d11",
        "code": "project.view_all",
        "description": "See every project, not only created, managed or assigned ones.",
    },
    {
        "id": "a0086113-e2a8-45f5-a935-ee5a53745677",
        "code": "project.create",
        "description": "Create a project.",
    },
    {
        "id": "2975cbbb-fe69-452e-9ca0-5d1b9609e499",
        "code": "project.assign_manager",
        "description": "Assign a project's manager.",
    },
    {
        "id": "b4abc55f-cfcd-4838-afb1-9d96d3bed09b",
        "code": "project.add_member.any",
        "description": "Add members to any visible project.",
    },
    {
        "id": "05d4266f-6229-4ef6-af50-a80ae820c635",
        "code": "project.add_member.managed",
        "description": "Add members to projects you manage.",
    },
    {
        "id": "d5f3f969-d9eb-4a9b-8156-743cb72516a7",
        "code": "project.be_manager",
        "description": "May be assigned as a project manager; a creator becomes its manager.",
    },
    {
        "id": "9a5b07db-f28a-4bf1-975e-2f9f76d3eba1",
        "code": "user.list",
        "description": "List users.",
    },
    {
        "id": "8ef0ad15-67cb-4211-9bb8-68b79ac9f7be",
        "code": "time.log",
        "description": "Log time (still only on projects you are a member of).",
    },
    {
        "id": "2cb3c73f-25ad-4969-8818-0a63d1d6b10d",
        "code": "assistant.ask",
        "description": "Ask the AI assistant.",
    },
]

# (grant id, role code, permission code): exactly the SPEC "RBAC" table.
GRANTS = [
    # ADMIN: 7
    ("45f520a6-67d6-466b-bef3-f1254a3aa37b", "ADMIN", "project.view_all"),
    ("31336183-7104-442e-af62-9686f298add5", "ADMIN", "project.create"),
    ("bcc78a7c-cff4-43e8-ab98-1c86ef938f5f", "ADMIN", "project.assign_manager"),
    ("ae02419d-65d3-4bd0-af65-afc13ae6cb0e", "ADMIN", "project.add_member.any"),
    ("69c8176c-479a-48ef-9f0e-9ecd0eaa6a88", "ADMIN", "user.list"),
    ("6050da64-e4d0-4440-bb07-014437160dc0", "ADMIN", "time.log"),
    ("bce307ae-dc9f-4e5b-9fae-101c0fa04239", "ADMIN", "assistant.ask"),
    # PM: 6
    ("192468c1-2c3f-4891-93f2-796ca56e9b4c", "PM", "project.create"),
    ("43fc67b2-0236-45e6-ba34-eec448aecaed", "PM", "project.add_member.managed"),
    ("d17125ed-30b3-4479-bd6f-6c0674abd510", "PM", "project.be_manager"),
    ("19bd4ed9-e48f-49bf-ae59-73041febe921", "PM", "user.list"),
    ("aaffa04a-3f7b-4646-a000-1bb583f7e1f2", "PM", "time.log"),
    ("599fa195-4990-4357-944c-b38a9332fb14", "PM", "assistant.ask"),
    # MEMBER: 2
    ("9c0d4ddd-c3da-463a-b91b-308847647469", "MEMBER", "time.log"),
    ("4f930606-d281-4d9d-90a7-4c2a42c039f5", "MEMBER", "assistant.ask"),
]


def _audit_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("created_by_id", sa.UUID(), nullable=True),
        sa.Column("updated_by_id", sa.UUID(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    ]


def _audit_fks(table: str) -> list[sa.ForeignKeyConstraint]:
    return [
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f(f"fk_{table}_created_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            name=op.f(f"fk_{table}_updated_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    ]


def upgrade() -> None:
    # --- users (FK to roles.code is added further down, once roles exists) -------------------
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        *_audit_columns(),
        *_audit_fks("users"),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )

    # --- RBAC tables ---------------------------------------------------------------------------
    op.create_table(
        "roles",
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *_audit_columns(),
        *_audit_fks("roles"),
        sa.UniqueConstraint("code", name=op.f("uq_roles_code")),
    )
    op.create_table(
        "permissions",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *_audit_columns(),
        *_audit_fks("permissions"),
        sa.UniqueConstraint("code", name=op.f("uq_permissions_code")),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.UUID(), nullable=False),
        sa.Column("permission_id", sa.UUID(), nullable=False),
        *_audit_columns(),
        *_audit_fks("role_permissions"),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name=op.f("fk_role_permissions_role_id_roles")
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permissions.id"],
            name=op.f("fk_role_permissions_permission_id_permissions"),
        ),
        sa.UniqueConstraint(
            "role_id", "permission_id", name=op.f("uq_role_permissions_role_id")
        ),
    )

    # --- Reference data: before any user can reference a role ---------------------------------
    roles_t = sa.table(
        "roles",
        sa.column("id", sa.UUID()),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
    )
    permissions_t = sa.table(
        "permissions",
        sa.column("id", sa.UUID()),
        sa.column("code", sa.String()),
        sa.column("description", sa.Text()),
    )
    grants_t = sa.table(
        "role_permissions",
        sa.column("id", sa.UUID()),
        sa.column("role_id", sa.UUID()),
        sa.column("permission_id", sa.UUID()),
    )
    role_ids = {r["code"]: r["id"] for r in ROLES}
    permission_ids = {p["code"]: p["id"] for p in PERMISSIONS}

    op.bulk_insert(roles_t, ROLES)
    op.bulk_insert(permissions_t, PERMISSIONS)
    op.bulk_insert(
        grants_t,
        [
            {"id": gid, "role_id": role_ids[role], "permission_id": permission_ids[perm]}
            for gid, role, perm in GRANTS
        ],
    )

    # --- users.role -> roles.code (the use_alter FK) ----------------------------------------
    op.create_foreign_key(
        op.f("fk_users_role_roles"), "users", "roles", ["role"], ["code"]
    )

    # --- Projects, members, time entries -------------------------------------------------------
    op.create_table(
        "projects",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("client_name", sa.String(length=200), nullable=False),
        sa.Column("monthly_hour_cap", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("manager_id", sa.UUID(), nullable=True),
        *_audit_columns(),
        *_audit_fks("projects"),
        sa.CheckConstraint(
            "monthly_hour_cap > 0", name=op.f("ck_projects_monthly_hour_cap_positive")
        ),
        sa.ForeignKeyConstraint(
            ["manager_id"],
            ["users.id"],
            name=op.f("fk_projects_manager_id_users"),
            ondelete="SET NULL",
        ),
    )
    op.create_table(
        "project_members",
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        *_audit_columns(),
        *_audit_fks("project_members"),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name=op.f("fk_project_members_project_id_projects")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_project_members_user_id_users")
        ),
        sa.UniqueConstraint("project_id", "user_id", name=op.f("uq_project_members_project_id")),
    )
    op.create_table(
        "time_entries",
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("hours", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        *_audit_columns(),
        *_audit_fks("time_entries"),
        sa.CheckConstraint("hours > 0 AND hours <= 24", name=op.f("ck_time_entries_hours_range")),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name=op.f("fk_time_entries_project_id_projects")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_time_entries_user_id_users")
        ),
    )
    op.create_index(
        "ix_time_entries_project_date", "time_entries", ["project_id", "date"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_time_entries_project_date", table_name="time_entries")
    op.drop_table("time_entries")
    op.drop_table("project_members")
    op.drop_table("projects")
    op.drop_constraint(op.f("fk_users_role_roles"), "users", type_="foreignkey")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("users")
