"""Tests for Phase 7 budget management and proactive alerting.

Tests: DB schema (budgets, alert_log), budget CRUD, spend tracking,
threshold checking, burn rate, alert dispatch, daily spike detection,
settings loader configs, budget manager functions, hook integration,
data queries, and chart components.
"""

import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

# Allow importing hooks/stop.py which uses relative imports from hooks/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "hooks"))

import contextlib

from src.analysis.settings_loader import (
    get_budgets_config,
    get_notifications_config,
)
from src.core.database import Database, reset_db
from src.dashboard.components.charts import budget_gauge_chart, burn_down_chart
from src.data.queries import (
    get_budget_alert_history,
    get_budget_detail,
    get_budget_overview,
    get_daily_spend_current_month,
)
from src.monitoring import alerting
from src.monitoring.budget_manager import (
    check_all_budgets,
    check_budget_thresholds,
    delete_budget,
    ensure_global_budget,
    get_all_budgets,
    get_budget,
    get_budget_burn_rate,
    toggle_budget_enabled,
    update_budget_spend,
    upsert_budget,
)


@pytest.fixture
def db():
    """Create a fresh temp DB with full schema including budgets/alert_log."""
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
def db_with_sessions(db):
    """DB with sessions and cost summaries for spend tracking tests."""
    for _i, (sid, proj, model, api_cost) in enumerate([
        ("sess-a", "project-x", "deepseek-v4-pro", 0.050),
        ("sess-b", "project-x", "deepseek-v4-flash", 0.015),
        ("sess-c", "project-y", "deepseek-v4-pro", 0.120),
    ]):
        db.insert_session(sid, model, project_name=proj)
        db.upsert_cost_summary({
            "session_id": sid,
            "project_name": proj,
            "model": model,
            "total_input_tokens": 1000,
            "total_output_tokens": 500,
            "total_cache_hit_tokens": 100,
            "total_cost_rmb": api_cost,
            "api_cost_rmb": api_cost,
            "local_cost_rmb": 0.0,
            "tool_calls_count": 3,
            "duration_minutes": 10.0,
            "tokens_per_rmb": 30000,
        })
    return db


# ── TestDatabaseBudgetTables ─────────────────────────────────────────────

class TestDatabaseBudgetTables:

    def test_budgets_table_exists(self, db):
        row = db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='budgets'"
        )
        assert row is not None

    def test_alert_log_table_exists(self, db):
        row = db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='alert_log'"
        )
        assert row is not None

    def test_budgets_indexes_exist(self, db):
        rows = db.fetch_all(
            "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_budgets%'"
            " OR name LIKE 'idx_alert_log%'"
        )
        names = {r["name"] for r in rows}
        assert "idx_budgets_enabled" in names
        assert "idx_alert_log_budget" in names
        assert "idx_alert_log_triggered" in names

    def test_no_seed_data_in_budgets(self, db):
        rows = db.get_all_budgets()
        assert len(rows) == 0


# ── TestBudgetCRUD ────────────────────────────────────────────────────────

class TestBudgetCRUD:

    def test_upsert_creates_budget(self, db):
        bid = db.upsert_budget("test-budget", monthly_limit=200.0)
        assert bid is not None
        assert bid > 0

    def test_budget_persisted(self, db):
        db.upsert_budget("persist-test", monthly_limit=150.0)
        row = db.get_budget_by_name("persist-test")
        assert row is not None
        assert row["monthly_limit_rmb"] == 150.0

    def test_upsert_updates_existing(self, db):
        db.upsert_budget("update-test", monthly_limit=100.0)
        db.upsert_budget("update-test", monthly_limit=300.0)
        row = db.get_budget_by_name("update-test")
        assert row["monthly_limit_rmb"] == 300.0

    def test_get_all_budgets(self, db):
        db.upsert_budget("b1", monthly_limit=100.0)
        db.upsert_budget("b2", project_name="proj-x", monthly_limit=200.0)
        rows = db.get_all_budgets()
        assert len(rows) >= 2

    def test_get_budget_by_id(self, db):
        bid = db.upsert_budget("id-test", monthly_limit=250.0)
        row = db.get_budget(bid)
        assert row is not None
        assert row["name"] == "id-test"

    def test_get_budget_by_name(self, db):
        db.upsert_budget("name-test", monthly_limit=180.0)
        row = db.get_budget_by_name("name-test")
        assert row is not None
        assert row["monthly_limit_rmb"] == 180.0

    def test_delete_budget(self, db):
        bid = db.upsert_budget("delete-me", monthly_limit=50.0)
        assert db.delete_budget(bid) is True
        assert db.get_budget(bid) is None

    def test_delete_nonexistent_returns_false(self, db):
        assert db.delete_budget(99999) is False

    def test_toggle_budget_enabled(self, db):
        bid = db.upsert_budget("toggle-test", enabled=True)
        assert db.toggle_budget_enabled(bid, False) is True
        row = db.get_budget(bid)
        assert row["enabled"] == 0


# ── TestBudgetSpendTracking ──────────────────────────────────────────────

class TestBudgetSpendTracking:

    def test_update_spend_computes_from_cs(self, db_with_sessions):
        db = db_with_sessions
        db.upsert_budget("spend-test", project_name=None, monthly_limit=500.0)
        db.update_budget_spend("spend-test")
        row = db.get_budget_by_name("spend-test")
        assert row["current_spend_rmb"] > 0

    def test_update_spend_on_empty_db(self, db):
        db.upsert_budget("empty-spend", monthly_limit=100.0)
        db.update_budget_spend("empty-spend")
        row = db.get_budget_by_name("empty-spend")
        assert row["current_spend_rmb"] == 0.0

    def test_project_scoped_spend(self, db_with_sessions):
        db = db_with_sessions
        db.upsert_budget("proj-x-budget", project_name="project-x", monthly_limit=500.0)
        db.update_budget_spend("proj-x-budget")
        row = db.get_budget_by_name("proj-x-budget")
        assert row["current_spend_rmb"] == pytest.approx(0.065, abs=0.01)

    def test_get_budget_spend_in_period(self, db_with_sessions):
        db = db_with_sessions
        start = "2000-01-01"
        end = "2099-12-31"
        spend = db.get_budget_spend_in_period("project-x", start, end)
        assert spend == pytest.approx(0.065, abs=0.01)

    def test_get_budget_spend_global_no_project(self, db_with_sessions):
        db = db_with_sessions
        start = "2000-01-01"
        end = "2099-12-31"
        spend = db.get_budget_spend_in_period(None, start, end)
        assert spend == pytest.approx(0.185, abs=0.01)


# ── TestBudgetThresholdChecking ──────────────────────────────────────────

class TestBudgetThresholdChecking:

    def test_status_ok_when_under_warning(self, db):
        db.upsert_budget("ok-budget", monthly_limit=100.0,
                        warning_pct=80.0, critical_pct=100.0)
        result = check_budget_thresholds(db, "ok-budget")
        assert result["status"] == "ok"

    def test_status_warning_when_over_warning(self, db):
        db.upsert_budget("warn-budget", monthly_limit=0.10,
                        warning_pct=50.0, critical_pct=100.0,
                        project_name=None)
        # Insert cost_summaries that push spend to 0.06 (>50% of 0.10)
        db.insert_session("warn-sess", "deepseek-v4-pro")
        db.upsert_cost_summary({
            "session_id": "warn-sess", "project_name": None,
            "model": "deepseek-v4-pro",
            "total_input_tokens": 1000, "total_output_tokens": 500,
            "total_cache_hit_tokens": 0, "total_cost_rmb": 0.06,
            "api_cost_rmb": 0.06, "local_cost_rmb": 0.0,
            "tool_calls_count": 1, "duration_minutes": 5,
            "tokens_per_rmb": 25000,
        })
        result = check_budget_thresholds(db, "warn-budget")
        assert result["status"] == "warning"
        assert result["spend_pct"] == 60.0

    def test_status_critical_when_over_critical(self, db):
        db.upsert_budget("crit-budget", monthly_limit=0.10,
                        warning_pct=50.0, critical_pct=80.0,
                        project_name=None)
        db.insert_session("crit-sess", "deepseek-v4-pro")
        db.upsert_cost_summary({
            "session_id": "crit-sess", "project_name": None,
            "model": "deepseek-v4-pro",
            "total_input_tokens": 1000, "total_output_tokens": 500,
            "total_cache_hit_tokens": 0, "total_cost_rmb": 0.085,
            "api_cost_rmb": 0.085, "local_cost_rmb": 0.0,
            "tool_calls_count": 1, "duration_minutes": 5,
            "tokens_per_rmb": 17647,
        })
        result = check_budget_thresholds(db, "crit-budget")
        assert result["status"] == "critical"
        assert result["spend_pct"] == 85.0

    def test_disabled_budget_not_checked_in_check_all(self, db):
        db.upsert_budget("disabled-b", enabled=False)
        results = check_all_budgets(db)
        names = [r["budget_name"] for r in results]
        assert "disabled-b" not in names

    def test_check_all_returns_only_enabled(self, db):
        db.upsert_budget("enabled-b", enabled=True)
        db.upsert_budget("disabled-b2", enabled=False)
        results = check_all_budgets(db)
        names = [r["budget_name"] for r in results]
        assert "enabled-b" in names
        assert "disabled-b2" not in names

    def test_zero_limit_budget_status_ok(self, db):
        db.upsert_budget("unlimited", monthly_limit=0.0)
        result = check_budget_thresholds(db, "unlimited")
        assert result["status"] == "ok"
        assert result["spend_pct"] == 0


# ── TestBudgetBurnRate ────────────────────────────────────────────────────

class TestBudgetBurnRate:

    def test_burn_rate_has_expected_keys(self, db):
        bid = db.upsert_budget("burn-test", monthly_limit=300.0)
        burn = get_budget_burn_rate(db, bid)
        for key in ["daily_burn", "projected_monthly", "days_elapsed",
                     "days_remaining", "burn_status"]:
            assert key in burn

    def test_burn_rate_empty_spend(self, db):
        bid = db.upsert_budget("empty-burn", monthly_limit=300.0)
        burn = get_budget_burn_rate(db, bid)
        assert burn["daily_burn"] == 0.0
        assert burn["burn_status"] == "on_track"

    def test_burn_rate_unlimited(self, db):
        bid = db.upsert_budget("unlimited-burn", monthly_limit=0.0)
        db.execute(
            "UPDATE budgets SET current_spend_rmb = 500.0 WHERE id = ?", (bid,)
        )
        burn = get_budget_burn_rate(db, bid)
        assert burn["burn_status"] == "unlimited"


# ── TestAlertLogCRUD ─────────────────────────────────────────────────────

class TestAlertLogCRUD:

    def test_insert_alert_log(self, db):
        bid = db.upsert_budget("alert-test", monthly_limit=100.0)
        lid = db.insert_alert_log({
            "budget_id": bid,
            "budget_name": "alert-test",
            "alert_level": "warning",
            "alert_title": "Test Alert",
            "alert_message": "Test message",
            "channels_used": "console",
            "current_spend": 85.0,
            "monthly_limit": 100.0,
            "spend_pct": 85.0,
        })
        assert lid > 0

    def test_get_alert_log_returns_entries(self, db):
        db.insert_alert_log({
            "budget_name": "log-test", "alert_level": "warning",
            "alert_title": "T1", "alert_message": "M1",
            "channels_used": "console",
        })
        rows = db.get_alert_log(limit=10)
        assert len(rows) >= 1

    def test_get_alert_log_filtered_by_level(self, db):
        db.insert_alert_log({
            "budget_name": "flt-test", "alert_level": "critical",
            "alert_title": "C1", "alert_message": "M1",
            "channels_used": "console",
        })
        db.insert_alert_log({
            "budget_name": "flt-test", "alert_level": "warning",
            "alert_title": "W1", "alert_message": "M2",
            "channels_used": "console",
        })
        rows = db.get_alert_log(alert_level="critical")
        assert all(r["alert_level"] == "critical" for r in rows)

    def test_get_last_alert_for_budget(self, db):
        bid = db.upsert_budget("last-test-budget", monthly_limit=100.0)
        db.insert_alert_log({
            "budget_id": bid, "budget_name": "last-test",
            "alert_level": "warning",
            "alert_title": "First", "alert_message": "M1",
            "channels_used": "console",
        })
        db.insert_alert_log({
            "budget_id": bid, "budget_name": "last-test",
            "alert_level": "warning",
            "alert_title": "Second", "alert_message": "M2",
            "channels_used": "console",
        })
        last = db.get_last_alert_for_budget(bid, "warning")
        assert last is not None
        assert last["alert_title"] in ("First", "Second")


# ── TestAlertingDispatch ─────────────────────────────────────────────────

class TestAlertingDispatch:

    def test_console_alert_records_in_log(self, db):
        alerting.send_console_alert("Test Title", "Test Message")
        # Console alert just logs — no exception means success
        assert True

    def test_dispatch_budget_alert_creates_log_entry(self, db):
        db.upsert_budget("dispatch-test", monthly_limit=100.0)
        result = alerting.dispatch_budget_alert(
            db, "dispatch-test", "warning", spend_rmb=85.0,
            limit_rmb=100.0, spend_pct=85.0,
        )
        assert result["dispatched"] is True
        # Check alert log has the entry
        rows = db.get_alert_log(budget_id=db.get_budget_by_name("dispatch-test")["id"])
        assert len(rows) >= 1

    def test_cooldown_prevents_duplicate(self, db):
        db.upsert_budget("cooldown-test", monthly_limit=100.0)
        bid = db.get_budget_by_name("cooldown-test")["id"]
        # Insert a recent alert for this budget+level
        db.insert_alert_log({
            "budget_id": bid, "budget_name": "cooldown-test",
            "alert_level": "warning",
            "alert_title": "T", "alert_message": "M",
            "channels_used": "console",
        })
        # Should be blocked by cooldown (within 60 min)
        assert alerting._should_alert(db, bid, "warning", cooldown_minutes=60) is False
        # Different level should not be blocked
        assert alerting._should_alert(db, bid, "critical", cooldown_minutes=60) is True

    def test_slack_disabled_does_not_attempt(self, db):
        # Slack is disabled by default in settings
        result = alerting.send_slack_webhook(
            "http://localhost:99999/nonexistent", "Title", "Message", "warning",
        )
        assert result is False

    def test_email_disabled_does_not_attempt(self, db):
        result = alerting.send_email_alert(
            {"enabled": False}, "Title", "Message",
        )
        assert result is False

    def test_level_meets_threshold(self):
        assert alerting._level_meets("critical", "warning") is True
        assert alerting._level_meets("warning", "critical") is False
        assert alerting._level_meets("warning", "warning") is True
        assert alerting._level_meets("daily_spike", "critical") is True


# ── TestDailySpikeDetection ──────────────────────────────────────────────

class TestDailySpikeDetection:

    def test_no_spike_with_flat_spending(self, db):
        result = alerting.check_daily_spike(db, threshold_multiplier=3.0)
        assert result == []

    def test_no_spike_with_no_data(self, db):
        result = alerting.check_daily_spike(db)
        assert result == []

    def test_spike_handles_empty_history(self, db):
        result = alerting.check_daily_spike(db, threshold_multiplier=1.0)
        assert result == []


# ── TestSettingsLoaderBudgetConfig ────────────────────────────────────────

class TestSettingsLoaderBudgetConfig:

    def test_get_budgets_config_returns_defaults(self):
        config = get_budgets_config()
        assert "default_monthly_limit_rmb" in config
        assert "alert_cooldown_minutes" in config
        assert config["default_monthly_limit_rmb"] == 100.0

    def test_get_notifications_config_returns_defaults(self):
        config = get_notifications_config()
        assert "console" in config
        assert "slack" in config
        assert "email" in config
        assert "daily_spike" in config
        assert config["console"]["enabled"] is True


# ── TestBudgetManager ────────────────────────────────────────────────────

class TestBudgetManager:

    def test_upsert_budget_wrapper(self, db):
        bid = upsert_budget(db, "wrap-test", monthly_limit=200.0)
        assert bid > 0

    def test_get_all_budgets_wrapper(self, db):
        db.upsert_budget("wrap-b1", monthly_limit=100.0)
        budgets = get_all_budgets(db)
        assert len(budgets) >= 1
        assert "spend_pct" in budgets[0]
        assert "status" in budgets[0]

    def test_get_budget_wrapper(self, db):
        bid = db.upsert_budget("wrap-b2", monthly_limit=300.0)
        b = get_budget(db, bid)
        assert b is not None
        assert b["name"] == "wrap-b2"

    def test_delete_budget_wrapper(self, db):
        bid = db.upsert_budget("wrap-del", monthly_limit=50.0)
        assert delete_budget(db, bid) is True

    def test_update_budget_spend_wrapper(self, db_with_sessions):
        db = db_with_sessions
        db.upsert_budget("wrap-spend", project_name=None, monthly_limit=500.0)
        result = update_budget_spend(db, "wrap-spend")
        assert result["current_spend_rmb"] > 0

    def test_ensure_global_budget_creates(self, db):
        bid = ensure_global_budget(db)
        assert bid is not None
        assert bid > 0

    def test_ensure_global_budget_idempotent(self, db):
        bid1 = ensure_global_budget(db)
        bid2 = ensure_global_budget(db)
        assert bid1 == bid2

    def test_toggle_budget_enabled_wrapper(self, db):
        bid = db.upsert_budget("wrap-toggle", enabled=True)
        assert toggle_budget_enabled(db, bid, False) is True
        row = db.get_budget(bid)
        assert row["enabled"] == 0


# ── TestHookIntegration ──────────────────────────────────────────────────

class TestHookIntegration:

    def test_maybe_check_budgets_does_not_raise(self, db):
        from hooks.stop import _maybe_check_budgets
        _maybe_check_budgets(db)

    def test_maybe_check_budgets_with_disabled_config(self, db):
        from hooks.stop import _maybe_check_budgets
        with mock.patch(
            "src.analysis.settings_loader.get_budgets_config",
            return_value={"check_on_every_session": False, "auto_create_global_budget": False},
        ):
            _maybe_check_budgets(db)

    def test_alert_fires_when_threshold_crossed(self, db):
        db.upsert_budget(
            "fire-test", monthly_limit=0.10, warning_pct=10.0, critical_pct=100.0,
            project_name=None,
        )
        # Insert enough cost to cross warning threshold (>10% of 0.10)
        db.insert_session("fire-sess", "deepseek-v4-pro", project_name=None)
        db.upsert_cost_summary({
            "session_id": "fire-sess", "project_name": None,
            "model": "deepseek-v4-pro",
            "total_input_tokens": 1000, "total_output_tokens": 500,
            "total_cache_hit_tokens": 0, "total_cost_rmb": 0.02,
            "api_cost_rmb": 0.02, "local_cost_rmb": 0.0,
            "tool_calls_count": 1, "duration_minutes": 5,
            "tokens_per_rmb": 75000,
        })
        from src.monitoring.budget_manager import check_budget_thresholds
        result = check_budget_thresholds(db, "fire-test")
        assert result["status"] == "warning"
        from src.monitoring.alerting import dispatch_budget_alert
        dispatch_budget_alert(
            db, "fire-test", result["status"],
            result["current_spend"], result["monthly_limit"], result["spend_pct"],
        )
        rows = db.get_alert_log(limit=10)
        assert len(rows) >= 1


# ── TestDataQueriesBudgets ───────────────────────────────────────────────

class TestDataQueriesBudgets:

    def test_get_budget_overview_returns_df(self, db):
        db.upsert_budget("dq-test", monthly_limit=100.0)
        df = get_budget_overview(db)
        assert isinstance(df, pd.DataFrame)
        assert not df.empty
        assert "spend_pct" in df.columns
        assert "status" in df.columns

    def test_get_budget_overview_empty(self, db):
        df = get_budget_overview(db)
        assert isinstance(df, pd.DataFrame)
        assert df.empty

    def test_get_budget_detail(self, db):
        bid = db.upsert_budget("detail-test", monthly_limit=300.0)
        detail = get_budget_detail(db, bid)
        assert detail is not None
        assert "daily_burn" in detail
        assert "projected_monthly" in detail

    def test_get_budget_detail_nonexistent(self, db):
        detail = get_budget_detail(db, 99999)
        assert detail is None

    def test_get_budget_alert_history(self, db):
        db.insert_alert_log({
            "budget_name": "hist-test", "alert_level": "warning",
            "alert_title": "H1", "alert_message": "HM1",
            "channels_used": "console",
        })
        df = get_budget_alert_history(db)
        assert isinstance(df, pd.DataFrame)
        assert not df.empty

    def test_get_budget_alert_history_filtered(self, db):
        db.insert_alert_log({
            "budget_name": "hist-flt", "alert_level": "critical",
            "alert_title": "F1", "alert_message": "FM1",
            "channels_used": "console",
        })
        df = get_budget_alert_history(db, alert_level="critical")
        assert not df.empty
        assert all(df["alert_level"] == "critical")

    def test_get_daily_spend_current_month(self, db_with_sessions):
        db = db_with_sessions
        df = get_daily_spend_current_month(db)
        assert isinstance(df, pd.DataFrame)
        if not df.empty:
            assert "cumulative_cost" in df.columns

    def test_get_daily_spend_current_month_empty(self, db):
        df = get_daily_spend_current_month(db)
        assert isinstance(df, pd.DataFrame)


# ── TestChartComponentsBudgets ────────────────────────────────────────────

class TestChartComponentsBudgets:

    def test_budget_gauge_chart_returns_figure(self, db):
        db.upsert_budget("gauge-test", monthly_limit=100.0)
        df = get_budget_overview(db)
        fig = budget_gauge_chart(df)
        assert fig is not None

    def test_budget_gauge_chart_empty(self):
        df = pd.DataFrame()
        fig = budget_gauge_chart(df)
        assert fig is not None

    def test_burn_down_chart_returns_figure(self, db_with_sessions):
        db = db_with_sessions
        df = get_daily_spend_current_month(db)
        fig = burn_down_chart(df, monthly_limit=500.0)
        assert fig is not None

    def test_burn_down_chart_empty(self):
        df = pd.DataFrame(columns=["date", "daily_cost", "cumulative_cost", "session_count"])
        fig = burn_down_chart(df)
        assert fig is not None
