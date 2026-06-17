"""根因分析 Pydantic 模型。"""

from pydantic import BaseModel, Field


class RCATriggerRequest(BaseModel):
    """Request to trigger a root cause analysis for one or more anomaly sessions."""

    session_ids: list[str] = Field(
        ..., min_length=1, max_length=10,
        description="要分析的会话 ID 列表",
    )
    anomaly_data: list[dict] | None = Field(
        None, description="可选的预计算异常数据 (来自异常检测端点)",
    )
    use_llm: bool = Field(False, description="是否调用 LLM 进行深度分析")
    llm_provider: str = Field(
        "ollama", description="LLM 提供商: ollama | deepseek",
    )


class RCAPatternMatch(BaseModel):
    """A single rule-based pattern that was matched."""

    pattern_name: str = Field(..., description="模式名称 (如 model_switch_spike)")
    description: str = Field("", description="模式匹配描述")
    matched: bool = Field(True)
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    details: dict = Field(default_factory=dict)


class RCARecommendation(BaseModel):
    """A single recommendation from the RCA report."""

    priority: str = Field("medium", description="优先级: high | medium | low")
    category: str = Field(..., description="分类 (如 model_selection, prompt_optimization)")
    title: str = Field(..., description="建议标题")
    description: str = Field("", description="建议描述")
    estimated_savings_rmb: float = Field(0.0, ge=0, description="预估节省 (RMB)")


class RCAResult(BaseModel):
    """Full root cause analysis result (response model for detail + trigger)."""

    id: int
    session_ids: list[str] = Field(default_factory=list)
    trigger_type: str = Field("manual")
    severity: str = Field("moderate")
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)
    primary_cause: str | None = None
    root_cause_description: str | None = None
    contributing_factors: list[str] = Field(default_factory=list)
    patterns_matched: list[RCAPatternMatch] = Field(default_factory=list)
    recommendations: list[RCARecommendation] = Field(default_factory=list)
    total_cost_impact_rmb: float = Field(0.0, ge=0)
    llm_used: bool = False
    llm_provider: str | None = None
    llm_summary: str | None = Field(None, description="LLM 分析摘要 (前 300 字符)")
    feedback: str | None = None
    feedback_note: str | None = None
    created_at: str | None = None


class RCAListItem(BaseModel):
    """Summary item for the history list endpoint."""

    id: int
    session_count: int
    trigger_type: str
    severity: str
    primary_cause: str | None = None
    confidence_score: float = 0.0
    total_cost_impact_rmb: float = 0.0
    llm_used: bool = False
    feedback: str | None = None
    created_at: str | None = None


class RCAFeedbackRequest(BaseModel):
    """Submit feedback on an RCA result."""

    feedback: str = Field(..., description="'helpful' (有帮助) 或 'not_helpful' (无帮助)")
    note: str | None = Field(None, max_length=500, description="可选的反馈附注")
