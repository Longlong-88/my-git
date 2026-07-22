"""用量计量服务 — Token / Session / API Call 三层计量。

计量维度:
    1. Token 用量 — 按模型统计 prompt/completion tokens
    2. Session 用量 — 累计会话数 (区分模型)
    3. API Call 用量 — API 请求次数 (区分端点)

用途:
    - 订阅计划用量限制检查
    - 月度账单生成
    - 用量达到 80% 阈值时触发升级引导
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger("cost_control.usage")


# ── 数据类 ────────────────────────────────────────────────────────────────────

@dataclass
class TokenUsage:
    """Token 用量统计。"""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    model_breakdown: dict[str, int] = field(default_factory=dict)  # model → tokens


@dataclass
class SessionUsage:
    """Session 用量统计。"""
    total_sessions: int = 0
    active_sessions: int = 0
    model_breakdown: dict[str, int] = field(default_factory=dict)


@dataclass
class ApiCallUsage:
    """API 调用次数统计。"""
    total_calls: int = 0
    endpoint_breakdown: dict[str, int] = field(default_factory=dict)  # endpoint → count


@dataclass
class UsageSnapshot:
    """完整用量快照 (用于定期计量)。"""
    user_id: str
    period_start: datetime
    period_end: datetime
    tokens: TokenUsage = field(default_factory=TokenUsage)
    sessions: SessionUsage = field(default_factory=SessionUsage)
    api_calls: ApiCallUsage = field(default_factory=ApiCallUsage)
    total_cost: float = 0.0


# ── 服务 ──────────────────────────────────────────────────────────────────────

class UsageService:
    """用量计量服务。

    提供三种维度的用量查询:
        - Token 维度: 从 token_usage 表聚合
        - Session 维度: 从 sessions 表统计
        - API Call 维度: 从 audit_logs 表近似统计
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    # ── Token 用量 ──────────────────────────────────────────────────────

    def get_token_usage(
        self,
        user_id: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> TokenUsage:
        """查询 Token 用量。

        Args:
            user_id: 可选，按用户过滤 (通过 session 关联)
            start: 可选，开始时间
            end: 可选，结束时间
        """
        conditions = ["1=1"]
        params: dict[str, Any] = {}

        if user_id:
            conditions.append("s.user_id = :user_id")
            params["user_id"] = user_id
        if start:
            conditions.append("tu.created_at >= :start")
            params["start"] = start.isoformat()
        if end:
            conditions.append("tu.created_at <= :end")
            params["end"] = end.isoformat()

        where = " AND ".join(conditions)

        sql = f"""
            SELECT
                COALESCE(SUM(tu.prompt_tokens), 0) AS prompt_tokens,
                COALESCE(SUM(tu.completion_tokens), 0) AS completion_tokens,
                COALESCE(SUM(tu.total_tokens), 0) AS total_tokens
            FROM token_usage tu
            JOIN sessions s ON s.id = tu.session_id
            WHERE {where}
        """
        row = self.db.execute(text(sql), params).fetchone()
        if not row:
            return TokenUsage()

        # 按模型拆分
        model_sql = f"""
            SELECT tu.model, COALESCE(SUM(tu.total_tokens), 0) AS cnt
            FROM token_usage tu
            JOIN sessions s ON s.id = tu.session_id
            WHERE {where}
            GROUP BY tu.model
            ORDER BY cnt DESC
        """
        model_rows = self.db.execute(text(model_sql), params).fetchall()
        model_breakdown = {row[0]: int(row[1]) for row in model_rows}

        return TokenUsage(
            prompt_tokens=int(row[0]),
            completion_tokens=int(row[1]),
            total_tokens=int(row[2]),
            model_breakdown=model_breakdown,
        )

    # ── Session 用量 ────────────────────────────────────────────────────

    def get_session_usage(
        self,
        user_id: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> SessionUsage:
        """查询 Session 用量。"""
        conditions = ["1=1"]
        params: dict[str, Any] = {}

        if user_id:
            conditions.append("s.user_id = :user_id")
            params["user_id"] = user_id
        if start:
            conditions.append("s.created_at >= :start")
            params["start"] = start.isoformat()
        if end:
            conditions.append("s.created_at <= :end")
            params["end"] = end.isoformat()

        where = " AND ".join(conditions)

        sql = f"""
            SELECT
                COUNT(*) AS total_sessions,
                COALESCE(SUM(CASE WHEN s.status = 'active' THEN 1 ELSE 0 END), 0) AS active_sessions
            FROM sessions s
            WHERE {where}
        """
        row = self.db.execute(text(sql), params).fetchone()
        if not row:
            return SessionUsage()

        # 按模型拆分
        model_sql = f"""
            SELECT s.model, COUNT(*) AS cnt
            FROM sessions s
            WHERE {where}
            GROUP BY s.model
            ORDER BY cnt DESC
        """
        model_rows = self.db.execute(text(model_sql), params).fetchall()
        model_breakdown = {row[0]: int(row[1]) for row in model_rows}

        return SessionUsage(
            total_sessions=int(row[0]),
            active_sessions=int(row[1]),
            model_breakdown=model_breakdown,
        )

    # ── API Call 用量 ────────────────────────────────────────────────────

    def get_api_call_usage(
        self,
        user_id: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> ApiCallUsage:
        """查询 API 调用次数 (从 audit_logs 估算)。"""
        conditions = ["1=1"]
        params: dict[str, Any] = {}

        if user_id:
            conditions.append("al.user_id = :user_id")
            params["user_id"] = user_id
        if start:
            conditions.append("al.created_at >= :start")
            params["start"] = start.isoformat()
        if end:
            conditions.append("al.created_at <= :end")
            params["end"] = end.isoformat()

        where = " AND ".join(conditions)

        sql = f"SELECT COUNT(*) FROM audit_logs al WHERE {where}"
        row = self.db.execute(text(sql), params).fetchone()
        total = int(row[0]) if row else 0

        # 按端点拆分
        ep_sql = f"""
            SELECT al.endpoint, COUNT(*) AS cnt
            FROM audit_logs al
            WHERE {where}
            GROUP BY al.endpoint
            ORDER BY cnt DESC
            LIMIT 20
        """
        ep_rows = self.db.execute(text(ep_sql), params).fetchall()
        ep_breakdown = {row[0]: int(row[1]) for row in ep_rows}

        return ApiCallUsage(
            total_calls=total,
            endpoint_breakdown=ep_breakdown,
        )

    # ── 完整用量快照 ────────────────────────────────────────────────────

    def get_usage_snapshot(
        self,
        user_id: str,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> UsageSnapshot:
        """获取完整用量快照 (三项指标 + 成本)。"""
        if not period_end:
            period_end = datetime.utcnow()
        if not period_start:
            period_start = period_end - timedelta(days=30)

        tokens = self.get_token_usage(user_id, period_start, period_end)
        sessions = self.get_session_usage(user_id, period_start, period_end)
        api_calls = self.get_api_call_usage(user_id, period_start, period_end)

        # 成本汇总
        cost_sql = """
            SELECT COALESCE(SUM(s.total_cost), 0)
            FROM sessions s
            WHERE s.user_id = :user_id
              AND s.created_at >= :start
              AND s.created_at <= :end
        """
        cost_row = self.db.execute(
            text(cost_sql),
            {"user_id": user_id, "start": period_start.isoformat(), "end": period_end.isoformat()},
        ).fetchone()
        total_cost = float(cost_row[0]) if cost_row else 0.0

        return UsageSnapshot(
            user_id=user_id,
            period_start=period_start,
            period_end=period_end,
            tokens=tokens,
            sessions=sessions,
            api_calls=api_calls,
            total_cost=total_cost,
        )

    # ── 用量百分比检查 ──────────────────────────────────────────────────

    def check_usage_threshold(
        self,
        user_id: str,
        plan_limits: dict[str, int],
    ) -> dict[str, Any]:
        """检查用量是否达到阈值 (用于升级引导)。

        Args:
            user_id: 用户 ID
            plan_limits: 计划限制 {"max_sessions": 100, "max_tokens": 100000, ...}

        Returns:
            {
                "approaching_limit": bool,     # 是否有任何指标 >=80%
                "exceeded": bool,              # 是否有任何指标超限
                "metrics": { metric: { used, limit, percent } }
            }
        """
        now = datetime.utcnow()
        period_start = now.replace(day=1)  # 月初
        snapshot = self.get_usage_snapshot(user_id, period_start, now)

        metrics: dict[str, dict[str, Any]] = {}
        approaching = False
        exceeded = False

        check_map = {
            "max_tokens": ("tokens", snapshot.tokens.total_tokens),
            "max_sessions": ("sessions", snapshot.sessions.total_sessions),
            "max_api_calls": ("api_calls", snapshot.api_calls.total_calls),
        }

        for limit_key, (metric_key, used) in check_map.items():
            limit_val = plan_limits.get(limit_key)
            if limit_val and limit_val > 0:
                percent = round(used / limit_val * 100, 1)
                metrics[metric_key] = {
                    "used": used,
                    "limit": limit_val,
                    "percent": percent,
                }
                if percent >= 100:
                    exceeded = True
                if percent >= 80:
                    approaching = True

        return {
            "approaching_limit": approaching,
            "exceeded": exceeded,
            "metrics": metrics,
            "period_start": period_start.isoformat(),
            "period_end": now.isoformat(),
        }
