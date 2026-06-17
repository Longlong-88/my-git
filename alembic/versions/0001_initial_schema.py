"""initial_schema

Revision ID: 0001
Revises: None
Create Date: 2026-06-02

Creates all 11 tables + 8 indexes for the AI Cost Control Expert application.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── sessions ──────────────────────────────────────────────────────────
    op.create_table(
        "sessions",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("project_name", sa.String(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default=sa.text("'active'")),
        sa.Column("model_used", sa.String(), nullable=False, server_default=sa.text("'deepseek-v4-flash'")),
        sa.Column("cwd", sa.String(), nullable=True),
        sa.Column("transcript_path", sa.String(), nullable=True),
    )
    op.create_index("idx_sessions_project", "sessions", ["project_name"])

    # ── tool_events ───────────────────────────────────────────────────────
    op.create_table(
        "tool_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("tool_name", sa.String(), nullable=False),
        sa.Column("tool_input_size", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("tool_result_size", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("estimated_input_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("estimated_result_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("event_type", sa.String(), nullable=False, server_default=sa.text("'post'")),
        sa.Column("timestamp", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_tool_events_session", "tool_events", ["session_id"])

    # ── token_usage ───────────────────────────────────────────────────────
    op.create_table(
        "token_usage",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("cache_hit_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("cache_write_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("estimated", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("cost_input", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("cost_output", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("cost_total", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("recorded_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_token_usage_session", "token_usage", ["session_id"])

    # ── cost_summaries ────────────────────────────────────────────────────
    op.create_table(
        "cost_summaries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(), sa.ForeignKey("sessions.id"), unique=True, nullable=False),
        sa.Column("project_name", sa.String(), nullable=True),
        sa.Column("model", sa.String(), nullable=True),
        sa.Column("total_input_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_output_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_cache_hit_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("local_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("api_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("tool_calls_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("duration_minutes", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("tokens_per_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_cost_summaries_project", "cost_summaries", ["project_name"])

    # ── optimization_rules ────────────────────────────────────────────────
    op.create_table(
        "optimization_rules",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("rule_name", sa.String(), unique=True, nullable=False),
        sa.Column("rule_type", sa.String(), nullable=False),
        sa.Column("condition_sql", sa.String(), nullable=True),
        sa.Column("threshold", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("suggestion", sa.String(), nullable=False),
        sa.Column("severity", sa.String(), nullable=False, server_default=sa.text("'medium'")),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("last_triggered", sa.DateTime(), nullable=True),
    )

    # ── optimization_log ──────────────────────────────────────────────────
    op.create_table(
        "optimization_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("rule_id", sa.Integer(), sa.ForeignKey("optimization_rules.id"), nullable=True),
        sa.Column("session_id", sa.String(), sa.ForeignKey("sessions.id"), nullable=True),
        sa.Column("detected_pattern", sa.String(), nullable=True),
        sa.Column("affected_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("potential_savings_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("was_applied", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("applied_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_optimization_log_session", "optimization_log", ["session_id"])

    # ── daily_aggregates ──────────────────────────────────────────────────
    op.create_table(
        "daily_aggregates",
        sa.Column("date", sa.Date(), primary_key=True),
        sa.Column("total_sessions", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_input_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_output_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("api_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("local_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("dominant_model", sa.String(), nullable=True),
        sa.Column("optimization_savings_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("avg_tokens_per_session", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )

    # ── project_tracking ──────────────────────────────────────────────────
    op.create_table(
        "project_tracking",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_name", sa.String(), unique=True, nullable=False),
        sa.Column("project_path", sa.String(), nullable=False),
        sa.Column("first_session", sa.DateTime(), nullable=True),
        sa.Column("last_session", sa.DateTime(), nullable=True),
        sa.Column("total_sessions", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("estimated_cost_saved_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ── model_router_log ──────────────────────────────────────────────────
    op.create_table(
        "model_router_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(), nullable=True),
        sa.Column("prompt_snippet", sa.String(), nullable=True),
        sa.Column("prompt_length", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("complexity_score", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("selected_model", sa.String(), nullable=False),
        sa.Column("decision_reason", sa.String(), nullable=True),
        sa.Column("would_have_cost_rmb_if_v4", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("actual_estimated_cost_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("routed_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ── budgets ───────────────────────────────────────────────────────────
    op.create_table(
        "budgets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(), unique=True, nullable=False),
        sa.Column("project_name", sa.String(), nullable=True),
        sa.Column("monthly_limit_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("warning_pct", sa.Float(), nullable=False, server_default=sa.text("80.0")),
        sa.Column("critical_pct", sa.Float(), nullable=False, server_default=sa.text("100.0")),
        sa.Column("current_spend_rmb", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("notification_channels", sa.String(), nullable=False, server_default=sa.text("'console'")),
        sa.Column("last_alerted_at", sa.DateTime(), nullable=True),
        sa.Column("last_alert_level", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_budgets_enabled", "budgets", ["enabled"])

    # ── alert_log ─────────────────────────────────────────────────────────
    op.create_table(
        "alert_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("budget_id", sa.Integer(), sa.ForeignKey("budgets.id"), nullable=True),
        sa.Column("budget_name", sa.String(), nullable=False),
        sa.Column("alert_level", sa.String(), nullable=False),
        sa.Column("alert_title", sa.String(), nullable=False),
        sa.Column("alert_message", sa.String(), nullable=False),
        sa.Column("channels_used", sa.String(), nullable=False),
        sa.Column("current_spend", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("monthly_limit", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("spend_pct", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("triggered_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_alert_log_budget", "alert_log", ["budget_id"])
    op.create_index("idx_alert_log_triggered", "alert_log", ["triggered_at"])


def downgrade() -> None:
    op.drop_table("alert_log")
    op.drop_table("budgets")
    op.drop_table("model_router_log")
    op.drop_table("project_tracking")
    op.drop_table("daily_aggregates")
    op.drop_table("optimization_log")
    op.drop_table("optimization_rules")
    op.drop_table("cost_summaries")
    op.drop_table("token_usage")
    op.drop_table("tool_events")
    op.drop_table("sessions")
