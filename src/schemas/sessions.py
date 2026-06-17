"""会话相关 Pydantic 模型。"""

from pydantic import BaseModel, Field


class SessionItem(BaseModel):
    """A single session row (used in list views)."""

    session_id: str = Field(..., min_length=1, max_length=64, description="Unique session identifier")
    project: str = Field("-", min_length=1, max_length=200, description="Project name")
    model: str = Field("", max_length=100, description="Model used for this session")
    started_at: str | None = Field(None, description="ISO timestamp of session start")
    ended_at: str | None = Field(None, description="ISO timestamp of session end")
    status: str = Field("", max_length=50, description="Session status (running, completed, etc.)")
    cwd: str | None = Field(None, max_length=500, description="Working directory when session started")
    input_tokens: int = Field(0, ge=0)
    output_tokens: int = Field(0, ge=0)
    total_cost: float = Field(0.0, ge=0)
    api_cost: float = Field(0.0, ge=0)
    local_cost: float = Field(0.0, ge=0)
    duration_min: float = Field(0.0, ge=0, description="Session duration in minutes")
    tool_calls: int = Field(0, ge=0, description="Number of tool calls")
    tokens_per_rmb: float = Field(0.0, ge=0, description="Token efficiency (tokens per RMB)")


class ToolEventItem(BaseModel):
    """A single tool-invocation event within a session."""

    name: str = Field(..., description="Tool name")
    input_size: int = Field(0, ge=0, description="Input payload size in bytes")
    result_size: int = Field(0, ge=0, description="Result payload size in bytes")
    est_input_tokens: int = Field(0, ge=0, description="Estimated input tokens")
    est_result_tokens: int = Field(0, ge=0, description="Estimated result tokens")
    timestamp: str | None = Field(None, description="ISO timestamp of the tool call")


class SessionDetail(SessionItem):
    """Full session detail including cache stats and tool events."""

    cache_hit_tokens: int = Field(0, ge=0, description="Tokens served from cache")
    tool_events: list[ToolEventItem] = Field(default_factory=list)


class PaginatedSessions(BaseModel):
    """Paginated session list response."""

    items: list[SessionItem] = Field(default_factory=list)
    total: int = Field(..., ge=0, description="Total matching sessions")
    limit: int = Field(..., ge=1, le=500)
    offset: int = Field(..., ge=0)
