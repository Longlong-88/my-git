"""Session 模型 — 表示一个 Claude Code 会话。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.data.base import Base


class SessionModel(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        sa.Index("idx_sessions_project", "project_name"),
        sa.Index("idx_sessions_project_started", "project_name", "started_at"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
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
