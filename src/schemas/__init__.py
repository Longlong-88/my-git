"""REST API 的 Pydantic v2 请求/响应模型。

领域特定模型分散在子模块中。所有内容在此重导出，
调用方可直接从 ``src.schemas`` 导入。
"""

from src.schemas.agent import (
    AgentStatsResponse,
    AgentStatusResponse,
    AnalyzeRequest,
    BottleneckItem,
    BottleneckReport,
    CreatePlanRequest,
    ExecuteRequest,
    ExecutionActionResult,
    ExecutionHistoryItem,
    ExecutionHistoryResponse,
    ExecutionResult,
    MetricsSummary,
    OptimizationAction,
    OptimizationPlan,
    PlanListItem,
    PlanListResponse,
)
from src.schemas.alerts import (
    AlertCheckResult,
    AlertItem,
    BudgetThresholdResult,
    SpikeResult,
)
from src.schemas.analytics import (
    AnomalyResult,
    AttributionItem,
    AttributionSubItem,
    ForecastPoint,
    ForecastResponse,
    PeriodComparison,
)
from src.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from src.schemas.budgets import BudgetCreate, BudgetDetail, BudgetItem, BudgetToggle
from src.schemas.cache import (
    CacheHealthResponse,
    CacheStats,
    InvalidationRequest,
    InvalidationResult,
    TagStats,
)
from src.schemas.chat import (
    ChartConfig,
    ChatAskRequest,
    ChatAskResponse,
    ChatMessageItem,
    ChatSessionDetail,
    ChatSessionItem,
    ChatSuggestion,
    ChatSuggestionList,
)
from src.schemas.common import MessageResponse, PaginatedResponse, PaginationParams
from src.schemas.ingest import (
    IngestBatchRequest,
    IngestBatchResponse,
    IngestEventRequest,
    IngestHealthResponse,
    IngestSessionRequest,
    IngestSessionResponse,
    ProjectApiKeyCreate,
    ProjectApiKeyListItem,
    ProjectApiKeyResponse,
)
from src.schemas.model_router import (
    ComplexityScoreRequest,
    ComplexityScoreResponse,
    RecommendModelRequest,
    RecommendModelResponse,
    RouterByModelItem,
    RouteRequest,
    RouteResponse,
    RouterLogEntry,
    RoutingStatsResponse,
)
from src.schemas.models import ModelDistributionItem
from src.schemas.monitoring import (
    GrafanaInfo,
    HealthResponse,
    MonitoringStatusResponse,
    PrometheusInfo,
    SentryInfo,
)
from src.schemas.optimization import (
    BatchExecuteRequest,
    BatchExecuteResult,
    ExecuteResult,
    OptimizationActionItem,
    OptimizationLogItem,
    RevertResult,
    RuleCreate,
    RuleItem,
    RuleTemplate,
    RuleTestResult,
    RuleUpdate,
)
from src.schemas.organizations import (
    AddMemberRequest,
    InvitationAccept,
    InvitationCreate,
    InvitationResponse,
    OrganizationCreate,
    OrganizationMemberResponse,
    OrganizationResponse,
    OrganizationUpdate,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
    SwitchOrgRequest,
    SwitchOrgResponse,
    UpdateMemberRoleRequest,
)
from src.schemas.overview import DailyTrendItem, OverviewResponse
from src.schemas.projects import ProjectCreate, ProjectItem, ProjectUpdate
from src.schemas.root_cause import (
    RCAFeedbackRequest,
    RCAListItem,
    RCAPatternMatch,
    RCARecommendation,
    RCAResult,
    RCATriggerRequest,
)
from src.schemas.sessions import (
    PaginatedSessions,
    SessionDetail,
    SessionItem,
    ToolEventItem,
)
from src.schemas.settings import (
    ConfigReloadResponse,
    ConfigRollbackRequest,
    ConfigRollbackResponse,
    ConfigSectionResponse,
    FullConfigResponse,
    SaveVersionResponse,
    SettingsHistoryItem,
    SettingsHistoryResponse,
)

__all__ = [
    # Auth
    "LoginRequest",
    "RefreshRequest",
    "RegisterRequest",
    "TokenResponse",
    "UserResponse",
    # Cache
    "CacheHealthResponse",
    "CacheStats",
    "InvalidationRequest",
    "InvalidationResult",
    "TagStats",
    # Settings
    "ConfigReloadResponse",
    "ConfigRollbackRequest",
    "ConfigRollbackResponse",
    "ConfigSectionResponse",
    "FullConfigResponse",
    "SaveVersionResponse",
    "SettingsHistoryItem",
    "SettingsHistoryResponse",
    # Common
    "MessageResponse",
    "PaginatedResponse",
    "PaginationParams",
    # Ingest
    "IngestBatchRequest",
    "IngestBatchResponse",
    "IngestEventRequest",
    "IngestHealthResponse",
    "IngestSessionRequest",
    "IngestSessionResponse",
    "ProjectApiKeyCreate",
    "ProjectApiKeyListItem",
    "ProjectApiKeyResponse",
    # Overview
    "DailyTrendItem",
    "OverviewResponse",
    # Sessions
    "PaginatedSessions",
    "SessionDetail",
    "SessionItem",
    "ToolEventItem",
    # Projects
    "ProjectCreate",
    "ProjectItem",
    "ProjectUpdate",
    # Budgets
    "BudgetCreate",
    "BudgetDetail",
    "BudgetItem",
    "BudgetToggle",
    # Alerts
    "AlertCheckResult",
    "AlertItem",
    "BudgetThresholdResult",
    "SpikeResult",
    # Optimization
    "BatchExecuteRequest",
    "BatchExecuteResult",
    "ExecuteResult",
    "OptimizationActionItem",
    "OptimizationLogItem",
    "RevertResult",
    "RuleCreate",
    "RuleItem",
    "RuleTemplate",
    "RuleTestResult",
    "RuleUpdate",
    # Models
    "ModelDistributionItem",
    # Analytics
    "AnomalyResult",
    "AttributionItem",
    "AttributionSubItem",
    "ForecastPoint",
    "ForecastResponse",
    "PeriodComparison",
    # Organizations & RBAC
    "AddMemberRequest",
    "InvitationAccept",
    "InvitationCreate",
    "InvitationResponse",
    "OrganizationCreate",
    "OrganizationMemberResponse",
    "OrganizationResponse",
    "OrganizationUpdate",
    "ProjectCreateRequest",
    "ProjectResponse",
    "ProjectUpdateRequest",
    "SwitchOrgRequest",
    "SwitchOrgResponse",
    "UpdateMemberRoleRequest",
    # Root Cause Analysis
    "RCAFeedbackRequest",
    "RCAListItem",
    "RCAPatternMatch",
    "RCARecommendation",
    "RCAResult",
    "RCATriggerRequest",
    # Chat With Data
    "ChartConfig",
    "ChatAskRequest",
    "ChatAskResponse",
    "ChatMessageItem",
    "ChatSessionDetail",
    "ChatSessionItem",
    "ChatSuggestion",
    "ChatSuggestionList",
    # Model Router
    "ComplexityScoreRequest",
    "ComplexityScoreResponse",
    "RecommendModelRequest",
    "RecommendModelResponse",
    "RouteRequest",
    "RouteResponse",
    "RouterByModelItem",
    "RouterLogEntry",
    "RoutingStatsResponse",
    # Monitoring
    "GrafanaInfo",
    "HealthResponse",
    "MonitoringStatusResponse",
    "PrometheusInfo",
    "SentryInfo",
    # Optimization Agent
    "AgentStatsResponse",
    "AgentStatusResponse",
    "AnalyzeRequest",
    "BottleneckItem",
    "BottleneckReport",
    "CreatePlanRequest",
    "ExecuteRequest",
    "ExecutionActionResult",
    "ExecutionHistoryItem",
    "ExecutionHistoryResponse",
    "ExecutionResult",
    "MetricsSummary",
    "OptimizationAction",
    "OptimizationPlan",
    "PlanListItem",
    "PlanListResponse",
]
