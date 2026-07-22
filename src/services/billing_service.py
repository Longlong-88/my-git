"""账单服务 — 月度账单生成、明细查询、CSV/PDF 导出。

账单结构:
    {
        "billing_period": "2026-06",
        "user_id": "user-123",
        "plan_name": "Pro",
        "total_cost": 42.50,
        "currency": "USD",
        "line_items": [
            {"model": "claude-opus-4-8", "tokens": 500000, "cost": 25.00},
            {"model": "claude-sonnet-4-6", "tokens": 350000, "cost": 17.50},
        ],
        "generated_at": "2026-07-01T00:00:00Z"
    }
"""

from __future__ import annotations

import csv
import io
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger("cost_control.billing")


# ── 数据类 ────────────────────────────────────────────────────────────────────

@dataclass
class LineItem:
    """账单行项目。"""
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    session_count: int = 0
    cost: float = 0.0


@dataclass
class Bill:
    """月度账单。"""
    billing_period: str           # "2026-06"
    user_id: str
    plan_name: str
    total_cost: float
    currency: str
    line_items: list[LineItem] = field(default_factory=list)
    generated_at: str = ""


# ── 服务 ──────────────────────────────────────────────────────────────────────

class BillingService:
    """账单服务 — 从用量数据生成账单。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def generate_monthly_bill(
        self,
        user_id: str,
        year: int,
        month: int,
    ) -> Bill:
        """生成指定月份的账单。

        Args:
            user_id: 用户 ID
            year: 年份 (如 2026)
            month: 月份 (1-12)
        """
        from src.services.usage_service import UsageService

        usage_svc = UsageService(self.db)

        period_start = datetime(year, month, 1)
        if month == 12:
            period_end = datetime(year + 1, 1, 1)
        else:
            period_end = datetime(year, month + 1, 1)

        # 查询用量
        _tokens = usage_svc.get_token_usage(user_id, period_start, period_end)
        _sessions = usage_svc.get_session_usage(user_id, period_start, period_end)

        # 查询成本明细 (按模型)
        cost_sql = """
            SELECT
                COALESCE(s.model, 'unknown') AS model,
                COUNT(*) AS session_count,
                COALESCE(SUM(tu.prompt_tokens), 0) AS prompt_tokens,
                COALESCE(SUM(tu.completion_tokens), 0) AS completion_tokens,
                COALESCE(SUM(tu.total_tokens), 0) AS total_tokens,
                COALESCE(SUM(s.total_cost), 0.0) AS cost
            FROM sessions s
            LEFT JOIN token_usage tu ON tu.session_id = s.id
            WHERE s.user_id = :user_id
              AND s.created_at >= :start
              AND s.created_at < :end
            GROUP BY s.model
            ORDER BY cost DESC
        """
        rows = self.db.execute(text(cost_sql), {
            "user_id": user_id,
            "start": period_start.isoformat(),
            "end": period_end.isoformat(),
        }).fetchall()

        line_items = [
            LineItem(
                model=row[0],
                prompt_tokens=int(row[2] or 0),
                completion_tokens=int(row[3] or 0),
                total_tokens=int(row[4] or 0),
                session_count=int(row[1] or 0),
                cost=float(row[5] or 0),
            )
            for row in rows
        ]

        total_cost = sum(li.cost for li in line_items)

        # 获取计划名称
        plan_name = "Free"
        try:
            from src.services.subscription_service import get_effective_plan
            plan = get_effective_plan(self.db, int(user_id))
            if plan:
                plan_name = plan.name
        except Exception:
            pass

        return Bill(
            billing_period=f"{year}-{month:02d}",
            user_id=user_id,
            plan_name=plan_name,
            total_cost=round(total_cost, 4),
            currency="USD",
            line_items=line_items,
            generated_at=datetime.utcnow().isoformat(),
        )

    def get_billing_history(
        self,
        user_id: str,
        months: int = 12,
    ) -> list[dict[str, Any]]:
        """获取用户月度成本历史 (用于趋势图)。

        Returns:
            [{"period": "2026-06", "total_cost": 42.50, "session_count": 230}, ...]
        """
        sql = """
            SELECT
                strftime('%Y-%m', s.created_at) AS period,
                COUNT(*) AS session_count,
                COALESCE(SUM(s.total_cost), 0.0) AS total_cost
            FROM sessions s
            WHERE s.user_id = :user_id
            GROUP BY period
            ORDER BY period DESC
            LIMIT :months
        """
        rows = self.db.execute(text(sql), {"user_id": user_id, "months": months}).fetchall()

        return [
            {
                "period": row[0],
                "session_count": int(row[1]),
                "total_cost": round(float(row[2]), 4),
            }
            for row in rows
        ]

    def export_bill_csv(self, bill: Bill) -> str:
        """将账单导出为 CSV 字符串。"""
        output = io.StringIO()
        writer = csv.writer(output)

        # 头部
        writer.writerow(["账单周期", bill.billing_period])
        writer.writerow(["用户 ID", bill.user_id])
        writer.writerow(["计划", bill.plan_name])
        writer.writerow(["总成本", f"${bill.total_cost:.4f} {bill.currency}"])
        writer.writerow(["生成时间", bill.generated_at])
        writer.writerow([])

        # 行项目
        writer.writerow(["模型", "Prompt Tokens", "Completion Tokens", "总 Tokens", "会话数", "成本 (USD)"])
        for item in bill.line_items:
            writer.writerow([
                item.model,
                item.prompt_tokens,
                item.completion_tokens,
                item.total_tokens,
                item.session_count,
                f"{item.cost:.4f}",
            ])

        return output.getvalue()

    def export_bill_json(self, bill: Bill) -> str:
        """将账单导出为 JSON 字符串。"""
        return json.dumps({
            "billing_period": bill.billing_period,
            "user_id": bill.user_id,
            "plan_name": bill.plan_name,
            "total_cost": bill.total_cost,
            "currency": bill.currency,
            "line_items": [
                {
                    "model": li.model,
                    "prompt_tokens": li.prompt_tokens,
                    "completion_tokens": li.completion_tokens,
                    "total_tokens": li.total_tokens,
                    "session_count": li.session_count,
                    "cost": li.cost,
                }
                for li in bill.line_items
            ],
            "generated_at": bill.generated_at,
        }, indent=2, ensure_ascii=False)
