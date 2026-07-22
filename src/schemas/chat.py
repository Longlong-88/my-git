"""Chat With Data Pydantic v2 模型。"""

from pydantic import BaseModel, Field


class ChatAskRequest(BaseModel):
    session_id: int | None = Field(None, description="现有会话 ID，为空则创建新会话")
    question: str = Field(..., min_length=1, max_length=2000)


class ChartConfig(BaseModel):
    chart_type: str = Field("bar", description="bar | line | pie | area")
    title: str = ""
    x_key: str = ""
    y_key: str = ""
    data: list[dict] = Field(default_factory=list)


class ChatAskResponse(BaseModel):
    session_id: int
    message_id: int
    answer: str
    sql_query: str | None = None
    data: list[dict] = Field(default_factory=list)
    chart_config: ChartConfig | None = None


class ChatSessionItem(BaseModel):
    id: int
    title: str
    message_count: int
    created_at: str | None
    updated_at: str | None


class ChatMessageItem(BaseModel):
    id: int
    session_id: int
    role: str
    content: str
    sql_query: str | None
    chart_config: str | None
    created_at: str | None


class ChatSessionDetail(BaseModel):
    id: int
    title: str
    message_count: int
    created_at: str | None
    updated_at: str | None
    messages: list[ChatMessageItem] = Field(default_factory=list)


class ChatSuggestion(BaseModel):
    text: str
    category: str = "general"


class ChatSuggestionList(BaseModel):
    suggestions: list[ChatSuggestion] = Field(default_factory=list)


class DiagnosisFinding(BaseModel):
    type: str = Field(..., description="anomaly | model_optimization | budget | trend")
    severity: str = Field("info", description="critical | warning | info")
    title: str
    description: str
    estimated_savings_rmb: float = 0.0
    follow_up_question: str = ""
    details: dict = Field(default_factory=dict)


class DiagnosisReport(BaseModel):
    findings: list[DiagnosisFinding] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)
    generated_at: str = ""
