"""优化规则 Pydantic 模型 — 请求体和响应模型。"""

from pydantic import BaseModel, Field


class RuleItem(BaseModel):
    """Optimization rule row (used in list views)."""

    id: int = Field(..., ge=1)
    name: str
    type: str = Field("", description="Rule type (e.g. custom_sql)")
    threshold: float | None = Field(None, ge=0)
    suggestion: str = ""
    severity: str = Field("info", description="low | medium | high")
    enabled: bool = True
    last_triggered: str | None = None


class OptimizationLogItem(BaseModel):
    """A single entry from the optimization detection log."""

    id: int = Field(..., ge=1)
    rule_name: str = ""
    severity: str = "info"
    session_id: str | None = None
    pattern: str = ""
    affected_tokens: int = Field(0, ge=0)
    savings_rmb: float = Field(0.0, ge=0)
    was_applied: bool = False
    created_at: str | None = None


class RuleCreate(BaseModel):
    """Request body for creating a new optimization rule."""

    rule_name: str = Field(..., min_length=1, max_length=100, description="Unique rule name")
    rule_type: str = Field("custom_sql", min_length=1, max_length=50, description="Rule type identifier")
    condition_sql: str = Field(..., min_length=1, max_length=2000, description="SELECT-only SQL condition")
    threshold: float = Field(0.0, ge=0, description="Numeric threshold for the condition")
    suggestion: str = Field(..., min_length=1, max_length=500, description="Human-readable suggestion template")
    severity: str = Field("medium", pattern=r"^(low|medium|high|critical)$", description="Severity: low, medium, high, or critical")


class RuleUpdate(BaseModel):
    """Request body for partial update of an optimization rule."""

    rule_name: str | None = Field(None, min_length=1, max_length=100)
    rule_type: str | None = Field(None, min_length=1, max_length=50)
    condition_sql: str | None = Field(None, min_length=1, max_length=2000)
    threshold: float | None = Field(None, ge=0)
    suggestion: str | None = Field(None, min_length=1, max_length=500)
    severity: str | None = Field(None, pattern=r"^(low|medium|high|critical)$")
    enabled: bool | None = None


class RuleTestResult(BaseModel):
    """Result of testing a rule against the database."""

    valid: bool
    error: str | None = None
    findings: list[dict] = Field(default_factory=list)
    total_violations: int = Field(0, ge=0)


class RuleTemplate(BaseModel):
    """Pre-built rule template for quick creation."""

    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    rule_type: str
    condition_sql: str
    threshold: float
    suggestion: str
    severity: str = Field(..., pattern=r"^(low|medium|high|critical)$")


# ── 操作执行 (Action Executor) ───────────────────────────────────────────


class ExecuteResult(BaseModel):
    """单条优化操作执行结果。"""

    log_id: int | None = None
    action_id: int | None = None
    action_type: str = ""
    rule_name: str = ""
    status: str = Field("", description="applied | dry_run | skipped | failed")
    preview: str = ""
    savings_rmb: float = 0.0
    dry_run: bool = False
    reason: str | None = None


class BatchExecuteRequest(BaseModel):
    """批量执行请求体。"""

    log_ids: list[int] = Field(..., min_length=1, max_length=100)
    dry_run: bool = False


class BatchExecuteResult(BaseModel):
    """批量执行结果。"""

    executed: int = 0
    skipped: int = 0
    total_actions: int = 0
    results: list[ExecuteResult] = Field(default_factory=list)
    total_savings_rmb: float = 0.0
    dry_run: bool = False


class OptimizationActionItem(BaseModel):
    """优化操作历史条目。"""

    id: int
    log_id: int
    rule_id: int
    rule_name: str = ""
    action_type: str
    action_params: dict = Field(default_factory=dict)
    status: str
    result_summary: str = ""
    savings_achieved_rmb: float = 0.0
    detected_pattern: str = ""
    created_at: str = ""
    applied_at: str | None = None


class RevertResult(BaseModel):
    """回滚操作结果。"""

    action_id: int
    status: str
    log_id: int | None = None
