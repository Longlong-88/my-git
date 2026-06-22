"""集成测试: Optimization Agent API — 6 个端点端到端验证。"""

from __future__ import annotations

import contextlib
import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_AUTH_KEYS_DIR = os.path.join(tempfile.gettempdir(), "test_agent_keys")


@pytest.fixture
def client():
    """TestClient backed by a fresh temp database with auth support."""
    os.makedirs(_AUTH_KEYS_DIR, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
    _prev_key_dir = os.environ.get("COST_CONTROL_AUTH_KEY_DIR")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = _AUTH_KEYS_DIR
    from src.core.database import reset_db
    reset_db()
    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        from src.core.rate_limiter import get_rate_limiter
        get_rate_limiter().clear()
        yield tc
    reset_db()
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    if _prev_key_dir is not None:
        os.environ["COST_CONTROL_AUTH_KEY_DIR"] = _prev_key_dir
    else:
        os.environ.pop("COST_CONTROL_AUTH_KEY_DIR", None)
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def auth_headers(client):
    """Register random user and return Bearer Authorization header."""
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    s = uuid.uuid4().hex[:8]
    client.post("/api/v1/auth/register", json={
        "email": f"agent_{s}@test.com",
        "password": "TestShared123!",
        "password_confirm": "TestShared123!",
        "username": f"testuser_{s}",
    })
    resp = client.post("/api/v1/auth/login", json={
        "email": f"agent_{s}@test.com",
        "password": "TestShared123!",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _populate(db):
    """播种测试会话和费用数据。"""
    for sid, proj, model, cost, inp, out in [
        ("sess-001", "proj-x", "deepseek-v4-pro", 0.250, 12000, 500),
        ("sess-002", "proj-x", "deepseek-v4-flash", 0.015, 2000, 100),
        ("sess-003", "proj-y", "deepseek-v4-pro", 0.500, 25000, 1000),
    ]:
        db.insert_session(sid, model_used=model, project_name=proj)
        db.upsert_cost_summary({
            "session_id": sid, "project_name": proj, "model": model,
            "total_input_tokens": inp, "total_output_tokens": out,
            "total_cache_hit_tokens": 0, "total_cost_rmb": cost,
            "api_cost_rmb": cost, "local_cost_rmb": 0.0,
            "tool_calls_count": out, "duration_minutes": 5.0,
            "tokens_per_rmb": int((inp + out) / cost) if cost > 0 else 0,
        })
        db.execute(
            "INSERT INTO tool_events(session_id, tool_name, tool_input_size, "
            "tool_result_size, estimated_input_tokens, estimated_result_tokens) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (sid, "read_file", 100, 500, 50, 200),
        )

    for day in range(7):
        db.execute(
            "INSERT INTO daily_aggregates(date, total_cost_rmb, total_sessions, total_input_tokens, total_output_tokens) "
            "VALUES (DATE('now', '-' || ? || ' days'), ?, ?, ?, ?)",
            (str(day), 0.5 + day * 0.05, 3, 5000 + day * 200, 0),
        )

    db.upsert_budget("test-budget", monthly_limit=500.0)
    db.insert_alert_log({
        "budget_name": "test-budget", "budget_id": 1,
        "alert_level": "warning", "alert_title": "Test Warning",
        "alert_message": "Budget nearing limit", "channels_used": "console",
        "current_spend": 50.0, "monthly_limit": 500.0, "spend_pct": 10.0,
    })


@pytest.fixture
def populated_client(client):
    """TestClient with pre-loaded sessions, budgets, and alerts."""
    from src.core.database import get_db
    db = get_db()
    _populate(db)
    return client


class TestAgentAnalyze:
    """POST /api/v1/agent/analyze 端点。"""

    def test_analyze_basic(self, populated_client: TestClient, auth_headers):
        """基本分析应返回 201 和完整报告。"""
        resp = populated_client.post("/api/v1/agent/analyze", json={
            "use_llm": False,
        }, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert "bottlenecks" in data
        assert "metrics_summary" in data
        assert data["llm_used"] is False

    def test_analyze_with_llm_flag(self, populated_client: TestClient, auth_headers):
        """use_llm=True 应正常返回(LLM 可能不可用，但不应崩溃)。"""
        resp = populated_client.post("/api/v1/agent/analyze", json={
            "use_llm": True,
            "llm_provider": "ollama",
        }, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert "bottlenecks" in data

    def test_analyze_invalid_provider(self, populated_client: TestClient, auth_headers):
        """无效 LLM provider 应返回 422。"""
        resp = populated_client.post("/api/v1/agent/analyze", json={
            "use_llm": True,
            "llm_provider": "invalid_provider",
        }, headers=auth_headers)
        assert resp.status_code == 422

    def test_analyze_empty_db(self, client: TestClient, auth_headers):
        """空数据库应正常返回(无瓶颈)。"""
        resp = client.post("/api/v1/agent/analyze", json={"use_llm": False}, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert isinstance(data["bottlenecks"], list)


class TestAgentStatus:
    """GET /api/v1/agent/status 端点。"""

    def test_status_returns_idle(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/agent/status", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "idle"


class TestAgentPlans:
    """GET /api/v1/agent/plans 端点。"""

    def test_plans_empty(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/agent/plans", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        # PlanListResponse 将 items 字段序列化为 "plans"
        assert data["plans"] == []
        assert data["total"] == 0

    def test_plans_with_data(self, populated_client: TestClient, auth_headers):
        """触发分析后列表应包含计划。"""
        # 手动创建一个 plan
        from src.core.database import get_db
        db = get_db()
        db.create_agent_plan({
            "status": "draft", "mode": "semi_auto",
            "bottlenecks_json": "[]", "actions_json": "[]",
            "actions_total": 3,
        })
        resp = populated_client.get("/api/v1/agent/plans", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        assert len(data["plans"]) >= 1

    def test_plans_filter_by_status(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        db.create_agent_plan({"status": "draft"})
        db.create_agent_plan({"status": "complete"})
        resp = populated_client.get("/api/v1/agent/plans?status=draft", headers=auth_headers)
        assert resp.status_code == 200
        for item in resp.json()["plans"]:
            assert item["status"] == "draft"

    def test_plans_pagination(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        for _ in range(3):
            db.create_agent_plan({"status": "draft"})
        resp = populated_client.get("/api/v1/agent/plans?limit=2&offset=0", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["plans"]) <= 2
        assert data["limit"] == 2


class TestAgentPlanDetail:
    """GET /api/v1/agent/plans/{plan_id} 端点。"""

    def test_detail_found(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        plan_id = db.create_agent_plan({
            "status": "draft", "mode": "semi_auto",
            "bottlenecks_json": '[{"category":"cache","severity":"medium","title":"Test"}]',
            "actions_json": '[{"action_index":0,"category":"cache","priority":"medium","title":"Test Action","estimated_savings_rmb":0.01,"risk":"low","auto_applicable":false}]',
        })
        resp = populated_client.get(f"/api/v1/agent/plans/{plan_id}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == plan_id
        assert data["status"] == "draft"
        assert len(data["bottlenecks"]) >= 1
        assert len(data["actions"]) >= 1

    def test_detail_not_found(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/agent/plans/99999", headers=auth_headers)
        assert resp.status_code == 404


class TestAgentExecute:
    """POST /api/v1/agent/plans/{plan_id}/execute 端点。"""

    def test_execute_dry_run(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        plan_id = db.create_agent_plan({
            "status": "draft", "mode": "semi_auto",
            "actions_json": '[{"action_index":0,"category":"model_selection","priority":"high","title":"Test","estimated_savings_rmb":0.01,"risk":"low","auto_applicable":true,"verification_query":"SELECT 1"}]',
        })
        resp = populated_client.post(
            f"/api/v1/agent/plans/{plan_id}/execute",
            json={"dry_run": True},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["dry_run"] is True
        assert data["executed"] >= 0

    def test_execute_specific_actions(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        plan_id = db.create_agent_plan({
            "status": "draft", "mode": "semi_auto",
            "actions_json": '[{"action_index":0,"category":"model_selection","priority":"high","title":"Action A","estimated_savings_rmb":0.01,"risk":"low","auto_applicable":true,"verification_query":"SELECT 1"},{"action_index":1,"category":"cache","priority":"medium","title":"Action B","estimated_savings_rmb":0.02,"risk":"medium","auto_applicable":false,"verification_query":"SELECT 1"}]',
        })
        resp = populated_client.post(
            f"/api/v1/agent/plans/{plan_id}/execute",
            json={"action_ids": [0], "dry_run": True},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_actions"] == 1

    def test_execute_wrong_status(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        plan_id = db.create_agent_plan({
            "status": "complete", "mode": "semi_auto",
            "actions_json": '[]',
        })
        resp = populated_client.post(
            f"/api/v1/agent/plans/{plan_id}/execute",
            json={"dry_run": True},
            headers=auth_headers,
        )
        assert resp.status_code == 409


class TestAgentHistory:
    """GET /api/v1/agent/history 端点。"""

    def test_history_empty(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/agent/history", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []

    def test_history_with_data(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        db.create_agent_execution({
            "plan_id": 1, "action_index": 0,
            "action_title": "Test", "category": "cache",
            "status": "completed",
        })
        resp = populated_client.get("/api/v1/agent/history", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1

    def test_history_filter_by_plan(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        db.create_agent_execution({
            "plan_id": 42, "action_index": 0,
            "action_title": "Plan 42 Action", "category": "cache",
            "status": "completed",
        })
        resp = populated_client.get("/api/v1/agent/history?plan_id=42", headers=auth_headers)
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["plan_id"] == 42


class TestAgentStats:
    """GET /api/v1/agent/stats 端点。"""

    def test_stats_empty(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/agent/stats", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_executions"] == 0

    def test_stats_with_data(self, populated_client: TestClient, auth_headers):
        from src.core.database import get_db
        db = get_db()
        db.create_agent_execution({
            "plan_id": 1, "action_index": 0,
            "action_title": "Test", "category": "cache",
            "status": "completed", "savings_achieved_rmb": 0.05,
        })
        resp = populated_client.get("/api/v1/agent/stats", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_executions"] >= 1
