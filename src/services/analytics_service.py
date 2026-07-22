"""高级分析服务 — 将归因、对比、预测和异常请求
分发到正确的分析模块。

从 analytics 路由器中提取，使路由处理函数保持精简。
"""

from __future__ import annotations

from typing import Any

from src.analysis.anomaly_detector import (
    detect_anomalies,
    detect_anomalies_with_daily,
    detect_daily_cost_anomalies,
    detect_daily_spike_anomaly,
)
from src.analysis.cost_attribution import (
    attribute_cost_by_day_of_week,
    attribute_cost_by_duration_bucket,
    attribute_cost_by_model_project,
    attribute_cost_by_time_of_day,
    attribute_cost_by_tool_type,
    get_weekly_cost_breakdown,
)
from src.analysis.cost_predictor import backtest_accuracy, forecast
from src.analysis.period_comparison import compare_periods
from src.core.database import Database
from src.utils.logging_setup import get_logger

_logger = get_logger("analytics_service")

VALID_DIMENSIONS = frozenset({
    "model_project", "tool", "time_of_day", "day_of_week", "duration", "weekly",
})
VALID_PERIODS = frozenset({"day", "week", "month"})
VALID_METRICS = frozenset({"cost", "tokens", "sessions"})
VALID_GROUP_BYS = frozenset({"model", "project", "overall"})
VALID_FORECAST_METHODS = frozenset({"sma", "ema", "double_ema", "linear", "ensemble"})
VALID_ANOMALY_METHODS = frozenset({"zscore", "iqr", "moving_avg", "ensemble", "daily", "combined"})
VALID_BACKTEST_METHODS = frozenset({"sma", "ema", "linear"})


class AnalyticsServiceError(Exception):
    """Raised when an analytics operation receives invalid parameters."""


class AnalyticsService:
    """Business logic for advanced analytics — validation and dispatch."""

    def __init__(self, db: Database) -> None:
        self._db = db

    # -- Attribution --------------------------------------------------------

    def get_attribution(self, dimension: str) -> list[dict[str, Any]]:
        if dimension not in VALID_DIMENSIONS:
            raise AnalyticsServiceError(
                f"无效的维度 '{dimension}'。有效值：{sorted(VALID_DIMENSIONS)}"
            )

        if dimension == "model_project":
            df = attribute_cost_by_model_project(self._db)
            if df.empty:
                return []
            return [
                {
                    "dimension_key": f"{r['model']} x {r['project']}",
                    "dimension_type": dimension,
                    "session_count": r["session_count"],
                    "total_cost_rmb": r["total_cost_rmb"],
                    "pct_of_total": r["pct_of_total"],
                    "sub_items": [
                        {"key": "model", "value": r["model"]},
                        {"key": "project", "value": r["project"]},
                    ],
                }
                for _, r in df.iterrows()
            ]

        if dimension == "tool":
            data = attribute_cost_by_tool_type(self._db)
            return [
                {
                    "dimension_key": d["tool_name"],
                    "dimension_type": dimension,
                    "session_count": d["call_count"],
                    "total_cost_rmb": d["est_cost_rmb"],
                    "pct_of_total": d["pct"],
                    "sub_items": [],
                }
                for d in data
            ]

        if dimension == "time_of_day":
            data = attribute_cost_by_time_of_day(self._db)
            return [
                {
                    "dimension_key": d["bucket"],
                    "dimension_type": dimension,
                    "session_count": d["session_count"],
                    "total_cost_rmb": d["total_cost_rmb"],
                    "pct_of_total": d["pct"],
                    "sub_items": [],
                }
                for d in data
            ]

        if dimension == "day_of_week":
            data = attribute_cost_by_day_of_week(self._db)
            return [
                {
                    "dimension_key": d["day_name"],
                    "dimension_type": dimension,
                    "session_count": d["session_count"],
                    "total_cost_rmb": d["total_cost_rmb"],
                    "pct_of_total": d["pct"],
                    "sub_items": [],
                }
                for d in data
            ]

        if dimension == "duration":
            data = attribute_cost_by_duration_bucket(self._db)
            return [
                {
                    "dimension_key": d["bucket"],
                    "dimension_type": dimension,
                    "session_count": d["session_count"],
                    "total_cost_rmb": d["total_cost_rmb"],
                    "pct_of_total": d["pct"],
                    "sub_items": [],
                }
                for d in data
            ]

        # dimension == "weekly"
        data = get_weekly_cost_breakdown(self._db)
        return [
            {
                "dimension_key": d["week_label"],
                "dimension_type": dimension,
                "session_count": d["sessions"],
                "total_cost_rmb": d["total_cost_rmb"],
                "pct_of_total": round(d["avg_daily_cost"], 2),
                "sub_items": [],
            }
            for d in data
        ]

    # -- Period Comparison --------------------------------------------------

    def get_period_comparison(
        self, period: str, metric: str, group_by: str,
    ) -> list[dict[str, Any]]:
        if period not in VALID_PERIODS:
            raise AnalyticsServiceError(
                f"无效的周期 '{period}'。有效值：{sorted(VALID_PERIODS)}"
            )
        if metric not in VALID_METRICS:
            raise AnalyticsServiceError(
                f"无效的指标 '{metric}'。有效值：{sorted(VALID_METRICS)}"
            )
        if group_by not in VALID_GROUP_BYS:
            raise AnalyticsServiceError(
                f"无效的分组方式 '{group_by}'。有效值：{sorted(VALID_GROUP_BYS)}"
            )

        return compare_periods(self._db, period=period, metric=metric, group_by=group_by)

    # -- Forecast -----------------------------------------------------------

    def get_forecast(self, days: int, method: str) -> dict[str, Any]:
        if method not in VALID_FORECAST_METHODS:
            raise AnalyticsServiceError(
                f"无效的方法 '{method}'。有效值：{sorted(VALID_FORECAST_METHODS)}"
            )
        if days < 1 or days > 90:
            raise AnalyticsServiceError(f"天数必须在 1-90 之间，得到 {days}")

        result = forecast(self._db, days=days, method=method)
        return {
            "method": result["method"],
            "forecast_days": result["forecast_days"],
            "data_points_used": result["data_points_used"],
            "last_historical_date": result["last_historical_date"],
            "predictions": result["predictions"],
        }

    def get_backtest(self, method: str, holdout_days: int) -> dict[str, Any]:
        if method not in VALID_BACKTEST_METHODS:
            raise AnalyticsServiceError(
                f"回测仅支持 sma、ema、linear。得到：{method}"
            )
        if holdout_days < 1 or holdout_days > 30:
            raise AnalyticsServiceError(
                f"holdout_days 必须在 1-30 之间，得到 {holdout_days}"
            )

        return backtest_accuracy(self._db, method=method, holdout_days=holdout_days)

    # -- Anomalies ----------------------------------------------------------

    def get_anomalies(
        self, method: str, threshold: float, window_days: int,
    ) -> list[dict[str, Any]]:
        if method not in VALID_ANOMALY_METHODS:
            raise AnalyticsServiceError(
                f"无效的方法 '{method}'。有效值：{sorted(VALID_ANOMALY_METHODS)}"
            )

        if method in ("combined", "daily"):
            if method == "combined":
                result = detect_anomalies_with_daily(
                    self._db, threshold, window_days
                )
                anomalies: list[dict[str, Any]] = []

                # 会话级异常
                session_result = result.get("session_anomalies", {})
                for metric_key, item_list in [
                    ("cost", session_result.get("cost_anomalies", [])),
                    ("tokens", session_result.get("token_anomalies", [])),
                    ("tool_calls", session_result.get("tool_anomalies", [])),
                ]:
                    for a in item_list:
                        anomalies.append({
                            "session_id": a["session_id"],
                            "metric": metric_key,
                            "value": a["value"],
                            "score": a.get("score", 0),
                            "mean": a["mean"],
                            "method": a.get("method", "ensemble"),
                            "severity": a.get("severity", "moderate"),
                            "cost_rmb": a.get("cost_rmb"),
                            "tokens": a.get("tokens"),
                            "anomaly_type": "session",
                        })

                # 日级异常
                daily_result = result.get("daily_anomalies", {})
                for a in daily_result.get("daily_anomalies", []):
                    anomalies.append({
                        "date": a["date"],
                        "metric": "daily_cost",
                        "value": a["value"],
                        "score": a.get("score", 0),
                        "mean": a.get("baseline", 0),
                        "method": a.get("method", "daily_trend"),
                        "severity": a.get("severity", "moderate"),
                        "cost_rmb": a["value"],
                        "anomaly_type": "daily",
                        "daily_type": a.get("type"),
                        "contributors": a.get("contributors", []),
                    })

                # 突增突降模式
                spike_pattern = result.get("spike_pattern", {})
                if spike_pattern.get("detected", False):
                    anomalies.append({
                        "date": spike_pattern["spike_date"],
                        "metric": "spike_drop_pattern",
                        "value": spike_pattern["spike_cost"],
                        "score": spike_pattern.get("spike_ratio", 0),
                        "mean": spike_pattern.get("drop_cost", 0),
                        "method": "spike_pattern",
                        "severity": spike_pattern.get("severity", "moderate"),
                        "cost_rmb": spike_pattern["spike_cost"],
                        "anomaly_type": "spike_pattern",
                        "spike_date": spike_pattern["spike_date"],
                        "drop_date": spike_pattern["drop_date"],
                        "contributors": spike_pattern.get("contributors", []),
                    })

                return anomalies
            else:
                result = detect_daily_cost_anomalies(self._db, window_days=window_days)
                anomalies = []
                for a in result.get("daily_anomalies", []):
                    anomalies.append({
                        "date": a["date"],
                        "metric": "daily_cost",
                        "value": a["value"],
                        "score": a.get("score", 0),
                        "mean": a.get("baseline", 0),
                        "method": a.get("method", "daily_trend"),
                        "severity": a.get("severity", "moderate"),
                        "cost_rmb": a["value"],
                        "anomaly_type": "daily",
                        "daily_type": a.get("type"),
                        "contributors": a.get("contributors", []),
                    })
                return anomalies

        result = detect_anomalies(
            self._db, method=method, threshold=threshold, window_days=window_days,
        )

        session_anomalies: list[dict[str, Any]] = []
        for metric_key, item_list in [
            ("cost", result.get("cost_anomalies", [])),
            ("tokens", result.get("token_anomalies", [])),
            ("tool_calls", result.get("tool_anomalies", [])),
        ]:
            for a in item_list:
                session_anomalies.append({
                    "session_id": a["session_id"],
                    "metric": metric_key,
                    "value": a["value"],
                    "score": a.get("z_score", a.get("score", 0)),
                    "mean": a["mean"],
                    "method": method,
                    "severity": a.get("severity", "moderate"),
                    "cost_rmb": a.get("cost_rmb"),
                    "tokens": a.get("tokens"),
                    "anomaly_type": "session",
                })
        return session_anomalies

    def get_anomalies_summary(
        self, method: str, threshold: float, window_days: int,
    ) -> dict[str, Any]:
        if method not in VALID_ANOMALY_METHODS:
            raise AnalyticsServiceError(
                f"无效的方法 '{method}'。有效值：{sorted(VALID_ANOMALY_METHODS)}"
            )

        if method == "combined":
            result = detect_anomalies_with_daily(self._db, threshold, window_days)

            session_result = result.get("session_anomalies", {})
            daily_result = result.get("daily_anomalies", {})
            spike_pattern = result.get("spike_pattern", {})

            by_severity = {"minor": 0, "moderate": 0, "severe": 0}
            session_by_sev = session_result.get("by_severity", {})
            daily_by_sev = daily_result.get("by_severity", {})
            for sev in ("minor", "moderate", "severe"):
                by_severity[sev] = session_by_sev.get(sev, 0) + daily_by_sev.get(sev, 0)

            if spike_pattern.get("detected", False):
                sev = spike_pattern.get("severity", "moderate")
                by_severity[sev] = by_severity.get(sev, 0) + 1

            return {
                "method": "combined",
                "total_anomalies": result.get("total_anomalies", 0),
                "has_severe_anomalies": result.get("has_severe_anomalies", False),
                "unique_sessions": session_result.get("unique_sessions", 0),
                "by_severity": by_severity,
                "by_type": {
                    "session": session_result.get("total_anomalies", 0),
                    "daily": daily_result.get("total_anomalies", 0),
                    "spike_pattern": 1 if spike_pattern.get("detected", False) else 0,
                },
                "baseline": daily_result.get("baseline"),
                "spike_pattern": (
                    spike_pattern if spike_pattern.get("detected", False) else None
                ),
            }

        if method == "daily":
            result = detect_daily_cost_anomalies(self._db, window_days=window_days)
            return {
                "method": "daily",
                "total_anomalies": result.get("total_anomalies", 0),
                "unique_sessions": 0,
                "by_severity": result.get(
                    "by_severity", {"minor": 0, "moderate": 0, "severe": 0}
                ),
                "by_type": {
                    "daily": result.get("total_anomalies", 0),
                },
                "baseline": result.get("baseline"),
                "insufficient_data": result.get("insufficient_data", False),
            }

        result = detect_anomalies(
            self._db, method=method, threshold=threshold, window_days=window_days,
        )

        result_by_severity: dict[str, int] = result.get("by_severity", {})
        if not result_by_severity:
            result_by_severity = {"minor": 0, "moderate": 0, "severe": 0}
            all_lists = [
                result.get("cost_anomalies", []),
                result.get("token_anomalies", []),
                result.get("tool_anomalies", []),
            ]
            for a_list in all_lists:
                for a in a_list:
                    sev = a.get("severity", "moderate")
                    result_by_severity[sev] = result_by_severity.get(sev, 0) + 1

        return {
            "method": method,
            "total_anomalies": result.get("total_anomalies", 0),
            "unique_sessions": result.get("unique_sessions", 0),
            "by_severity": result_by_severity,
            "by_metric": {
                "cost": len(result.get("cost_anomalies", [])),
                "tokens": len(result.get("token_anomalies", [])),
                "tool_calls": len(result.get("tool_anomalies", [])),
            },
            "baseline": result.get("baseline"),
            "insufficient_data": result.get("insufficient_data", False),
        }

    # -- Daily Anomalies (NEW) ----------------------------------------------

    def get_daily_anomalies(self, window_days: int = 30) -> dict[str, Any]:
        """获取每日费用异常及根因贡献者。"""
        return detect_daily_cost_anomalies(self._db, window_days=window_days)

    def get_spike_pattern(self, lookback_days: int = 14) -> dict[str, Any]:
        """检查是否存在突增突降模式。"""
        return detect_daily_spike_anomaly(self._db, lookback_days=lookback_days)

    def get_anomaly_summary_for_dashboard(self, window_days: int = 30) -> dict[str, Any]:
        """为 Dashboard 提供简化的异常摘要，突出显示最严重的异常。"""
        result = detect_anomalies_with_daily(self._db, window_days=window_days)

        session_result = result.get("session_anomalies", {})
        daily_result = result.get("daily_anomalies", {})
        spike_pattern = result.get("spike_pattern", {})

        severe_daily = [
            a for a in daily_result.get("daily_anomalies", [])
            if a.get("severity") == "severe"
        ]
        moderate_daily = [
            a for a in daily_result.get("daily_anomalies", [])
            if a.get("severity") == "moderate"
        ]

        display_anomalies: list[dict[str, Any]] = []

        if spike_pattern.get("detected", False):
            display_anomalies.append({
                "type": "spike_pattern",
                "title": "检测到突增突降模式",
                "description": (
                    f"{spike_pattern['spike_date']} 费用突增 "
                    f"¥{spike_pattern['spike_cost']:.2f}，"
                    f"次日骤降至 ¥{spike_pattern['drop_cost']:.2f}"
                ),
                "severity": spike_pattern.get("severity", "moderate"),
                "date": spike_pattern["spike_date"],
                "contributors": spike_pattern.get("contributors", [])[:3],
            })

        for a in severe_daily[:3]:
            display_anomalies.append({
                "type": a.get("type", "daily"),
                "title": f"{a['date']} 检测到{a.get('type', '异常')}",
                "description": (
                    f"费用 ¥{a['value']:.2f}，"
                    f"基准 ¥{a.get('baseline', 0):.2f}"
                ),
                "severity": a.get("severity", "moderate"),
                "date": a["date"],
                "contributors": a.get("contributors", [])[:3],
            })

        for a in moderate_daily[:2]:
            display_anomalies.append({
                "type": a.get("type", "daily"),
                "title": f"{a['date']} 检测到{a.get('type', '异常')}",
                "description": (
                    f"费用 ¥{a['value']:.2f}，"
                    f"基准 ¥{a.get('baseline', 0):.2f}"
                ),
                "severity": a.get("severity", "moderate"),
                "date": a["date"],
                "contributors": a.get("contributors", [])[:2],
            })

        total_count = result.get("total_anomalies", 0)
        has_severe = result.get("has_severe_anomalies", False)

        return {
            "has_anomalies": total_count > 0,
            "has_severe_anomalies": has_severe,
            "total_count": total_count,
            "display_anomalies": display_anomalies[:5],
            "session_anomaly_count": session_result.get("total_anomalies", 0),
            "daily_anomaly_count": daily_result.get("total_anomalies", 0),
            "summary": (
                f"检测到 {total_count} 个异常"
                if total_count > 0 else "暂无异常，系统运行正常"
            ),
        }


# Module-level singleton
_service_instance: AnalyticsService | None = None


def get_analytics_service(db: Database | None = None) -> AnalyticsService:
    """Return an AnalyticsService for the given database (or default singleton)."""
    global _service_instance
    if db is not None:
        return AnalyticsService(db)
    if _service_instance is None:
        from src.core.database import get_db as _core_get_db
        _service_instance = AnalyticsService(_core_get_db())
    return _service_instance
