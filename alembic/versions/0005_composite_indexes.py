"""Add composite indexes for high-frequency query patterns.

Revision ID: 0005
Revises: 0004
Create Date: 2026-06-04

Added indexes:
  - sessions: (project_name, started_at) for project timeline queries
  - cost_summaries: (project_name, created_at) for cost-over-time analysis
  - cost_summaries: (session_id) for JOIN optimization
  - daily_aggregates: (dominant_model) for model filtering
  - tool_events: (session_id, tool_name) for per-session tool analysis
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "idx_sessions_project_started", "sessions",
        ["project_name", "started_at"],
    )
    op.create_index(
        "idx_cost_summaries_project_created", "cost_summaries",
        ["project_name", "created_at"],
    )
    op.create_index(
        "idx_cost_summaries_session", "cost_summaries",
        ["session_id"],
    )
    op.create_index(
        "idx_daily_aggregates_model", "daily_aggregates",
        ["dominant_model"],
    )
    op.create_index(
        "idx_tool_events_session_tool", "tool_events",
        ["session_id", "tool_name"],
    )


def downgrade() -> None:
    op.drop_index("idx_tool_events_session_tool", table_name="tool_events")
    op.drop_index("idx_daily_aggregates_model", table_name="daily_aggregates")
    op.drop_index("idx_cost_summaries_session", table_name="cost_summaries")
    op.drop_index("idx_cost_summaries_project_created", table_name="cost_summaries")
    op.drop_index("idx_sessions_project_started", table_name="sessions")
