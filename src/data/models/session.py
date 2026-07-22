"""Session 模型 — 表示一个 Claude Code 会话。

多租户: Session 隶属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.data.base import Base


class SessionModel(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        sa.Index("idx_sessions_started", "started_at"),
        sa.Index("idx_sessions_model", "model_used"),
        sa.Index("idx_sessions_project", "project_name"),
        sa.Index("idx_sessions_project_started", "project_name", "started_at"),
        sa.Index("idx_sessions_org", "org_id"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    project_name: Mapped[str | None] = mapped_column(String, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="active", server_default="active")
    model_used: Mapped[str] = mapped_column(
        String, nullable=False, default="deepseek-v4-flash",
        server_default="deepseek-v4-flash",
    )
    cwd: Mapped[str | None] = mapped_column(String, nullable=True)
    transcript_path: Mapped[str | None] = mapped_column(String, nullable=True)

    cost_summary = relationship(
        "CostSummaryModel",
        backref="session",
        uselist=False,
        lazy="raise",
    )

    def __repr__(self) -> str:
        return f"<Session {self.id} status={self.status}>"
