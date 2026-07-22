"""优化规则服务 — 规则 CRUD 和测试的业务逻辑。

从 optimization 路由器中提取，使路由处理函数保持精简。
"""

from __future__ import annotations

import json
import math
from typing import Any

from src.analysis.rule_engine import test_rule, validate_rule_sql
from src.core.database import Database
from src.utils.logging_setup import get_logger

_logger = get_logger("optimization_service")


def _sanitize_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replace NaN values with None so JSON serialization works."""
    for d in records:
        for k, v in d.items():
            if isinstance(v, float) and math.isnan(v):
                d[k] = None
    return records


def _parse_pattern_params(raw: str | None) -> dict[str, Any] | None:
    """Parse pattern_params JSON string from DB into dict, or None."""
    if raw is None:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


class OptimizationServiceError(Exception):
    """Raised when a rule operation fails for business-logic reasons."""


RULE_TEMPLATES: list[dict[str, Any]] = [
    {
        "name": "Expensive Session Detector",
        "description": "Detect sessions with total cost above a threshold.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, total_cost_rmb as input_tokens FROM cost_summaries WHERE total_cost_rmb > ?",
        "threshold": 1.0,
        "suggestion": "Expensive session detected: cost exceeds ¥{threshold}",
        "severity": "high",
    },
    {
        "name": "Idle Session Detector",
        "description": "Detect sessions running longer than expected.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, duration_minutes as input_tokens FROM cost_summaries WHERE duration_minutes > ?",
        "threshold": 120.0,
        "suggestion": "Long-running session: duration exceeds {threshold} minutes",
        "severity": "medium",
    },
    {
        "name": "Low Efficiency Session",
        "description": "Detect sessions with low tokens-per-RMB efficiency.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, tokens_per_rmb as input_tokens FROM cost_summaries WHERE tokens_per_rmb < ? AND tokens_per_rmb > 0",
        "threshold": 5000.0,
        "suggestion": "Low efficiency: fewer than {threshold} tokens per RMB",
        "severity": "low",
    },
    {
        "name": "High Output Token Session",
        "description": "Detect sessions with unusually high output token usage.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, total_output_tokens as input_tokens FROM cost_summaries WHERE total_output_tokens > ?",
        "threshold": 10000.0,
        "suggestion": "High output tokens ({affected_tokens}) exceed {threshold} threshold",
        "severity": "medium",
    },
]


class OptimizationService:
    """Business logic for optimization rules — validation, creation, updates."""

    def __init__(self, db: Database) -> None:
        self._db = db

    # -- Templates ----------------------------------------------------------

    def get_templates(self) -> list[dict[str, Any]]:
        return RULE_TEMPLATES

    # -- Read ---------------------------------------------------------------

    def list_rules(self) -> list[dict[str, Any]]:
        rows = self._db.fetch_all(
            "SELECT id, rule_name, rule_type, threshold, suggestion, "
            "severity, enabled, last_triggered "
            "FROM optimization_rules ORDER BY severity DESC, rule_name ASC"
        )
        if not rows:
            return []
        return _sanitize_records([{
            "id": r["id"], "name": r["rule_name"], "type": r["rule_type"],
            "threshold": r["threshold"], "suggestion": r["suggestion"],
            "severity": r["severity"], "enabled": bool(r["enabled"]),
            "last_triggered": r["last_triggered"],
        } for r in rows])

    def get_log(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._db.fetch_all(
            "SELECT ol.id, ol.rule_id, ol.session_id, ol.detected_pattern, "
            "ol.pattern_key, ol.pattern_params, "
            "ol.affected_tokens, ol.potential_savings_rmb, "
            "ol.was_applied, ol.created_at, r.rule_name, r.severity "
            "FROM optimization_log ol "
            "JOIN optimization_rules r ON r.id = ol.rule_id "
            "ORDER BY ol.created_at DESC LIMIT ?", (limit,)
        )
        if not rows:
            return []
        return _sanitize_records([{
            "id": r["id"], "rule_name": r["rule_name"],
            "severity": r["severity"], "session_id": r["session_id"],
            "pattern": r["detected_pattern"],
            "pattern_key": r.get("pattern_key"),
            "pattern_params": _parse_pattern_params(r.get("pattern_params")),
            "affected_tokens": r["affected_tokens"],
            "savings_rmb": r["potential_savings_rmb"],
            "was_applied": bool(r["was_applied"]),
            "created_at": r["created_at"],
        } for r in rows])

    # -- Validation ---------------------------------------------------------

    def validate_rule_input(
        self,
        condition_sql: str,
        severity: str,
        rule_name: str,
        exclude_id: int | None = None,
    ) -> None:
        """Validate rule fields. Raises OptimizationServiceError on failure."""
        valid, error = validate_rule_sql(condition_sql)
        if not valid:
            raise OptimizationServiceError(f"SQL 验证失败：{error}")

        if severity not in ("low", "medium", "high", "critical"):
            raise OptimizationServiceError(
                f"严重程度必须是 low、medium、high 或 critical；得到 '{severity}'"
            )

        existing = self._db.get_rule_by_name(rule_name)
        if existing and (exclude_id is None or existing["id"] != exclude_id):
            raise OptimizationServiceError(
                f"规则 '{rule_name}' 已存在"
            )

    # -- Create -------------------------------------------------------------

    def create_rule(self, **kwargs: Any) -> dict[str, Any]:
        self.validate_rule_input(
            condition_sql=kwargs["condition_sql"],
            severity=kwargs.get("severity", "medium"),
            rule_name=kwargs["rule_name"],
        )

        rid = self._db.insert_rule(
            rule_name=kwargs["rule_name"],
            rule_type=kwargs.get("rule_type", "custom_sql"),
            condition_sql=kwargs["condition_sql"],
            threshold=kwargs.get("threshold", 0.0),
            suggestion=kwargs.get("suggestion", ""),
            severity=kwargs.get("severity", "medium"),
            enabled=True,
        )
        return self._get_rule_by_id(rid)

    # -- Update -------------------------------------------------------------

    def update_rule(self, rule_id: int, **kwargs: Any) -> dict[str, Any]:
        self._check_seed_protected(rule_id)
        self._check_rule_exists(rule_id)

        if kwargs.get("condition_sql") is not None:
            valid, error = validate_rule_sql(kwargs["condition_sql"])
            if not valid:
                raise OptimizationServiceError(f"SQL 验证失败：{error}")

        if kwargs.get("rule_name") is not None:
            existing = self._db.get_rule_by_name(kwargs["rule_name"])
            if existing and existing["id"] != rule_id:
                raise OptimizationServiceError(
                    f"规则名称 '{kwargs['rule_name']}' 已被占用"
                )

        self._db.update_rule(rule_id, **kwargs)
        return self._get_rule_by_id(rule_id)

    # -- Delete -------------------------------------------------------------

    def delete_rule(self, rule_id: int) -> None:
        self._check_seed_protected(rule_id)
        if not self._db.delete_rule(rule_id):
            raise OptimizationServiceError(f"规则 {rule_id} 未找到")

    # -- Toggle -------------------------------------------------------------

    def toggle_rule(self, rule_id: int, enabled: bool) -> dict[str, Any]:
        self._db.toggle_rule_enabled(rule_id, enabled)
        return self._get_rule_by_id(rule_id)

    # -- Test ---------------------------------------------------------------

    def test_rule(self, rule_data: dict[str, Any]) -> dict[str, Any]:
        return test_rule(self._db, rule_data)

    # -- Internal helpers ---------------------------------------------------

    def _get_rule_by_id(self, rule_id: int) -> dict[str, Any]:
        row = self._db.fetch_one(
            "SELECT * FROM optimization_rules WHERE id = ?", (rule_id,)
        )
        if row is None:
            raise OptimizationServiceError(f"规则 {rule_id} 操作后未找到")
        return {
            "id": row["id"],
            "name": row["rule_name"],
            "type": row["rule_type"],
            "threshold": row["threshold"],
            "suggestion": row["suggestion"],
            "severity": row["severity"],
            "enabled": bool(row["enabled"]),
            "last_triggered": row["last_triggered"],
        }

    def _check_seed_protected(self, rule_id: int) -> None:
        if rule_id in Database.SEED_RULE_IDS:
            raise OptimizationServiceError("种子规则不能修改或删除")

    def _check_rule_exists(self, rule_id: int) -> None:
        row = self._db.fetch_one(
            "SELECT id FROM optimization_rules WHERE id = ?", (rule_id,)
        )
        if row is None:
            raise OptimizationServiceError(f"规则 {rule_id} 未找到")


# Module-level singleton
_service_instance: OptimizationService | None = None


def get_optimization_service(db: Database | None = None) -> OptimizationService:
    """Return a OptimizationService for the given database (or default singleton)."""
    global _service_instance
    if db is not None:
        return OptimizationService(db)
    if _service_instance is None:
        from src.core.database import get_db as _core_get_db
        _service_instance = OptimizationService(_core_get_db())
    return _service_instance
