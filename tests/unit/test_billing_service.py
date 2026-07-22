"""商业核心 — 账单服务单元测试。

覆盖: Bill / LineItem 数据类 / BillingService 初始化。
generate_monthly_bill 需完整 DB schema, 由集成测试覆盖。
"""

from __future__ import annotations

import pytest

from src.services.billing_service import Bill, BillingService, LineItem


class TestLineItem:
    """LineItem 数据类。"""

    def test_default_values(self):
        item = LineItem(model="gpt-4o")
        assert item.model == "gpt-4o"
        assert item.prompt_tokens == 0
        assert item.completion_tokens == 0
        assert item.total_tokens == 0
        assert item.session_count == 0
        assert item.cost == 0.0

    def test_partial_init(self):
        item = LineItem(model="claude-opus-4", cost=12.50, session_count=3)
        assert item.model == "claude-opus-4"
        assert item.cost == 12.50
        assert item.session_count == 3
        assert item.prompt_tokens == 0


class TestBill:
    """Bill 数据类。"""

    def test_bill_creation(self):
        line_items = [
            LineItem(model="gpt-4o", cost=10.0),
            LineItem(model="claude-sonnet", cost=5.0),
        ]
        bill = Bill(
            billing_period="2026-06",
            user_id="user-1",
            plan_name="Pro",
            total_cost=15.0,
            currency="USD",
            line_items=line_items,
        )
        assert bill.billing_period == "2026-06"
        assert bill.user_id == "user-1"
        assert bill.plan_name == "Pro"
        assert bill.total_cost == 15.0
        assert bill.currency == "USD"
        assert len(bill.line_items) == 2

    def test_bill_empty_defaults(self):
        bill = Bill(
            billing_period="2026-01",
            user_id="u2",
            plan_name="Free",
            total_cost=0.0,
            currency="USD",
        )
        assert bill.line_items == []
        assert bill.generated_at == ""


class TestBillingService:
    """BillingService 基本初始化。"""

    def test_service_init_requires_db(self):
        """BillingService 需要 Session 参数。"""
        with pytest.raises(TypeError):
            BillingService()  # type: ignore
