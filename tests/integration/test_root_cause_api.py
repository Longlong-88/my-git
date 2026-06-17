"""集成测试: Root Cause Analysis API — 4 个端点端到端验证。"""

from __future__ import annotations

import contextlib
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """使用临时数据库的 TestClient。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    from src.core.database import reset_db
    reset_db()
    from src.api import create_app
    app = create_app()
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    with TestClient(app) as tc:
        yield tc
    get_rate_limiter().clear()
    reset_db()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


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


class TestRCATrigger:
    """POST /api/v1/root-cause/trigger 端点。"""

    def test_trigger_basic_analysis(self, populated_client: TestClient):
        """基本触发应返回 201 和完整的 RCAResult。"""
        resp = populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": ["sess-001", "sess-002"],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == 1
        assert len(data["session_ids"]) == 2
        assert data["trigger_type"] == "manual"
        assert "severity" in data
        assert "patterns_matched" in data
        assert "recommendations" in data
        assert data["llm_used"] is False

    def test_trigger_with_anomaly_data(self, populated_client: TestClient):
        """发送预计算的异常数据时 trigger_type 应为 auto。"""
        resp = populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": ["sess-001"],
            "anomaly_data": [
                {"session_id": "sess-001", "metric": "cost", "value": 0.25, "method": "zscore", "severity": "moderate"},
            ],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["trigger_type"] == "auto"

    def test_trigger_empty_session_ids(self, populated_client: TestClient):
        """空 session_ids 应返回 422。"""
        resp = populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": [],
        })
        assert resp.status_code == 422

    def test_trigger_too_many_sessions(self, populated_client: TestClient):
        """超过 10 个 session_ids 应返回 422。"""
        resp = populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": [f"sess-{i:03d}" for i in range(11)],
        })
        assert resp.status_code == 422

    def test_trigger_invalid_llm_provider(self, populated_client: TestClient):
        """无效的 llm_provider 应返回 422。"""
        resp = populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": ["sess-001"],
            "use_llm": True,
            "llm_provider": "invalid_provider",
        })
        assert resp.status_code == 422


class TestRCAHistory:
    """GET /api/v1/root-cause/history 端点。"""

    def test_history_empty(self, client: TestClient):
        """无数据时应返回空列表。"""
        resp = client.get("/api/v1/root-cause/history")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_history_with_data(self, populated_client: TestClient):
        """触发分析后列表应包含结果。"""
        populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": ["sess-001"],
        })
        resp = populated_client.get("/api/v1/root-cause/history")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        assert len(data["items"]) >= 1
        item = data["items"][0]
        assert item["id"] == 1
        assert "severity" in item
        assert "session_count" in item

    def test_history_filter_by_severity(self, populated_client: TestClient):
        """按 severity 筛选应正确过滤。"""
        populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": ["sess-001"],
        })
        # 筛选 moderate
        resp = populated_client.get("/api/v1/root-cause/history?severity=moderate")
        assert resp.status_code == 200

        # 筛选 minor（可能没有结果，但不应报错）
        resp = populated_client.get("/api/v1/root-cause/history?severity=minor")
        assert resp.status_code == 200

    def test_history_pagination(self, populated_client: TestClient):
        """分页参数应正确生效。"""
        # 插入两条分析记录
        for _ in range(2):
            populated_client.post("/api/v1/root-cause/trigger", json={
                "session_ids": ["sess-001"],
            })

        resp = populated_client.get("/api/v1/root-cause/history?limit=1&offset=0")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 1
        assert data["limit"] == 1


class TestRCADetail:
    """GET /api/v1/root-cause/{analysis_id} 端点。"""

    def test_detail_found(self, populated_client: TestClient):
        """有效 ID 应返回完整详情。"""
        populated_client.post("/api/v1/root-cause/trigger", json={
            "session_ids": ["sess-003"],
        })
        resp = populated_client.get("/api/v1/root-cause/1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == 1
        assert "patterns_matched" in data
        assert "recommendations" in data
        assert "contributing_factors" in data
        assert "root_cause_description" in data

    def test_detail_not_found(self, client: TestClient):
        """不存在的 ID 应返回 422。"""
        resp = client.get("/api/v1/root-cause/99999")
        assert resp.status_code == 422


class TestRCAFeedback:
    """POST /api/v1/root-cause/{analysis_id}/feedback 端点。"""

    def _create_analysis(self, client: TestClient) -> int:
        """Helper: 创建一条分析记录并返回 ID。"""
        resp = client.post("/api/v1/root-cause/trigger", json={
            "session_ids": ["sess-001"],
        })
        return resp.json()["id"]

    def test_feedback_helpful(self, populated_client: TestClient):
        """提交 helpful 反馈应成功。"""
        aid = self._create_analysis(populated_client)
        resp = populated_client.post(
            f"/api/v1/root-cause/{aid}/feedback",
            json={"feedback": "helpful", "note": "分析很准确"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["feedback"] == "helpful"
        assert data["feedback_note"] == "分析很准确"

    def test_feedback_not_helpful(self, populated_client: TestClient):
        """提交 not_helpful 反馈应成功。"""
        aid = self._create_analysis(populated_client)
        resp = populated_client.post(
            f"/api/v1/root-cause/{aid}/feedback",
            json={"feedback": "not_helpful"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["feedback"] == "not_helpful"

    def test_feedback_invalid_value(self, populated_client: TestClient):
        """无效的 feedback 值应返回 422。"""
        aid = self._create_analysis(populated_client)
        resp = populated_client.post(
            f"/api/v1/root-cause/{aid}/feedback",
            json={"feedback": "bad_value"},
        )
        assert resp.status_code == 422

    def test_feedback_nonexistent_analysis(self, populated_client: TestClient):
        """对不存在的分析提交反馈应返回 422。"""
        resp = populated_client.post(
            "/api/v1/root-cause/99999/feedback",
            json={"feedback": "helpful"},
        )
        assert resp.status_code == 422
