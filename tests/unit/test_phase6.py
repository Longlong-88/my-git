"""Tests for Phase 6 production readiness and dashboard polish.

Tests: logging setup, database extensions (toggle_rule, backup, wal config),
model router conservative mode, token_usage population, stale column fixes,
new data queries, date range filters, CSV export, dashboard interactivity,
charts, and integration tests.
"""

import contextlib
import json
import logging
import os
import tempfile
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

from src.analysis.model_router import recommend_model
from src.analysis.settings_loader import (
    get_database_config,
    get_logging_config,
)
from src.core.database import Database, reset_db
from src.utils.logging_setup import get_logger, setup_logging


@pytest.fixture
def db():
    """Create a fresh temp DB with full schema."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    reset_db()
    database = Database(db_path)
    yield database
    reset_db()
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def populated_db(db):
    """DB with sessions, cost summaries, and optimization log entries."""
    for _i, (sid, model, proj, tools, api_cost, local_cost,
            in_tok, out_tok, dur) in enumerate([
        ("sess-001", "deepseek-v4-pro", "project-a", 12, 0.050, 0.0, 8000, 3000, 25.0),
        ("sess-002", "deepseek-v4-flash", "project-a", 5, 0.015, 0.0, 4000, 1500, 12.0),
        ("sess-003", "deepseek-8b-local", "project-b", 2, 0.0, 0.002, 2000, 800, 8.0),
        ("sess-004", "deepseek-v4-pro", "project-b", 45, 0.120, 0.0, 15000, 6000, 45.0),
        ("sess-005", "deepseek-v4-pro", "project-a", 3, 0.008, 0.0, 1200, 400, 3.0),
    ]):
        db.insert_session(sid, model, project_name=proj, cwd=f"/home/{proj}")
        db.upsert_cost_summary({
            "session_id": sid,
            "project_name": proj,
            "model": model,
            "total_input_tokens": in_tok,
            "total_output_tokens": out_tok,
            "total_cache_hit_tokens": int(in_tok * 0.1),
            "total_cost_rmb": api_cost + local_cost,
            "api_cost_rmb": api_cost,
            "local_cost_rmb": local_cost,
            "tool_calls_count": tools,
            "duration_minutes": dur,
            "tokens_per_rmb": int((in_tok + out_tok) / (api_cost + local_cost)) if (api_cost + local_cost) > 0 else 0,
        })

    for _ in range(5):
        db.insert_tool_event({
            "session_id": "sess-001",
            "tool_name": "Write",
            "tool_input_size": 200,
            "tool_result_size": 100,
            "estimated_input_tokens": 50,
            "estimated_result_tokens": 30,
            "latency_ms": 5,
        })

    for day in ["2026-05-28", "2026-05-29", "2026-05-30", "2026-05-31", "2026-06-01"]:
        db.upsert_daily_aggregate(day)

    db.upsert_project_tracking("project-a", "/home/project-a")
    db.upsert_project_tracking("project-b", "/home/project-b")

    return db


@pytest.fixture
def db_with_findings(populated_db):
    """DB with optimization log entries at varying severities."""
    from src.analysis.rule_engine import run_analysis_cycle
    run_analysis_cycle(populated_db)
    return populated_db


# ── Logging Setup ────────────────────────────────────────────────────────────

class TestLoggingSetup:
    def test_get_logging_config_defaults(self):
        config = get_logging_config()
        assert "level" in config
        assert "file" in config
        assert "max_size_mb" in config
        assert config["level"] == "INFO"

    def test_setup_logging_creates_logger(self, tmp_path):
        log_file = str(tmp_path / "test.log")
        with mock.patch("src.utils.logging_setup._get_logging_config") as mock_cfg:
            mock_cfg.return_value = {
                "level": "DEBUG", "file": log_file,
                "max_size_mb": 1, "backup_count": 2,
            }
            setup_logging()
        logger = logging.getLogger("cost_control")
        assert logger.level == logging.DEBUG
        assert len(logger.handlers) > 0

    def test_get_logger_returns_namespaced_logger(self):
        logger = get_logger("test_module")
        assert logger.name == "cost_control.test_module"

    def test_get_logger_strips_prefix(self):
        logger = get_logger("cost_control.db")
        assert logger.name == "cost_control.db"


# ── Database Extensions ──────────────────────────────────────────────────────

class TestDatabaseExtensionsPhase6:
    def test_toggle_rule_enabled_true(self, db):
        """Enable a rule that was disabled."""
        db.execute("UPDATE optimization_rules SET enabled = 0 WHERE id = 1")
        assert db.toggle_rule_enabled(1, True) is True
        row = db.fetch_one("SELECT enabled FROM optimization_rules WHERE id = 1")
        assert row["enabled"] == 1

    def test_toggle_rule_enabled_false(self, db):
        """Disable an enabled rule."""
        assert db.toggle_rule_enabled(2, False) is True
        row = db.fetch_one("SELECT enabled FROM optimization_rules WHERE id = 2")
        assert row["enabled"] == 0

    def test_toggle_rule_nonexistent(self, db):
        assert db.toggle_rule_enabled(99999, True) is False

    def test_backup_database(self, db, tmp_path):
        backup_path = str(tmp_path / "backup.db")
        result = db.backup_database(backup_path)
        assert result == backup_path
        assert os.path.exists(backup_path)
        assert os.path.getsize(backup_path) > 0

    def test_upsert_daily_aggregate_with_savings(self, db_with_findings):
        """optimization_savings_rmb should be populated when applied findings exist."""
        from src.analysis.auto_apply import auto_apply_recommendations
        auto_apply_recommendations(db_with_findings, threshold=0.0)
        db_with_findings.upsert_daily_aggregate("2026-06-01")
        row = db_with_findings.fetch_one(
            "SELECT optimization_savings_rmb FROM daily_aggregates WHERE date = '2026-06-01'"
        )
        assert row is not None
        assert row["optimization_savings_rmb"] >= 0

    def test_update_project_savings(self, db_with_findings):
        from src.analysis.auto_apply import auto_apply_recommendations
        auto_apply_recommendations(db_with_findings, threshold=0.0)
        db_with_findings.update_project_savings("project-a")
        row = db_with_findings.fetch_one(
            "SELECT estimated_cost_saved_rmb FROM project_tracking WHERE project_name = 'project-a'"
        )
        assert row is not None
        # May be 0 if no findings for that project
        assert row["estimated_cost_saved_rmb"] >= 0

    def test_database_config_from_settings(self):
        config = get_database_config()
        assert "wal_mode" in config
        assert "busy_timeout_ms" in config
        assert isinstance(config["wal_mode"], bool)


# ── Model Router Conservative Mode ───────────────────────────────────────────

class TestModelRouterConservative:
    def test_conservative_mode_shifts_thresholds(self):
        """Conservative mode should bias toward cheaper models."""
        normal = recommend_model(0.35, {
            "local_threshold": 0.30, "flash_threshold": 0.70,
            "conservative_mode": False,
        })
        conservative = recommend_model(0.35, {
            "local_threshold": 0.30, "flash_threshold": 0.70,
            "conservative_mode": True,
        })
        assert normal["model"] != conservative["model"]

    def test_conservative_does_not_change_high_complexity(self):
        """High complexity should still get Pro even in conservative mode."""
        result = recommend_model(0.95, {
            "local_threshold": 0.30, "flash_threshold": 0.70,
            "conservative_mode": True,
        })
        assert result["model"] == "deepseek-v4-pro"

    def test_conservative_noop_on_single_option(self):
        """Conservative with thresholds at 0.0 shifts them to 0.1, picks cheapest."""
        result = recommend_model(0.0, {
            "local_threshold": 0.0, "flash_threshold": 0.0,
            "conservative_mode": True,
        })
        assert result["model"] == "deepseek-8b-local"


# ── Token Usage Population ───────────────────────────────────────────────────

class TestTokenUsagePopulation:
    def test_insert_token_usage(self, db):
        db.insert_session("test-sess", "deepseek-v4-pro")
        db.insert_token_usage({
            "session_id": "test-sess",
            "model": "deepseek-v4-pro",
            "input_tokens": 5000,
            "output_tokens": 2000,
            "cache_hit_tokens": 500,
            "cache_write_tokens": 100,
            "estimated": True,
            "cost_input": 0.015,
            "cost_output": 0.012,
            "cost_total": 0.027,
        })
        row = db.fetch_one(
            "SELECT * FROM token_usage WHERE session_id = 'test-sess'"
        )
        assert row is not None
        assert row["input_tokens"] == 5000
        assert row["output_tokens"] == 2000
        assert row["cache_hit_tokens"] == 500
        assert row["cost_total"] == 0.027

    def test_token_usage_with_defaults(self, db):
        """Minimal insert should work with all defaults."""
        db.insert_session("minimal-sess", "deepseek-v4-flash")
        db.insert_token_usage({
            "session_id": "minimal-sess",
            "model": "deepseek-v4-flash",
            "input_tokens": 100,
            "output_tokens": 50,
            "cost_input": 0.0001,
            "cost_output": 0.0001,
            "cost_total": 0.0002,
        })
        row = db.fetch_one(
            "SELECT * FROM token_usage WHERE session_id = 'minimal-sess'"
        )
        assert row is not None
        assert row["cache_hit_tokens"] == 0

    def test_multiple_token_usage_entries(self, db):
        """Multiple inserts for different sessions."""
        for i in range(3):
            db.insert_session(f"batch-{i}", "deepseek-v4-pro")
            db.insert_token_usage({
                "session_id": f"batch-{i}",
                "model": "deepseek-v4-pro",
                "input_tokens": 1000,
                "output_tokens": 500,
                "cost_input": 0.003,
                "cost_output": 0.003,
                "cost_total": 0.006,
            })
        count = db.fetch_one("SELECT COUNT(*) as cnt FROM token_usage")
        assert count["cnt"] == 3


# ── New Data Queries ─────────────────────────────────────────────────────────

class TestDataQueriesPhase6:
    def test_get_cache_hit_rate(self, populated_db):
        from src.data.queries import get_cache_hit_rate
        rate = get_cache_hit_rate(populated_db)
        assert 0.0 <= rate <= 1.0

    def test_get_cache_hit_rate_empty(self, db):
        from src.data.queries import get_cache_hit_rate
        assert get_cache_hit_rate(db) == 0.0

    def test_get_savings_trend(self, db_with_findings):
        from src.analysis.auto_apply import auto_apply_recommendations
        from src.data.queries import get_savings_trend
        auto_apply_recommendations(db_with_findings, threshold=0.0)
        df = get_savings_trend(db_with_findings)
        assert isinstance(df, pd.DataFrame)
        if not df.empty:
            assert "cumulative_savings" in df.columns

    def test_get_savings_trend_empty(self, db):
        from src.data.queries import get_savings_trend
        df = get_savings_trend(db)
        assert df.empty

    def test_get_tool_latency_stats(self, populated_db):
        from src.data.queries import get_tool_latency_stats
        df = get_tool_latency_stats(populated_db)
        assert not df.empty
        assert "avg_latency_ms" in df.columns
        assert df["avg_latency_ms"].iloc[0] > 0

    def test_get_router_log(self, db):
        from src.analysis.model_router import log_routing_decision
        from src.data.queries import get_router_log
        log_routing_decision(db, "test-sess", "hello world" * 10,
                            "deepseek-v4-flash", 0.2)
        df = get_router_log(db)
        assert not df.empty
        assert "complexity_score" in df.columns

    def test_get_daily_optimization_savings(self, db):
        from src.data.queries import get_daily_optimization_savings
        df = get_daily_optimization_savings(db)
        assert isinstance(df, pd.DataFrame)


# ── Date Range Filters ───────────────────────────────────────────────────────

class TestDateFilters:
    def test_date_filtered_sessions_includes(self, populated_db):
        from src.data.queries import get_all_sessions_date_filtered
        df = get_all_sessions_date_filtered(
            populated_db, start_date="2026-05-01", end_date="2026-06-15"
        )
        assert len(df) == 5

    def test_date_filtered_sessions_excludes(self, populated_db):
        from src.data.queries import get_all_sessions_date_filtered
        df = get_all_sessions_date_filtered(
            populated_db, start_date="2025-01-01", end_date="2025-06-01"
        )
        assert df.empty

    def test_date_filtered_sessions_combines_with_project(self, populated_db):
        from src.data.queries import get_all_sessions_date_filtered
        df = get_all_sessions_date_filtered(
            populated_db, project="project-a",
            start_date="2026-05-01", end_date="2026-06-15",
        )
        assert len(df) == 3
        assert all(p == "project-a" for p in df["project"])

    def test_daily_trends_date_filtered(self, populated_db):
        from src.data.queries import get_daily_trends_date_filtered
        df = get_daily_trends_date_filtered(
            populated_db, start_date="2026-06-01", end_date="2026-06-15"
        )
        assert len(df) == 1
        assert df.iloc[0]["date"] == "2026-06-01"


# ── CSV Export ───────────────────────────────────────────────────────────────

class TestExport:
    def test_csv_export_non_empty(self, populated_db):
        from src.data.queries import get_recent_sessions
        df = get_recent_sessions(populated_db, limit=5)
        csv = df.to_csv(index=False).encode("utf-8")
        assert len(csv) > 0
        assert b"session_id" in csv.lower() or b"Session" in csv or b"project" in csv.lower()

    def test_json_export(self):
        data = [{"a": 1, "b": "test"}]
        json_str = json.dumps(data, ensure_ascii=False, indent=2, default=str)
        parsed = json.loads(json_str)
        assert parsed == data

    def test_csv_empty_dataframe_no_error(self):
        from src.dashboard.components.export import csv_download_button
        # Should not raise — just a no-op for empty DataFrames
        csv_download_button(pd.DataFrame(), "empty.csv")


# ── Dashboard Interactivity ──────────────────────────────────────────────────

class TestDashboardInteractivity:
    def test_rule_toggle_then_query(self, db):
        """Toggle rule 1 off, verify it stays disabled, then toggle back on."""
        assert db.toggle_rule_enabled(1, False) is True
        row = db.fetch_one("SELECT enabled FROM optimization_rules WHERE id = 1")
        assert row["enabled"] == 0

        assert db.toggle_rule_enabled(1, True) is True
        row = db.fetch_one("SELECT enabled FROM optimization_rules WHERE id = 1")
        assert row["enabled"] == 1

    def test_auto_apply_dry_run_idempotent(self, db_with_findings):
        """Dry run should not modify any rows."""
        from src.analysis.auto_apply import auto_apply_recommendations
        before = db_with_findings.fetch_one(
            "SELECT COUNT(*) as cnt FROM optimization_log WHERE was_applied = 1"
        )
        result = auto_apply_recommendations(db_with_findings, threshold=0.0, dry_run=True)
        assert result["dry_run"] is True
        after = db_with_findings.fetch_one(
            "SELECT COUNT(*) as cnt FROM optimization_log WHERE was_applied = 1"
        )
        assert after["cnt"] == before["cnt"]

    def test_auto_apply_wet_run_modifies(self, db_with_findings):
        """Wet run should actually mark entries as applied."""
        from src.analysis.auto_apply import auto_apply_recommendations
        result = auto_apply_recommendations(db_with_findings, threshold=0.0)
        assert result["applied_count"] > 0
        row = db_with_findings.fetch_one(
            "SELECT COUNT(*) as cnt FROM optimization_log WHERE was_applied = 1"
        )
        assert row["cnt"] > 0


# ── Integration Tests ────────────────────────────────────────────────────────

class TestPhase6Integration:
    def test_token_usage_after_full_session(self, db):
        """Simulate a stop hook workflow: insert session, cost, and token_usage."""
        session_id = "full-sess-001"
        db.insert_session(session_id, "deepseek-v4-pro", project_name="test-project")
        db.upsert_cost_summary({
            "session_id": session_id,
            "project_name": "test-project",
            "model": "deepseek-v4-pro",
            "total_input_tokens": 5000,
            "total_output_tokens": 2000,
            "total_cache_hit_tokens": 500,
            "total_cost_rmb": 0.021,
            "api_cost_rmb": 0.021,
            "local_cost_rmb": 0.0,
            "tool_calls_count": 5,
            "duration_minutes": 10.0,
            "tokens_per_rmb": 333333,
        })
        db.insert_token_usage({
            "session_id": session_id,
            "model": "deepseek-v4-pro",
            "input_tokens": 5000,
            "output_tokens": 2000,
            "cache_hit_tokens": 500,
            "cache_write_tokens": 0,
            "estimated": True,
            "cost_input": 0.015,
            "cost_output": 0.006,
            "cost_total": 0.021,
        })
        row = db.fetch_one(
            "SELECT * FROM token_usage WHERE session_id = ?", (session_id,)
        )
        assert row is not None
        assert row["input_tokens"] == 5000
        assert row["cost_total"] == 0.021

    def test_update_project_savings_chain(self, db_with_findings):
        """Full chain: run analysis → auto-apply → upsert_daily → update_project_savings."""
        from src.analysis.auto_apply import auto_apply_recommendations

        auto_apply_recommendations(db_with_findings, threshold=0.0)
        db_with_findings.upsert_daily_aggregate("2026-06-01")
        db_with_findings.update_project_savings("project-a")

        daily = db_with_findings.fetch_one(
            "SELECT optimization_savings_rmb FROM daily_aggregates WHERE date = '2026-06-01'"
        )
        assert daily is not None

        proj = db_with_findings.fetch_one(
            "SELECT estimated_cost_saved_rmb FROM project_tracking WHERE project_name = 'project-a'"
        )
        assert proj is not None

    def test_backup_and_restore(self, db_with_findings, tmp_path):
        """Backup should create a usable database copy."""
        backup_path = str(tmp_path / "backup.db")
        db_with_findings.backup_database(backup_path)
        # Open the backup and verify data
        import sqlite3
        conn = sqlite3.connect(backup_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT COUNT(*) as cnt FROM sessions").fetchone()
        assert rows["cnt"] == 5
        conn.close()

    def test_logging_setup_idempotent(self, tmp_path):
        """Calling setup_logging twice should not add duplicate handlers."""
        log_file = str(tmp_path / "idem.log")
        with mock.patch("src.utils.logging_setup._get_logging_config") as mock_cfg:
            mock_cfg.return_value = {
                "level": "INFO", "file": log_file,
                "max_size_mb": 1, "backup_count": 1,
            }
            setup_logging()
            first_count = len(logging.getLogger("cost_control").handlers)
            setup_logging()
            second_count = len(logging.getLogger("cost_control").handlers)
            assert first_count == second_count


# ── Charts ───────────────────────────────────────────────────────────────────

class TestChartsPhase6:
    def test_anomaly_scatter(self):
        from src.dashboard.components.charts import anomaly_scatter
        df = pd.DataFrame([
            {"session": "sess-1", "z_score": 3.0, "value": 0.5, "type": "Cost"},
            {"session": "sess-2", "z_score": 1.0, "value": 0.1, "type": "Cost"},
            {"session": "sess-3", "z_score": 2.8, "value": 0.4, "type": "Token"},
        ])
        fig = anomaly_scatter(df, threshold=2.5)
        assert fig is not None
        assert len(fig.data) >= 1

    def test_savings_trend_chart(self):
        from src.dashboard.components.charts import savings_trend_chart
        df = pd.DataFrame([
            {"date": "2026-06-01", "daily_savings": 0.01, "cumulative_savings": 0.01},
            {"date": "2026-06-02", "daily_savings": 0.02, "cumulative_savings": 0.03},
        ])
        fig = savings_trend_chart(df)
        assert fig is not None
        assert len(fig.data) >= 1

    def test_tool_latency_bar(self):
        from src.dashboard.components.charts import tool_latency_bar
        df = pd.DataFrame([
            {"tool": "Write", "calls": 5, "avg_latency_ms": 10.5, "max_latency_ms": 50},
            {"tool": "Read", "calls": 3, "avg_latency_ms": 5.0, "max_latency_ms": 20},
        ])
        fig = tool_latency_bar(df)
        assert fig is not None

    def test_routing_pie(self):
        from src.dashboard.components.charts import routing_pie
        df = pd.DataFrame([
            {"model": "deepseek-v4-pro", "count": 10},
            {"model": "deepseek-v4-flash", "count": 15},
        ])
        fig = routing_pie(df)
        assert fig is not None
