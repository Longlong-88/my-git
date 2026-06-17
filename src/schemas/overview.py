"""总览和每日趋势响应模型。"""

from pydantic import BaseModel, Field


class OverviewResponse(BaseModel):
    """KPI summary for the dashboard overview / API status endpoint."""

    total_cost_rmb: float = Field(..., ge=0, description="Total cost across all sessions (RMB)")
    total_sessions: int = Field(..., ge=0, description="Total number of tracked sessions")
    total_tokens: int = Field(..., ge=0, description="Total tokens processed (input + output)")
    avg_tokens_per_rmb: float = Field(..., ge=0, description="Average token efficiency")
    cache_hit_rate: float = Field(..., ge=0, le=100, description="Cache hit percentage (0-100)")


class DailyTrendItem(BaseModel):
    """Single day's aggregated metrics."""

    date: str = Field(..., description="ISO date string (YYYY-MM-DD)")
    sessions: int = Field(0, ge=0)
    input_tokens: int = Field(0, ge=0)
    output_tokens: int = Field(0, ge=0)
    total_cost: float = Field(0.0, ge=0)
    api_cost: float = Field(0.0, ge=0)
    local_cost: float = Field(0.0, ge=0)
    model: str | None = Field(None, description="Dominant model for the day")
    optimization_savings: float = Field(0.0, ge=0)
    avg_tokens_per_session: float = Field(0.0, ge=0)
