"""模型路由 Pydantic v2 模型。"""

from pydantic import BaseModel, Field


class ComplexityScoreRequest(BaseModel):
    prompt_text: str = Field(..., min_length=1, description="提示词文本")
    tool_count: int = Field(0, ge=0, description="工具调用数量")


class ComplexityScoreResponse(BaseModel):
    complexity_score: float = Field(..., ge=0, le=1)
    length_factor: float
    tool_factor: float
    estimated_tokens: int
    tool_count: int


class RecommendModelRequest(BaseModel):
    complexity_score: float = Field(..., ge=0, le=1)
    thresholds: dict | None = Field(None, description="可选的自定义阈值")


class RecommendModelResponse(BaseModel):
    model: str
    reason: str
    complexity_score: float


class RouteRequest(BaseModel):
    session_id: str = Field(..., min_length=1)
    prompt_text: str = Field(..., min_length=1)
    tool_count: int = Field(0, ge=0)
    thresholds: dict | None = Field(None)


class RouteResponse(BaseModel):
    model: str
    complexity_score: float
    reason: str
    logged: bool


class RouterByModelItem(BaseModel):
    model: str
    count: int
    actual_cost: float
    saved_vs_pro: float


class RoutingStatsResponse(BaseModel):
    total_routing_decisions: int
    by_model: list[RouterByModelItem]
    potential_savings_rmb: float


class RouterLogEntry(BaseModel):
    id: int
    session_id: str | None
    prompt_snippet: str | None
    prompt_length: int | None
    complexity_score: float | None
    selected_model: str | None
    decision_reason: str | None
    would_have_cost_rmb_if_v4: float | None
    actual_estimated_cost_rmb: float | None
    routed_at: str | None
