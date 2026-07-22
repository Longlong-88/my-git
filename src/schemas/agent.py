"""优化代理 Pydantic v2 模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field

# ── Bottleneck Analysis ──────────────────────────────────────────────────

class BottleneckItem(BaseModel):
    category: str = Field(..., min_length=1, max_length=50, description="database|cache|code_structure|model_selection|token_efficiency")
    severity: str = Field(..., min_length=1, max_length=10, description="high|medium|low")
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=2000)
    estimated_monthly_impact_rmb: float = Field(0.0, ge=0)
    evidence: str = Field("", max_length=5000)
    suggestion: str = Field("", max_length=2000)


class MetricsSummary(BaseModel):
    table_row_counts: dict[str, int] = {}
    avg_cache_hit_rate: float = 0.0
    model_count: int = 0
    tool_types: int = 0
    rule_findings_count: int = 0
    anomaly_count: int = 0


class BottleneckReport(BaseModel):
    bottlenecks: list[BottleneckItem] = []
    metrics_summary: MetricsSummary = Field(default_factory=MetricsSummary)
    llm_used: bool = False
    llm_provider: str | None = None


# ── Analyze Request ──────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    use_llm: bool = False
    llm_provider: str = "ollama"


# ── Optimization Plan ────────────────────────────────────────────────────

class OptimizationAction(BaseModel):
    action_index: int = Field(..., ge=0)
    category: str = Field(..., min_length=1, max_length=50)
    priority: str = Field(..., min_length=1, max_length=10)
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=2000)
    estimated_savings_rmb: float = Field(0.0, ge=0)
    risk: str = Field("low", max_length=20)
    auto_applicable: bool = False
    evidence: str = Field("", max_length=5000)
    suggestion: str = Field("", max_length=2000)
    verification_query: str = Field("", max_length=2000)


class OptimizationPlan(BaseModel):
    id: int
    title: str = ""
    description: str = ""
    status: str
    mode: str
    bottlenecks: list[BottleneckItem] = []
    actions: list[OptimizationAction] = []
    total_estimated_savings_rmb: float = Field(default=0.0, serialization_alias="total_savings_estimate_rmb")
    total_actual_savings_rmb: float = 0.0
    actions_total: int = 0
    actions_executed: int = 0
    llm_used: bool = False
    llm_provider: str | None = None
    metrics_summary: MetricsSummary | None = None
    created_at: str | None = None
    completed_at: str | None = None


class PlanListItem(BaseModel):
    id: int
    title: str = ""
    status: str
    mode: str
    actions_total: int = Field(default=0, serialization_alias="action_count")
    actions_executed: int = 0
    total_estimated_savings_rmb: float = Field(default=0.0, serialization_alias="total_savings_estimate_rmb")
    total_actual_savings_rmb: float = 0.0
    llm_used: bool = False
    created_at: str | None = None


class PlanListResponse(BaseModel):
    items: list[PlanListItem] = Field(default_factory=list, serialization_alias="plans")
    total: int
    limit: int = 20
    offset: int = 0


# ── Execution ────────────────────────────────────────────────────────────

class CreatePlanRequest(BaseModel):
    report: dict = Field(..., description="BottleneckReport from POST /agent/analyze")
    mode: str = Field(default="semi_auto", description="auto|semi_auto")


class ExecuteRequest(BaseModel):
    action_ids: list[int] | None = None
    dry_run: bool = False


class ExecutionActionResult(BaseModel):
    action_index: int
    title: str
    category: str
    mode: str
    status: str
    savings_achieved_rmb: float = 0.0
    note: str | None = None
    error: str | None = None


class ExecutionResult(BaseModel):
    executed: int
    total_actions: int
    results: list[ExecutionActionResult] = []
    total_savings_rmb: float = 0.0
    dry_run: bool = False
    plan_id: int | None = None


class ExecutionHistoryItem(BaseModel):
    id: int
    plan_id: int
    action_index: int
    action_title: str
    category: str
    mode: str
    status: str
    savings_achieved_rmb: float = 0.0
    created_at: str | None = None


class ExecutionHistoryResponse(BaseModel):
    items: list[ExecutionHistoryItem]
    total: int
    limit: int = 50
    offset: int = 0


# ── Status ───────────────────────────────────────────────────────────────

class AgentStatusResponse(BaseModel):
    status: str
    current_plan_id: int | None = None
    last_error: str | None = None


class AgentStatsResponse(BaseModel):
    total_executions: int = 0
    completed_count: int = 0
    pending_count: int = 0
    total_savings_achieved_rmb: float = 0.0

