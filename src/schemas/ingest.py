"""数据采集 Pydantic 模型 — 会话上报、事件上报、批量采集。"""

from datetime import datetime

from pydantic import BaseModel, Field


class IngestSessionRequest(BaseModel):
    """单次会话上报 — 包含会话元数据、Token 用量、成本摘要。"""

    session_id: str = Field(..., min_length=1, max_length=200, description="会话唯一 ID")
    model: str = Field(..., min_length=1, max_length=200, description="使用的模型名称")
    project_name: str | None = Field(None, max_length=200, description="项目名称")
    cwd: str | None = Field(None, max_length=500, description="工作目录")
    transcript_path: str | None = Field(None, max_length=500, description="transcript 文件路径")

    # Token 用量
    input_tokens: int = Field(0, ge=0, description="输入 Token 数")
    output_tokens: int = Field(0, ge=0, description="输出 Token 数")
    cache_hit_tokens: int = Field(0, ge=0, description="缓存命中 Token 数")
    cache_write_tokens: int = Field(0, ge=0, description="缓存写入 Token 数")

    # 成本
    cost_input: float = Field(0.0, ge=0, description="输入成本 (RMB)")
    cost_output: float = Field(0.0, ge=0, description="输出成本 (RMB)")
    cost_total: float = Field(0.0, ge=0, description="总成本 (RMB)")

    # 会话级汇总
    tool_calls_count: int = Field(0, ge=0, description="工具调用次数")
    duration_minutes: float = Field(0.0, ge=0, description="会话时长 (分钟)")
    started_at: str | None = Field(None, description="会话开始时间 ISO 格式")
    ended_at: str | None = Field(None, description="会话结束时间 ISO 格式")
    status: str = Field("completed", description="会话状态 (completed/aborted/pending)")

    # 扩展: 工具事件列表 (可选)
    tool_events: list["IngestToolEventItem"] = Field(default_factory=list, description="工具调用事件列表")


class IngestToolEventItem(BaseModel):
    """会话内的单次工具调用事件。"""

    tool_name: str = Field(..., min_length=1, max_length=200, description="工具名称")
    tool_input_size: int = Field(0, ge=0, description="工具输入大小 (bytes)")
    tool_result_size: int = Field(0, ge=0, description="工具返回大小 (bytes)")
    estimated_input_tokens: int = Field(0, ge=0, description="估算输入 Token")
    estimated_result_tokens: int = Field(0, ge=0, description="估算结果 Token")
    latency_ms: int = Field(0, ge=0, description="工具调用延迟 (毫秒)")
    event_type: str = Field("post", description="事件类型 (pre/post)")


class IngestEventRequest(BaseModel):
    """单次工具调用事件上报 — 用于实时采集模式。"""

    session_id: str = Field(..., min_length=1, max_length=200, description="关联会话 ID")
    tool_name: str = Field(..., min_length=1, max_length=200, description="工具名称")
    tool_input_size: int = Field(0, ge=0, description="工具输入大小 (bytes)")
    tool_result_size: int = Field(0, ge=0, description="工具返回大小 (bytes)")
    estimated_input_tokens: int = Field(0, ge=0, description="估算输入 Token")
    estimated_result_tokens: int = Field(0, ge=0, description="估算结果 Token")
    latency_ms: int = Field(0, ge=0, description="工具调用延迟 (毫秒)")
    event_type: str = Field("post", description="事件类型 (pre/post)")


class IngestBatchRequest(BaseModel):
    """批量上报 — 数组形式，适合离线同步。"""

    sessions: list[IngestSessionRequest] = Field(..., max_length=500, description="会话列表 (最多 500 条)")


class IngestSessionResponse(BaseModel):
    """采集结果响应。"""

    session_id: str = Field(..., description="会话 ID")
    accepted: bool = Field(True, description="是否接受")
    durable_session_id: str = Field("", description="持久化后的会话 ID (可能与上报 ID 相同)")


class IngestBatchResponse(BaseModel):
    """批量采集结果响应。"""

    total: int = Field(..., ge=0, description="上报总数")
    accepted: int = Field(..., ge=0, description="成功接受数")
    rejected: int = Field(0, ge=0, description="拒绝数")
    errors: list[dict] = Field(default_factory=list, description="错误详情列表")
    accepted_sessions: list[str] = Field(default_factory=list, description="成功接受的会话 ID 列表")


class IngestHealthResponse(BaseModel):
    """采集端点健康检查 — 供 SDK 验证 DSN 连接。"""

    status: str = Field("ok", description="连接状态")
    project_name: str | None = Field(None, description="关联项目名称")
    server_version: str = Field("1.0.0", description="服务端版本")
    connected_at: str = Field(..., description="连接时间 ISO 格式")


class ProjectApiKeyCreate(BaseModel):
    """创建项目 API Key 请求。"""

    name: str = Field("default", min_length=1, max_length=200, description="Key 名称 (便于识别)")
    permission: str = Field("write", description="权限: write (只写) 或 read_write (读写)")


class ProjectApiKeyResponse(BaseModel):
    """项目 API Key 响应 — 仅在创建时返回完整 Key。"""

    id: int
    project_name: str
    key_prefix: str = Field(..., description="Key 前缀 (cc_pk_)")
    full_key: str = Field("", description="完整 API Key (仅创建时返回)")
    dsn: str = Field(..., description="DSN 连接字符串")
    permission: str
    last_used_at: str | None = None
    created_at: str


class ProjectApiKeyListItem(BaseModel):
    """API Key 列表项 — 不包含完整 Key。"""

    id: int
    project_name: str
    key_prefix: str
    dsn: str
    permission: str
    last_used_at: str | None = None
    created_at: str
    is_active: bool
