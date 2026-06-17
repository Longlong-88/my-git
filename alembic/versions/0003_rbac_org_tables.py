"""添加 RBAC 多租户组织表 — organizations / organization_members / projects / invitations

同时为 users 表添加 last_active_org_id 列。

Revision ID: 0003
Revises: 0002 (auth tables)
Create Date: 2026-06-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """创建组织/成员/项目/邀请表, 并为 users 表添加组织外键。"""

    # ── organizations ────────────────────────────────────────────────────────
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False, comment="组织名称"),
        sa.Column("slug", sa.String(100), nullable=False, comment="URL 友好标识符"),
        sa.Column("description", sa.Text(), nullable=True, comment="组织描述"),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("max_members", sa.Integer(), server_default=sa.text("50"), nullable=False),
        sa.Column("max_projects", sa.Integer(), server_default=sa.text("200"), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_organizations_name", "organizations", ["name"], unique=True)
    op.create_index("idx_organizations_slug", "organizations", ["slug"], unique=True)

    # ── organization_members ─────────────────────────────────────────────────
    op.create_table(
        "organization_members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("org_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(20), server_default=sa.text("'viewer'"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("joined_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("invited_by", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["invited_by"], ["users.id"]),
    )
    op.create_index("idx_org_members_user_org", "organization_members",
                     ["user_id", "org_id"], unique=True)
    op.create_index("idx_org_members_org", "organization_members", ["org_id"])
    op.create_index("idx_org_members_user", "organization_members", ["user_id"])

    # ── projects ─────────────────────────────────────────────────────────────
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("org_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("path", sa.String(500), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("total_sessions", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_cost_rmb", sa.Float(), server_default=sa.text("0.0"), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
    )
    op.create_index("idx_projects_org", "projects", ["org_id"])
    op.create_index("idx_projects_name_org", "projects", ["name", "org_id"], unique=True)
    op.create_index("idx_projects_slug_org", "projects", ["slug", "org_id"], unique=True)

    # ── invitations ──────────────────────────────────────────────────────────
    op.create_table(
        "invitations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("org_id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), server_default=sa.text("'viewer'"), nullable=False),
        sa.Column("token", sa.String(128), nullable=False),
        sa.Column("status", sa.String(20), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("invited_by", sa.Integer(), nullable=False),
        sa.Column("accepted_by", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("accepted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["invited_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["accepted_by"], ["users.id"]),
    )
    op.create_index("idx_invitations_email_org", "invitations", ["email", "org_id"])
    op.create_index("idx_invitations_token", "invitations", ["token"], unique=True)
    op.create_index("idx_invitations_status", "invitations", ["status"])

    # ── users.last_active_org_id ─────────────────────────────────────────────
    op.add_column(
        "users",
        sa.Column(
            "last_active_org_id", sa.Integer(), nullable=True,
            comment="用户上次活跃的组织 ID",
        ),
    )
    op.create_foreign_key(
        "fk_users_last_active_org",
        "users", "organizations",
        ["last_active_org_id"], ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """回滚 RBAC 组织表。"""
    op.drop_constraint("fk_users_last_active_org", "users", type_="foreignkey")
    op.drop_column("users", "last_active_org_id")
    op.drop_table("invitations")
    op.drop_table("projects")
    op.drop_table("organization_members")
    op.drop_table("organizations")
