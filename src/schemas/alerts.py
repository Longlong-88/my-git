"""告警相关 Pydantic 模型。"""

from pydantic import BaseModel, Field


class AlertItem(BaseModel):
    """A single alert log entry."""

    id: int = Field(..., ge=1)
    budget_id: int | None = None
    budget_name: str
    alert_level: str = Field(..., description="warning | critical")
    alert_title: str
    alert_message: str
    channels_used: str = Field(..., description="Comma-separated list of notified channels")
    current_spend: float = Field(0.0, ge=0)
    monthly_limit: float = Field(0.0, ge=0)
    spend_pct: float = Field(0.0, ge=0)
    triggered_at: str | None = None


class BudgetThresholdResult(BaseModel):
    """Result from checking a single budget's threshold."""

    budget_name: str
    status: str = Field(..., description="ok | warning | critical")
    spend_pct: float = Field(..., ge=0)
    current_spend: float = Field(..., ge=0)
    monthly_limit: float = Field(..., ge=0)


class SpikeResult(BaseModel):
    """Result from daily spike detection for a budget."""

    budget_name: str
    today_cost: float = Field(..., ge=0)
    avg_daily_cost: float = Field(..., ge=0)
    spike_ratio: float = Field(..., ge=0, description="today_cost / avg_daily_cost")


class AlertCheckResult(BaseModel):
    """Aggregated result of all alert checks (thresholds + spikes)."""

    budgets: list[BudgetThresholdResult] = Field(default_factory=list)
    spikes: list[SpikeResult] = Field(default_factory=list)
