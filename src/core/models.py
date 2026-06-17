"""核心数据模型定义。"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Session:
    id: str
    started_at: datetime
    model_used: str
    project_name: str | None = None
    ended_at: datetime | None = None
    status: str = "active"
    cwd: str | None = None
    transcript_path: str | None = None

    def to_dict(self) -> dict:
        return dict(self.__dict__)

    @classmethod
    def from_row(cls, row: tuple, columns: list[str]) -> "Session":
        return cls(**dict(zip(columns, row, strict=False)))


@dataclass
class ToolEvent:
    id: int | None = None
    session_id: str = ""
    tool_name: str = ""
    tool_input_size: int = 0
    tool_result_size: int = 0
    estimated_input_tokens: int = 0
    estimated_result_tokens: int = 0
    latency_ms: int = 0
    event_type: str = "post"
    timestamp: datetime | None = None

    def to_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k != "id"}
        return d

    @classmethod
    def from_row(cls, row: tuple, columns: list[str]) -> "ToolEvent":
        return cls(**dict(zip(columns, row, strict=False)))


@dataclass
class TokenUsage:
    id: int | None = None
    session_id: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_hit_tokens: int = 0
    cache_write_tokens: int = 0
    estimated: bool = True
    cost_input: float = 0.0
    cost_output: float = 0.0
    cost_total: float = 0.0
    recorded_at: datetime | None = None

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k != "id"}

    @classmethod
    def from_row(cls, row: tuple, columns: list[str]) -> "TokenUsage":
        return cls(**dict(zip(columns, row, strict=False)))


@dataclass
class CostSummary:
    id: int | None = None
    session_id: str = ""
    project_name: str | None = None
    model: str = ""
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cache_hit_tokens: int = 0
    total_cost_rmb: float = 0.0
    local_cost_rmb: float = 0.0
    api_cost_rmb: float = 0.0
    tool_calls_count: int = 0
    duration_minutes: float = 0.0
    tokens_per_rmb: float = 0.0
    created_at: datetime | None = None

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k != "id"}

    @classmethod
    def from_row(cls, row: tuple, columns: list[str]) -> "CostSummary":
        return cls(**dict(zip(columns, row, strict=False)))


@dataclass
class OptimizationRule:
    id: int | None = None
    rule_name: str = ""
    rule_type: str = ""
    condition_sql: str | None = None
    threshold: float = 0.0
    suggestion: str = ""
    severity: str = "medium"
    enabled: bool = True
    created_at: datetime | None = None
    last_triggered: datetime | None = None

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k != "id"}

    @classmethod
    def from_row(cls, row: tuple, columns: list[str]) -> "OptimizationRule":
        return cls(**dict(zip(columns, row, strict=False)))


@dataclass
class OptimizationLog:
    id: int | None = None
    rule_id: int | None = None
    session_id: str = ""
    detected_pattern: str = ""
    affected_tokens: int = 0
    potential_savings_rmb: float = 0.0
    was_applied: bool = False
    applied_at: datetime | None = None
    created_at: datetime | None = None

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k != "id"}


@dataclass
class DailyAggregate:
    date: str = ""
    total_sessions: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_rmb: float = 0.0
    api_cost_rmb: float = 0.0
    local_cost_rmb: float = 0.0
    dominant_model: str | None = None
    optimization_savings_rmb: float = 0.0
    avg_tokens_per_session: int = 0


@dataclass
class ProjectTracking:
    id: int | None = None
    project_name: str = ""
    project_path: str = ""
    first_session: datetime | None = None
    last_session: datetime | None = None
    total_sessions: int = 0
    total_cost_rmb: float = 0.0
    estimated_cost_saved_rmb: float = 0.0
    created_at: datetime | None = None


@dataclass
class ModelRouterLog:
    id: int | None = None
    session_id: str = ""
    prompt_snippet: str = ""
    prompt_length: int = 0
    complexity_score: float = 0.0
    selected_model: str = ""
    decision_reason: str = ""
    would_have_cost_rmb_if_v4: float = 0.0
    actual_estimated_cost_rmb: float = 0.0
    routed_at: datetime | None = None
