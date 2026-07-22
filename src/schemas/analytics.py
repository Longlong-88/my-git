"""高级分析 Pydantic 模型。"""

from pydantic import BaseModel, Field


class AttributionSubItem(BaseModel):
    """Key-value pair providing additional dimension context."""

    key: str
    value: str


class AttributionItem(BaseModel):
    """A single attribution dimension bucket with cost breakdown."""

    dimension_key: str = Field(..., description="Bucket label within this dimension")
    dimension_type: str = Field(..., description="Dimension category (model_project, tool, etc.)")
    session_count: int = Field(0, ge=0)
    total_cost_rmb: float = Field(0.0, ge=0)
    pct_of_total: float = Field(0.0, ge=0, le=100)
    sub_items: list[AttributionSubItem] = Field(default_factory=list)


class PeriodComparison(BaseModel):
    """Period-over-period comparison for a single group."""

    group_key: str = Field(..., description="Group label (model name, project name, or 'overall')")
    current_period_value: float = Field(0.0, ge=0)
    previous_period_value: float = Field(0.0, ge=0)
    absolute_change: float = 0.0
    percentage_change: float | None = None
    direction: str = Field("stable", description="up | down | stable")


class ForecastPoint(BaseModel):
    """Single day's forecast data point."""

    day_offset: int = Field(..., ge=0, description="Days from last historical data point")
    date: str = Field(..., description="ISO date string (YYYY-MM-DD)")
    predicted_cost: float = Field(0.0, ge=0)
    ci_lower: float | None = Field(None, ge=0, description="Lower bound of confidence interval")
    ci_upper: float | None = Field(None, ge=0, description="Upper bound of confidence interval")
    method: str = "ensemble"


class ForecastResponse(BaseModel):
    """Cost forecast with metadata and predictions."""

    method: str = Field(..., description="Forecasting method used")
    forecast_days: int = Field(..., ge=1, le=90)
    data_points_used: int = Field(0, ge=0)
    last_historical_date: str | None = None
    predictions: list[ForecastPoint] = Field(default_factory=list)


class AnomalyResult(BaseModel):
    """A detected anomaly in cost, token, tool-call, or daily metrics."""

    session_id: str | None = Field(None, description="Session identifier for session-level anomalies")
    date: str | None = Field(None, description="Date string for daily anomalies (YYYY-MM-DD)")
    metric: str = Field(..., description="cost | tokens | tool_calls | daily_cost | spike_drop_pattern")
    value: float = Field(0.0, ge=0)
    score: float = Field(0.0, description="Anomaly score (z-score or equivalent)")
    mean: float = Field(0.0, ge=0, description="Baseline mean for comparison")
    method: str = Field("zscore", description="Detection method used")
    severity: str = Field("moderate", description="minor | moderate | severe")
    cost_rmb: float | None = Field(None, ge=0)
    tokens: int | None = Field(None, ge=0)
    anomaly_type: str | None = Field(None, description="session | daily | spike_pattern")
    daily_type: str | None = Field(None, description="spike | drop | iqr_outlier")
    spike_date: str | None = Field(None, description="Spike date for spike-drop pattern")
    drop_date: str | None = Field(None, description="Drop date for spike-drop pattern")
    contributors: list[dict] = Field(default_factory=list, description="Root cause contributors (project/model/cost)")
