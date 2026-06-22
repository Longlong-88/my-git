"""Phase 3: 订阅计划 + 用户订阅 + License Key + 邮箱验证

Revision ID: phase3_commercialization
Revises: 0005_composite_indexes, 029f662383a6
Create Date: 2026-06-22

此迁移新增:
    - subscription_plans: 订阅计划定义表
    - user_subscriptions: 用户订阅关联表
    - license_keys: 私有化部署许可证表
    - 在 users 表添加 email_verified 字段
    - 预置 4 个订阅计划 (free/pro/team/enterprise)
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0006_subscription_and_license"
down_revision: Union[str, tuple[str, ...]] = ("0005_composite_indexes", "029f662383a6")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── subscription_plans ──────────────────────────────────────────────────
    op.create_table(
        "subscription_plans",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("plan_id", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_en", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("monthly_price_rmb", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("annual_price_rmb", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(10), server_default=sa.text("'CNY'"), nullable=False),
        sa.Column("max_projects", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("max_models", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("data_retention_days", sa.Integer(), server_default=sa.text("7"), nullable=False),
        sa.Column("max_members", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("has_rbac", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("has_budget_approval", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("has_sso", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("has_private_deploy", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("has_sla", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("has_priority_support", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("has_advanced_reports", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id"),
    )
    op.create_index("ix_subscription_plans_plan_id", "subscription_plans", ["plan_id"])

    # ── 预置 4 个订阅计划 ────────────────────────────────────────────────────
    plans = [
        {
            "plan_id": "free", "name": "免费版", "name_en": "Free",
            "description": "个人开发者免费版 — 1 项目 / 3 模型 / 7 天数据保留",
            "monthly_price_rmb": 0, "annual_price_rmb": 0,
            "max_projects": 1, "max_models": 3, "data_retention_days": 7, "max_members": 1,
            "has_rbac": False, "has_budget_approval": False,
            "has_sso": False, "has_private_deploy": False,
            "has_sla": False, "has_priority_support": False, "has_advanced_reports": False,
            "sort_order": 0,
        },
        {
            "plan_id": "pro", "name": "专业版", "name_en": "Pro",
            "description": "专业版 ¥99/月 — 10 项目 / 无限模型 / 90 天保留 / Slack 告警 / 邮件报告",
            "monthly_price_rmb": 99, "annual_price_rmb": 950,
            "max_projects": 10, "max_models": -1, "data_retention_days": 90, "max_members": 5,
            "has_rbac": False, "has_budget_approval": False,
            "has_sso": False, "has_private_deploy": False,
            "has_sla": False, "has_priority_support": False, "has_advanced_reports": True,
            "sort_order": 1,
        },
        {
            "plan_id": "team", "name": "团队版", "name_en": "Team",
            "description": "团队版 ¥499/月 — 50 项目 / RBAC 权限 / 预算审批流 / 优先支持",
            "monthly_price_rmb": 499, "annual_price_rmb": 4790,
            "max_projects": 50, "max_models": -1, "data_retention_days": 180, "max_members": 20,
            "has_rbac": True, "has_budget_approval": True,
            "has_sso": False, "has_private_deploy": False,
            "has_sla": True, "has_priority_support": True, "has_advanced_reports": True,
            "sort_order": 2,
        },
        {
            "plan_id": "enterprise", "name": "企业版", "name_en": "Enterprise",
            "description": "企业版 ¥2,999/月 — 无限项目 / SSO / 私有化部署 / 专属客服 / SLA 99.9%",
            "monthly_price_rmb": 2999, "annual_price_rmb": 28790,
            "max_projects": -1, "max_models": -1, "data_retention_days": -1, "max_members": -1,
            "has_rbac": True, "has_budget_approval": True,
            "has_sso": True, "has_private_deploy": True,
            "has_sla": True, "has_priority_support": True, "has_advanced_reports": True,
            "sort_order": 3,
        },
    ]

    plans_table = sa.table(
        "subscription_plans",
        sa.column("plan_id", sa.String),
        sa.column("name", sa.String),
        sa.column("name_en", sa.String),
        sa.column("description", sa.Text),
        sa.column("monthly_price_rmb", sa.Float),
        sa.column("annual_price_rmb", sa.Float),
        sa.column("max_projects", sa.Integer),
        sa.column("max_models", sa.Integer),
        sa.column("data_retention_days", sa.Integer),
        sa.column("max_members", sa.Integer),
        sa.column("has_rbac", sa.Boolean),
        sa.column("has_budget_approval", sa.Boolean),
        sa.column("has_sso", sa.Boolean),
        sa.column("has_private_deploy", sa.Boolean),
        sa.column("has_sla", sa.Boolean),
        sa.column("has_priority_support", sa.Boolean),
        sa.column("has_advanced_reports", sa.Boolean),
        sa.column("sort_order", sa.Integer),
    )
    op.bulk_insert(plans_table, plans)

    # ── user_subscriptions ───────────────────────────────────────────────────
    op.create_table(
        "user_subscriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), server_default=sa.text("'active'"), nullable=False),
        sa.Column("started_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("current_period_start", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("current_period_end", sa.DateTime(), nullable=False),
        sa.Column("canceled_at", sa.DateTime(), nullable=True),
        sa.Column("trial_end", sa.DateTime(), nullable=True),
        sa.Column("payment_provider", sa.String(50), nullable=True),
        sa.Column("external_subscription_id", sa.String(255), nullable=True),
        sa.Column("external_customer_id", sa.String(255), nullable=True),
        sa.Column("project_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("model_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("auto_renew", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["subscription_plans.plan_id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_user_subscriptions_user_id", "user_subscriptions", ["user_id"])

    # ── license_keys ─────────────────────────────────────────────────────────
    op.create_table(
        "license_keys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("license_key", sa.String(1024), nullable=False),
        sa.Column("customer_name", sa.String(200), nullable=False),
        sa.Column("customer_email", sa.String(255), nullable=False),
        sa.Column("customer_company", sa.String(200), nullable=True),
        sa.Column("issued_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("revoke_reason", sa.String(500), nullable=True),
        sa.Column("max_projects", sa.Integer(), server_default=sa.text("-1"), nullable=False),
        sa.Column("max_models", sa.Integer(), server_default=sa.text("-1"), nullable=False),
        sa.Column("max_users", sa.Integer(), server_default=sa.text("-1"), nullable=False),
        sa.Column("bound_domains", sa.Text(), nullable=True),
        sa.Column("bound_ips", sa.Text(), nullable=True),
        sa.Column("max_installations", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("has_advanced_analytics", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("has_auto_optimization", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("has_rbac", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("has_sso", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("has_api_access", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("license_key"),
    )
    op.create_index("ix_license_keys_license_key", "license_keys", ["license_key"])

    # ── users: 添加 email_verified 字段 ──────────────────────────────────────
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("email_verified", sa.Boolean(), server_default=sa.text("0"), comment="邮箱是否已验证")
        )


def downgrade() -> None:
    op.drop_table("user_subscriptions")
    op.drop_table("license_keys")
    op.drop_table("subscription_plans")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("email_verified")
