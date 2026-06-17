"""第一阶段测试 — 核心基础。

覆盖：Token 计数器、定价配置、成本计算器、数据库层。
"""

import contextlib
import json
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from src.core.cost_calculator import compare_model_cost, compute_session_cost
from src.core.database import Database
from src.core.pricing_config import calculate_api_cost, calculate_local_cost, get_model_pricing
from src.core.token_counter import (
    count_tokens,
    count_tokens_json,
    estimate_session_tokens,
    estimate_tool_tokens,
    get_encoder,
    parse_transcript,
)


@pytest.fixture
def db():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    database = Database(db_path)
    yield database
    database.connect().close()
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


class TestTokenCounter:
    def test_count_tokens_empty(self):
        assert count_tokens("") == 0

    def test_count_tokens_english(self):
        text = "Hello, this is a test sentence."
        tokens = count_tokens(text)
        assert tokens > 0
        assert 5 <= tokens <= 15

    def test_count_tokens_chinese(self):
        text = "你好，这是一个测试句子。"
        tokens = count_tokens(text)
        assert tokens > 0

    def test_count_tokens_json(self):
        obj = {"key": "value", "number": 42}
        tokens = count_tokens_json(obj)
        assert tokens > 0
        assert tokens == count_tokens(json.dumps(obj))

    def test_estimate_tool_tokens_without_result(self):
        tool_input = {"file_path": "/test/file.py", "content": "print('hello')"}
        result = estimate_tool_tokens(tool_input)
        assert result["tool_input_size"] > 0
        assert result["estimated_input_tokens"] > 0
        assert result["tool_result_size"] == 0
        assert result["estimated_result_tokens"] == 0

    def test_estimate_tool_tokens_with_result(self):
        tool_input = {"command": "echo hello"}
        tool_result = {"output": "hello", "exit_code": 0}
        result = estimate_tool_tokens(tool_input, tool_result)
        assert result["tool_input_size"] > 0
        assert result["tool_result_size"] > 0
        assert result["estimated_input_tokens"] > 0
        assert result["estimated_result_tokens"] > 0

    def test_parse_transcript_not_found(self):
        result = parse_transcript("/nonexistent/path/transcript.txt")
        assert result["input_tokens"] == 0
        assert result.get("error")

    def test_parse_transcript_sample(self):
        path = Path(__file__).parent.parent / "fixtures" / "sample_transcript.txt"
        result = parse_transcript(str(path))
        assert result["input_tokens"] > 0
        assert result["output_tokens"] > 0
        assert result["estimated"] is True

    def test_parse_transcript_with_api_metadata(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write('Some transcript content...\n')
            f.write('{"usage": {"input_tokens": 1500, "output_tokens": 800}}\n')
            f.write('More content...\n')
            f_path = f.name

        try:
            result = parse_transcript(f_path)
            assert result["input_tokens"] == 1500
            assert result["output_tokens"] == 800
            assert result["estimated"] is False
            assert result["source"] == "api_metadata"
        finally:
            Path(f_path).unlink()

    def test_estimate_session_tokens(self):
        path = Path(__file__).parent.parent / "fixtures" / "sample_transcript.txt"
        result = estimate_session_tokens(str(path), tool_events_count=5)
        assert result["input_tokens"] > 0
        assert result["tool_events_count"] == 5
        assert "estimated_tool_overhead" in result

    def test_get_encoder_singleton(self):
        enc1 = get_encoder()
        enc2 = get_encoder()
        assert enc1 is enc2


class TestPricingConfig:
    def test_load_pricing(self):
        from src.core.pricing_config import load_pricing
        pricing = load_pricing()
        assert "models" in pricing
        assert "deepseek-v4-pro" in pricing["models"]
        assert "deepseek-v4-flash" in pricing["models"]
        assert "deepseek-8b-local" in pricing["models"]

    def test_get_model_pricing(self):
        pricing = get_model_pricing("deepseek-v4-pro")
        assert pricing["provider"] == "deepseek_api"
        assert pricing["input_price_per_1k"] == 3.0
        assert pricing["discount"]["active"] is True
        assert pricing["discount"]["rate"] == 0.25

    def test_get_model_pricing_unknown(self):
        with pytest.raises(ValueError):
            get_model_pricing("nonexistent-model")

    def test_get_model_pricing_local(self):
        pricing = get_model_pricing("deepseek-8b-local")
        assert pricing["provider"] == "ollama"
        assert pricing["gpu_model"] == "RTX 4090"


class TestCostCalculation:
    def test_calculate_api_cost_pro(self):
        result = calculate_api_cost("deepseek-v4-pro", 10000, 5000)
        assert result["model"] == "deepseek-v4-pro"
        assert 14.0 <= result["total_cost"] <= 16.0

    def test_calculate_api_cost_flash(self):
        result = calculate_api_cost("deepseek-v4-flash", 10000, 5000)
        assert 4.0 <= result["total_cost"] <= 6.0

    def test_calculate_api_cost_no_discount(self):
        result = calculate_api_cost("deepseek-v4-flash", 1000, 500)
        assert result["discount_applied"] == 0.25
        assert result["total_cost"] > 0

    def test_calculate_local_cost(self):
        result = calculate_local_cost(50000, 1000.0)
        assert result["electricity_cost"] > 0
        assert result["gpu_seconds"] > 0
        assert result["kwh"] > 0
        assert result["total_cost"] < 1.0

    def test_calculate_local_cost_no_duration(self):
        result = calculate_local_cost(5000)
        assert result["total_cost"] > 0


class TestSessionCost:
    def test_compute_session_cost_api(self):
        path = Path(__file__).parent.parent / "fixtures" / "sample_transcript.txt"
        result = compute_session_cost(
            "test-session", "deepseek-v4-flash",
            str(path), tool_events_count=3,
            started_at="2026-06-01T10:00:00",
            ended_at="2026-06-01T10:15:00",
        )
        assert result["session_id"] == "test-session"
        assert result["model"] == "deepseek-v4-flash"
        assert result["input_tokens"] > 0
        assert result["output_tokens"] > 0
        assert result["total_cost_rmb"] > 0
        assert result["api_cost_rmb"] > 0
        assert result["local_cost_rmb"] == 0.0
        assert result["duration_minutes"] == 15.0
        assert result["tokens_per_rmb"] > 0

    def test_compute_session_cost_local(self):
        path = Path(__file__).parent.parent / "fixtures" / "sample_transcript.txt"
        result = compute_session_cost(
            "test-session", "deepseek-8b-local",
            str(path), tool_events_count=3,
        )
        assert result["api_cost_rmb"] == 0.0
        assert result["local_cost_rmb"] > 0
        assert result["local_cost_rmb"] < 1.0

    def test_compare_model_cost(self):
        comparisons = compare_model_cost(10000, 5000)
        assert len(comparisons) == 3
        costs = {c["model"]: c["cost_rmb"] for c in comparisons}
        assert costs["deepseek-8b-local"] < costs["deepseek-v4-flash"]
        assert costs["deepseek-v4-flash"] < costs["deepseek-v4-pro"]


class TestDatabase:
    def test_init_creates_tables(self, db):
        row = db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='sessions'"
        )
        assert row is not None

    def test_all_tables_exist(self, db):
        expected = [
            "sessions", "tool_events", "token_usage", "cost_summaries",
            "optimization_rules", "optimization_log", "daily_aggregates",
            "project_tracking", "model_router_log",
        ]
        for table in expected:
            row = db.fetch_one(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            )
            assert row is not None, f"Table {table} not found"

    def test_seed_rules(self, db):
        rows = db.fetch_all("SELECT * FROM optimization_rules")
        assert len(rows) == 8

    def test_insert_session(self, db):
        db.insert_session("sess-001", "deepseek-v4-flash",
                          project_name="test-project", cwd="/test")
        row = db.fetch_one("SELECT * FROM sessions WHERE id='sess-001'")
        assert row["id"] == "sess-001"
        assert row["model_used"] == "deepseek-v4-flash"
        assert row["project_name"] == "test-project"
        assert row["status"] == "active"

    def test_update_session_end(self, db):
        db.insert_session("sess-002", "deepseek-v4-pro")
        db.update_session_end("sess-002", "completed")
        row = db.fetch_one("SELECT * FROM sessions WHERE id='sess-002'")
        assert row["ended_at"] is not None
        assert row["status"] == "completed"

    def test_insert_tool_event(self, db):
        db.insert_session("sess-003", "deepseek-v4-flash")
        db.insert_tool_event({
            "session_id": "sess-003",
            "tool_name": "Write",
            "tool_input_size": 500,
            "tool_result_size": 100,
            "estimated_input_tokens": 200,
            "estimated_result_tokens": 50,
        })
        row = db.fetch_one("SELECT * FROM tool_events WHERE session_id='sess-003'")
        assert row["tool_name"] == "Write"
        assert row["tool_input_size"] == 500

    def test_insert_token_usage(self, db):
        db.insert_session("sess-004", "deepseek-v4-flash")
        db.insert_token_usage({
            "session_id": "sess-004",
            "model": "deepseek-v4-flash",
            "input_tokens": 1000,
            "output_tokens": 500,
            "cost_input": 0.005,
            "cost_output": 0.003,
            "cost_total": 0.008,
        })
        row = db.fetch_one("SELECT * FROM token_usage WHERE session_id='sess-004'")
        assert row["input_tokens"] == 1000
        assert row["cost_total"] == 0.008

    def test_upsert_cost_summary(self, db):
        db.insert_session("sess-005", "deepseek-v4-pro")
        db.upsert_cost_summary({
            "session_id": "sess-005",
            "model": "deepseek-v4-pro",
            "total_input_tokens": 5000,
            "total_output_tokens": 3000,
            "total_cost_rmb": 3.0,
            "tool_calls_count": 5,
            "duration_minutes": 12.5,
            "tokens_per_rmb": 2667,
        })
        row = db.fetch_one("SELECT * FROM cost_summaries WHERE session_id='sess-005'")
        assert row["total_cost_rmb"] == 3.0
        assert row["tokens_per_rmb"] == 2667

    def test_insert_optimization_log(self, db):
        db.insert_session("sess-006", "deepseek-v4-pro")
        db.insert_optimization_log({
            "rule_id": 1,
            "session_id": "sess-006",
            "detected_pattern": "Overlong prompt detected",
            "affected_tokens": 2000,
            "potential_savings_rmb": 0.15,
        })
        row = db.fetch_one("SELECT * FROM optimization_log WHERE session_id='sess-006'")
        assert row["detected_pattern"] == "Overlong prompt detected"

    def test_upsert_daily_aggregate(self, db):
        db.insert_session("sess-007", "deepseek-v4-flash")
        db.upsert_cost_summary({
            "session_id": "sess-007",
            "model": "deepseek-v4-flash",
            "total_input_tokens": 1000,
            "total_output_tokens": 500,
            "total_cost_rmb": 0.5,
            "api_cost_rmb": 0.5,
            "tokens_per_rmb": 3000,
        })
        today = datetime.now().strftime("%Y-%m-%d")
        db.upsert_daily_aggregate(today)
        row = db.fetch_one(f"SELECT * FROM daily_aggregates WHERE date='{today}'")
        assert row["total_sessions"] == 1

    def test_upsert_project_tracking(self, db):
        db.insert_session("sess-008", "deepseek-v4-flash")
        db.upsert_cost_summary({
            "session_id": "sess-008",
            "project_name": "my-project",
            "model": "deepseek-v4-flash",
            "total_input_tokens": 1000,
            "total_output_tokens": 500,
            "total_cost_rmb": 0.5,
            "tokens_per_rmb": 3000,
        })
        db.upsert_project_tracking("my-project", "/path/to/project")
        row = db.fetch_one(
            "SELECT * FROM project_tracking WHERE project_name='my-project'"
        )
        assert row["total_cost_rmb"] == 0.5
