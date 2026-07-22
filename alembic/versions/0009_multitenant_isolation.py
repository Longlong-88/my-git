"""Phase 4: 多租户数据隔离 - 为所有业务表添加 org_id 列

Revision ID: 0009_multitenant_isolation
Revises: 0008_project_api_keys
Create Date: 2026-07-21

此迁移为以下表添加 org_id 列和外键约束:
    - budgets: 预算表
    - cost_summaries: 成本汇总表
    - daily_aggregates: 日聚合表 (使用复合主键)
    - sessions: 会话表
    - token_usage: Token 使用记录表
    - alert_log: 告警日志表
    - optimization_log: 优化日志表
    - model_router_log: 模型路由日志表
    - tool_events: 工具事件表
    - chat_sessions: 聊天会话表
    - project_tracking: 项目追踪表 (改为 org_id + project_name 复合唯一)

注意事项:
    - 对于现有数据，org_id 将设置为 NULL (因为还没有组织)
    - 添加后，应用层需要确保新数据都有 org_id
    - daily_aggregates 使用复合主键 (date + org_id)
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009_multitenant_isolation"
down_revision: str | Sequence[str] | None = "0008_project_api_keys"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ── budgets: 添加 org_id ─────────────────────────────────────────────────
    with op.batch_alter_table("budgets") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_budgets_org",
            "budgets", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_budgets_org", ["org_id"])

    # ── cost_summaries: 添加 org_id ─────────────────────────────────────────
    with op.batch_alter_table("cost_summaries") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_cost_summaries_org",
            "cost_summaries", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_cost_summaries_org", ["org_id"])

    # ── daily_aggregates: 重构为复合主键 (date + org_id) ────────────────────
    # 步骤 1: 删除旧主键
    with op.batch_alter_table("daily_aggregates") as batch_op:
        batch_op.drop_constraint("pk_daily_aggregates", type_="primary")

    # 步骤 2: 添加 org_id 列
    with op.batch_alter_table("daily_aggregates") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )

    # 步骤 3: 设置现有数据的 org_id 为 NULL 或默认值，然后创建复合主键
    # 注意: SQLite 不支持 ALTER TABLE 直接修改主键，我们需要重建表
    op.execute("""
        CREATE TABLE daily_aggregates_new (
            date DATE NOT NULL,
            org_id INTEGER,
            total_sessions INTEGER NOT NULL DEFAULT 0,
            total_input_tokens INTEGER NOT NULL DEFAULT 0,
            total_output_tokens INTEGER NOT NULL DEFAULT 0,
            total_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            api_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            local_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            dominant_model VARCHAR,
            optimization_savings_rmb FLOAT NOT NULL DEFAULT 0.0,
            avg_tokens_per_session INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (date, org_id),
            FOREIGN KEY (org_id) REFERENCES organizations (id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        INSERT INTO daily_aggregates_new (
            date, org_id, total_sessions, total_input_tokens, total_output_tokens,
            total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model,
            optimization_savings_rmb, avg_tokens_per_session
        )
        SELECT date, NULL, total_sessions, total_input_tokens, total_output_tokens,
               total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model,
               optimization_savings_rmb, avg_tokens_per_session
        FROM daily_aggregates
    """)
    op.execute("DROP TABLE daily_aggregates")
    op.execute("ALTER TABLE daily_aggregates_new RENAME TO daily_aggregates")
    op.create_index("idx_daily_aggregates_org", "daily_aggregates", ["org_id"])
    op.create_index("idx_daily_aggregates_model", "daily_aggregates", ["dominant_model"])

    # ── sessions: 添加 org_id ─────────────────────────────────────────────
    with op.batch_alter_table("sessions") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_sessions_org",
            "sessions", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_sessions_org", ["org_id"])

    # ── token_usage: 添加 org_id ──────────────────────────────────────────
    with op.batch_alter_table("token_usage") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_token_usage_org",
            "token_usage", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_token_usage_org", ["org_id"])

    # ── alert_log: 添加 org_id ────────────────────────────────────────────
    with op.batch_alter_table("alert_log") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_alert_log_org",
            "alert_log", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_alert_log_org", ["org_id"])

    # ── optimization_log: 添加 org_id ──────────────────────────────────────
    with op.batch_alter_table("optimization_log") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_optimization_log_org",
            "optimization_log", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_optimization_log_org", ["org_id"])

    # ── model_router_log: 添加 org_id ──────────────────────────────────────
    with op.batch_alter_table("model_router_log") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_model_router_log_org",
            "model_router_log", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_model_router_log_org", ["org_id"])

    # ── tool_events: 添加 org_id ───────────────────────────────────────────
    with op.batch_alter_table("tool_events") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_tool_events_org",
            "tool_events", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_tool_events_org", ["org_id"])

    # ── chat_sessions: 添加 org_id ─────────────────────────────────────────
    with op.batch_alter_table("chat_sessions") as batch_op:
        batch_op.add_column(
            sa.Column("org_id", sa.Integer(), nullable=True, comment="所属组织 ID")
        )
        batch_op.create_foreign_key(
            "fk_chat_sessions_org",
            "chat_sessions", "organizations",
            ["org_id"], ["id"],
            ondelete="CASCADE"
        )
        batch_op.create_index("idx_chat_sessions_org", ["org_id"])

    # ── project_tracking: 重构为 org_id + project_name 复合唯一 ─────────────
    # 步骤 1: 删除旧的唯一索引
    with op.batch_alter_table("project_tracking") as batch_op:
        # 先尝试删除可能存在的唯一约束
        batch_op.drop_column("project_name")

    # 步骤 2: 重新创建表结构
    op.execute("""
        CREATE TABLE project_tracking_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            org_id INTEGER,
            project_name VARCHAR NOT NULL,
            project_path VARCHAR NOT NULL,
            first_session DATETIME,
            last_session DATETIME,
            total_sessions INTEGER NOT NULL DEFAULT 0,
            total_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            estimated_cost_saved_rmb FLOAT NOT NULL DEFAULT 0.0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (org_id) REFERENCES organizations (id) ON DELETE CASCADE,
            UNIQUE (org_id, project_name)
        )
    """)
    op.execute("""
        INSERT INTO project_tracking_new (
            id, org_id, project_name, project_path, first_session, last_session,
            total_sessions, total_cost_rmb, estimated_cost_saved_rmb, created_at
        )
        SELECT id, NULL, project_name, project_path, first_session, last_session,
               total_sessions, total_cost_rmb, estimated_cost_saved_rmb, created_at
        FROM project_tracking
    """)
    op.execute("DROP TABLE project_tracking")
    op.execute("ALTER TABLE project_tracking_new RENAME TO project_tracking")
    op.create_index("idx_project_tracking_org", "project_tracking", ["org_id"])


def downgrade() -> None:
    # ── project_tracking: 恢复旧结构 ───────────────────────────────────────
    op.execute("""
        CREATE TABLE project_tracking_old (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_name VARCHAR NOT NULL UNIQUE,
            project_path VARCHAR NOT NULL,
            first_session DATETIME,
            last_session DATETIME,
            total_sessions INTEGER NOT NULL DEFAULT 0,
            total_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            estimated_cost_saved_rmb FLOAT NOT NULL DEFAULT 0.0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    op.execute("""
        INSERT INTO project_tracking_old (
            id, project_name, project_path, first_session, last_session,
            total_sessions, total_cost_rmb, estimated_cost_saved_rmb, created_at
        )
        SELECT id, project_name, project_path, first_session, last_session,
               total_sessions, total_cost_rmb, estimated_cost_saved_rmb, created_at
        FROM project_tracking
    """)
    op.execute("DROP TABLE project_tracking")
    op.execute("ALTER TABLE project_tracking_old RENAME TO project_tracking")

    # ── chat_sessions: 删除 org_id ─────────────────────────────────────────
    with op.batch_alter_table("chat_sessions") as batch_op:
        batch_op.drop_index("idx_chat_sessions_org")
        batch_op.drop_constraint("fk_chat_sessions_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── tool_events: 删除 org_id ───────────────────────────────────────────
    with op.batch_alter_table("tool_events") as batch_op:
        batch_op.drop_index("idx_tool_events_org")
        batch_op.drop_constraint("fk_tool_events_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── model_router_log: 删除 org_id ───────────────────────────────────────
    with op.batch_alter_table("model_router_log") as batch_op:
        batch_op.drop_index("idx_model_router_log_org")
        batch_op.drop_constraint("fk_model_router_log_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── optimization_log: 删除 org_id ────────────────────────────────────────
    with op.batch_alter_table("optimization_log") as batch_op:
        batch_op.drop_index("idx_optimization_log_org")
        batch_op.drop_constraint("fk_optimization_log_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── alert_log: 删除 org_id ──────────────────────────────────────────────
    with op.batch_alter_table("alert_log") as batch_op:
        batch_op.drop_index("idx_alert_log_org")
        batch_op.drop_constraint("fk_alert_log_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── token_usage: 删除 org_id ────────────────────────────────────────────
    with op.batch_alter_table("token_usage") as batch_op:
        batch_op.drop_index("idx_token_usage_org")
        batch_op.drop_constraint("fk_token_usage_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── sessions: 删除 org_id ───────────────────────────────────────────────
    with op.batch_alter_table("sessions") as batch_op:
        batch_op.drop_index("idx_sessions_org")
        batch_op.drop_constraint("fk_sessions_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── daily_aggregates: 恢复旧结构 ─────────────────────────────────────────
    op.execute("""
        CREATE TABLE daily_aggregates_old (
            date DATE PRIMARY KEY,
            total_sessions INTEGER NOT NULL DEFAULT 0,
            total_input_tokens INTEGER NOT NULL DEFAULT 0,
            total_output_tokens INTEGER NOT NULL DEFAULT 0,
            total_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            api_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            local_cost_rmb FLOAT NOT NULL DEFAULT 0.0,
            dominant_model VARCHAR,
            optimization_savings_rmb FLOAT NOT NULL DEFAULT 0.0,
            avg_tokens_per_session INTEGER NOT NULL DEFAULT 0
        )
    """)
    op.execute("""
        INSERT INTO daily_aggregates_old (
            date, total_sessions, total_input_tokens, total_output_tokens,
            total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model,
            optimization_savings_rmb, avg_tokens_per_session
        )
        SELECT date, total_sessions, total_input_tokens, total_output_tokens,
               total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model,
               optimization_savings_rmb, avg_tokens_per_session
        FROM daily_aggregates
    """)
    op.execute("DROP TABLE daily_aggregates")
    op.execute("ALTER TABLE daily_aggregates_old RENAME TO daily_aggregates")
    op.create_index("idx_daily_aggregates_model", "daily_aggregates", ["dominant_model"])

    # ── cost_summaries: 删除 org_id ─────────────────────────────────────────
    with op.batch_alter_table("cost_summaries") as batch_op:
        batch_op.drop_index("idx_cost_summaries_org")
        batch_op.drop_constraint("fk_cost_summaries_org", type_="foreignkey")
        batch_op.drop_column("org_id")

    # ── budgets: 删除 org_id ───────────────────────────────────────────────
    with op.batch_alter_table("budgets") as batch_op:
        batch_op.drop_index("idx_budgets_org")
        batch_op.drop_constraint("fk_budgets_org", type_="foreignkey")
        batch_op.drop_column("org_id")
