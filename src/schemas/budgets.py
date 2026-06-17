"""预算相关 Pydantic 模型 — 请求体和响应模型。"""

from pydantic import BaseModel, Field


class BudgetCreate(BaseModel):
    """Request body for creating or updating a budget."""

    name: str = Field(..., min_length=1, max_length=100, description="Budget display name")
    project_name: str | None = Field(None, max_length=200, description="Project name (null = global budget)")
    monthly_limit: float = Field(100.0, ge=0, description="Monthly spending limit in RMB")
    warning_pct: float = Field(80.0, ge=0, le=100, description="Warning threshold as percentage of limit")
    critical_pct: float = Field(100.0, ge=0, le=100, description="Critical threshold as percentage of limit")
    enabled: bool = Field(True, description="Whether this budget is actively enforced")
    notification_channels: str = Field("console", min_length=1, description="Comma-separated channel names (console, slack, email)")


class BudgetToggle(BaseModel):
    """Request body for toggling a budget on/off."""

    enabled: bool = Field(..., description="New enabled state")


class BudgetItem(BaseModel):
    """Budget summary row (used in list views)."""

    id: int = Field(..., ge=1)
    name: str
    project_name: str | None = None
    monthly_limit_rmb: float = Field(0.0, ge=0)
    warning_pct: float = Field(80.0, ge=0, le=100)
    critical_pct: float = Field(100.0, ge=0, le=100)
    current_spend_rmb: float = Field(0.0, ge=0)
    period_start: str | None = None
    period_end: str | None = None
    enabled: bool = True
    notification_channels: str = "console"
    last_alerted_at: str | None = None
    last_alert_level: str | None = None
    spend_pct: float = Field(0.0, ge=0)
    status: str = Field("ok", description="ok | warning | critical")


class BudgetDetail(BudgetItem):
    """Full budget detail including burn-rate projections."""

    daily_burn: float = Field(0.0, ge=0, description="Average daily spend so far this period")
    projected_monthly: float = Field(0.0, ge=0, description="Projected total spend for the month")
    days_elapsed: int = Field(0, ge=0)
    days_remaining: int = Field(0, ge=0)
    ideal_daily_burn: float = Field(0.0, ge=0, description="Target daily spend to stay within budget")
    burn_status: str = Field("on_track", description="on_track | over_budget | under_budget")
