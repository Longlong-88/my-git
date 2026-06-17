"""RootCauseAnalysis 模型 — 存储根因分析结果。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class RootCauseAnalysisModel(Base):
    __tablename__ = "root_cause_analyses"
    __table_args__ = (
        sa.Index("idx_rca_created", "created_at"),
        sa.Index("idx_rca_severity", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    anomaly_ids: Mapped[str | None] = mapped_column(Text, nullable=True)
    session_ids: Mapped[str] = mapped_column(Text, nullable=False)
    trigger_type: Mapped[str] = mapped_column(
        String, nullable=False, server_default=sa.text("'manual'")
    )
    severity: Mapped[str] = mapped_column(
        String, nullable=False, server_default=sa.text("'moderate'")
    )
    confidence_score: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    evidence_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_patterns_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_findings_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_cause: Mapped[str | None] = mapped_column(String, nullable=True)
    root_cause_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    contributing_factors: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendations: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_cost_impact_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    llm_used: Mapped[bool] = mapped_column(Integer, server_default=sa.text("0"))
    llm_provider: Mapped[str | None] = mapped_column(String, nullable=True)
    feedback: Mapped[str | None] = mapped_column(String, nullable=True)
    feedback_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
