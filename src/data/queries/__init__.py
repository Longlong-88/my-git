"""数据查询辅助 — 共享数据访问层。

每个子模块处理特定领域。所有函数在此重导出，
从 ``src.data.queries`` 导入即可获取全部内容。
"""

from src.data.queries._budgets import (
    get_budget_alert_history,
    get_budget_detail,
    get_budget_overview,
    get_daily_spend_current_month,
)
from src.data.queries._daily import (
    get_daily_trends,
    get_daily_trends_date_filtered,
)
from src.data.queries._models import (
    get_model_distribution,
    get_project_summaries,
)
from src.data.queries._monitoring import (
    get_latency_stats_by_model,
    get_slo_freshness,
    get_slo_latency_durations,
    get_slo_session_counts,
    get_slow_sessions,
)
from src.data.queries._optimizations import (
    get_auto_apply_summary,
    get_daily_optimization_savings,
    get_optimization_log,
    get_optimization_rules,
    get_savings_by_rule_type,
    get_savings_trend,
)
from src.data.queries._overview import (
    get_cache_hit_rate,
    get_overview_metrics,
)
from src.data.queries._router import get_router_log
from src.data.queries._sessions import (
    count_sessions,
    get_all_sessions,
    get_all_sessions_date_filtered,
    get_distinct_models,
    get_distinct_projects,
    get_recent_sessions,
    get_session_detail,
)
from src.data.queries._tools import (
    get_tool_latency_stats,
    get_tool_usage_stats,
)

__all__ = [
    # Overview
    "get_overview_metrics",
    "get_cache_hit_rate",
    # Daily
    "get_daily_trends",
    "get_daily_trends_date_filtered",
    # Sessions
    "count_sessions",
    "get_recent_sessions",
    "get_all_sessions",
    "get_all_sessions_date_filtered",
    "get_session_detail",
    "get_distinct_projects",
    "get_distinct_models",
    # Models & Projects
    "get_model_distribution",
    "get_project_summaries",
    # Tools
    "get_tool_usage_stats",
    "get_tool_latency_stats",
    # Optimizations
    "get_optimization_rules",
    "get_optimization_log",
    "get_savings_by_rule_type",
    "get_auto_apply_summary",
    "get_savings_trend",
    "get_daily_optimization_savings",
    # Budgets
    "get_budget_overview",
    "get_budget_detail",
    "get_budget_alert_history",
    "get_daily_spend_current_month",
    # Router
    "get_router_log",
    # Monitoring (SLO, slow sessions, latency)
    "get_slo_session_counts",
    "get_slo_latency_durations",
    "get_slo_freshness",
    "get_slow_sessions",
    "get_latency_stats_by_model",
]
