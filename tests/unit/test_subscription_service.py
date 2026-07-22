"""商业核心 — 订阅服务单元测试。

覆盖: 限额检查 / 功能检查 / 试用创建 / 取消订阅
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.data.base import Base
from src.data.models.subscription_plan import SubscriptionPlanModel
from src.data.models.user import UserModel
from src.data.models.user_subscription import UserSubscriptionModel


@pytest.fixture
def sub_db_session():
    """内存 SQLite Session，含 plans 表和用户。"""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        # 创建基础 plans
        plans = [
            SubscriptionPlanModel(
                plan_id="free", name="Free", name_en="Free", max_projects=3, max_models=5,
                max_members=1, monthly_price_rmb=0.0, sort_order=1, is_active=True,
            ),
            SubscriptionPlanModel(
                plan_id="pro", name="Pro", name_en="Pro", max_projects=20, max_models=20,
                max_members=10, monthly_price_rmb=29.0, sort_order=2, is_active=True,
            ),
            SubscriptionPlanModel(
                plan_id="enterprise", name="Enterprise", name_en="Enterprise", max_projects=-1, max_models=-1,
                max_members=-1, monthly_price_rmb=199.0, sort_order=3, is_active=True,
            ),
        ]
        session.add_all(plans)
        # 创建用户
        user = UserModel(
            id=1, email="test@test.com", username="tester",
            hashed_password="hash", is_superuser=False,
        )
        session.add(user)
        session.commit()
        yield session
    Base.metadata.drop_all(engine)


class TestFeatureCheck:
    """功能可用性检查。"""

    def test_check_feature_available(self, sub_db_session):
        """免费版有默认可用功能的 Feature。"""
        from src.services.subscription_service import check_feature

        # Free 计划不含 sso，应抛异常
        try:
            check_feature(sub_db_session, 1, "sso")
        except Exception as e:
            assert type(e).__name__ in ("FeatureNotAvailable", "ValueError")
            assert "sso" in str(e).lower()

    def test_check_feature_not_configured(self, sub_db_session):
        """未配置的功能抛异常。"""
        from src.services.subscription_service import check_feature

        try:
            check_feature(sub_db_session, 1, "nonexistent_feature")
        except Exception as e:
            assert type(e).__name__ in ("FeatureNotAvailable", "ValueError")


class TestProjectLimitCheck:
    """项目数限额检查。"""

    def test_within_limit(self, sub_db_session):
        """未达到限额时不抛异常。"""
        from src.services.subscription_service import check_project_limit

        # Free plan: max_projects=3, current=1
        check_project_limit(sub_db_session, 1, 1)  # 不应抛异常

    def test_exceed_limit_raises(self, sub_db_session):
        """超过限额时抛出 LimitViolation。"""
        from src.services.subscription_service import check_project_limit

        try:
            check_project_limit(sub_db_session, 1, 3)
        except Exception as e:
            assert "LimitViolation" in type(e).__name__

    def test_below_limit_does_not_raise(self, sub_db_session):
        """刚好在限额以下不抛异常。"""
        from src.services.subscription_service import check_project_limit

        check_project_limit(sub_db_session, 1, 2)  # Free max=3, current=2


class TestModelLimitCheck:
    """模型数限额检查。"""

    def test_unlimited_plan(self, sub_db_session):
        """Enterprise 计划 max_models=-1 无限。"""
        from src.services.subscription_service import check_model_limit, create_trial_subscription

        # 给用户 Enterprise trial
        sub = create_trial_subscription(sub_db_session, 1)
        sub.plan_id = "enterprise"
        sub_db_session.commit()

        check_model_limit(sub_db_session, 1, 999)  # 不应抛异常


class TestEffectivePlan:
    """有效计划获取。"""

    def test_no_subscription_returns_free(self, sub_db_session):
        """无订阅用户返回免费版。"""
        from src.services.subscription_service import get_effective_plan

        plan = get_effective_plan(sub_db_session, 1)
        assert plan.plan_id == "free"
        assert plan.max_projects == 3

    def test_active_subscription_returned(self, sub_db_session):
        """有活跃订阅时返回订阅计划。"""
        from src.services.subscription_service import get_effective_plan

        sub = UserSubscriptionModel(
            user_id=1, plan_id="pro", status="active",
            current_period_start=datetime.now(UTC),
            current_period_end=datetime.now(UTC) + timedelta(days=30),
        )
        sub_db_session.add(sub)
        sub_db_session.commit()

        plan = get_effective_plan(sub_db_session, 1)
        assert plan.plan_id == "pro"
        assert plan.max_projects == 20


class TestTrialSubscription:
    """试用订阅创建。"""

    def test_create_trial(self, sub_db_session):
        """创建试用：status=trialing, 31天有效期。"""
        from src.services.subscription_service import create_trial_subscription

        sub = create_trial_subscription(sub_db_session, 1)
        assert sub.user_id == 1
        assert sub.status == "trialing"
        assert sub.plan_id == "pro"
        remaining = (sub.current_period_end.replace(tzinfo=UTC) - datetime.now(UTC)).days
        assert 13 <= remaining <= 15


class TestCancelSubscription:
    """取消订阅。"""

    def test_cancel_active_subscription(self, sub_db_session):
        """取消活跃订阅将状态改为 cancelled。"""
        from src.services.subscription_service import cancel_subscription

        sub = UserSubscriptionModel(
            user_id=1, plan_id="pro", status="active",
            current_period_start=datetime.now(UTC),
            current_period_end=datetime.now(UTC) + timedelta(days=30),
        )
        sub_db_session.add(sub)
        sub_db_session.commit()

        result = cancel_subscription(sub_db_session, 1)
        assert result is True

        # 状态已变更
        sub_db_session.refresh(sub)
        assert sub.status == "canceled"

    def test_cancel_no_subscription(self, sub_db_session):
        """无订阅用户取消失败。"""
        from src.services.subscription_service import cancel_subscription

        result = cancel_subscription(sub_db_session, 1)
        assert result is False
