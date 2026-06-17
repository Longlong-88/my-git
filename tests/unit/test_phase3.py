"""Tests for Phase 3 — Dashboard.

Tests data_queries.py functions directly against a temp DB.
Chart functions are tested for correct return types and empty-data handling.
"""

import contextlib
import tempfile
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pytest

from src.core.database import Database, reset_db
from src.dashboard.components.charts import (
    daily_cost_chart,
    daily_sessions_bar,
    model_comparison_bar,
    model_pie_chart,
    project_bar_chart,
    savings_by_type_bar,
    tool_frequency_bar,
)
from src.data.queries import (
    get_all_sessions,
    get_daily_trends,
    get_distinct_models,
    get_distinct_projects,
    get_model_distribution,
    get_optimization_log,
    get_optimization_rules,
    get_overview_metrics,
    get_project_summaries,
    get_recent_sessions,
    get_savings_by_rule_type,
    get_session_detail,
    get_tool_usage_stats,
)

PROJECT_ROOT = Path(__file__).parent.parent.parent


@pytest.fixture
def db():
    """Create a fresh temp DB with the full schema and seed data."""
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
    """DB pre-populated with session, cost, tool, project, and optimization data."""
    db.insert_session("sess-001", "deepseek-v4-pro",
                      project_name="test-project", cwd="/home/test-project")
    db.insert_session("sess-002", "deepseek-v4-flash",
                      project_name="test-project", cwd="/home/test-project")
    db.insert_session("sess-003", "deepseek-8b-local",
                      project_name="other-project", cwd="/home/other-project")

    # Tool events
    for i in range(3):
        db.insert_tool_event({
            "session_id": f"sess-00{i+1}",
            "tool_name": "Write" if i < 2 else "Bash",
            "tool_input_size": 200 + i * 100,
            "tool_result_size": 80 + i * 40,
            "estimated_input_tokens": 50 + i * 10,
            "estimated_result_tokens": 20 + i * 5,
        })

    # Cost summaries
    db.upsert_cost_summary({
        "session_id": "sess-001",
        "project_name": "test-project",
        "model": "deepseek-v4-pro",
        "total_input_tokens": 5000,
        "total_output_tokens": 2000,
        "total_cache_hit_tokens": 100,
        "total_cost_rmb": 0.015,
        "api_cost_rmb": 0.015,
        "local_cost_rmb": 0.0,
        "tool_calls_count": 2,
        "duration_minutes": 15.0,
        "tokens_per_rmb": 466666,
    })
    db.upsert_cost_summary({
        "session_id": "sess-002",
        "project_name": "test-project",
        "model": "deepseek-v4-flash",
        "total_input_tokens": 3000,
        "total_output_tokens": 1000,
        "total_cost_rmb": 0.005,
        "api_cost_rmb": 0.005,
        "local_cost_rmb": 0.0,
        "tool_calls_count": 1,
        "duration_minutes": 8.0,
        "tokens_per_rmb": 800000,
    })
    db.upsert_cost_summary({
        "session_id": "sess-003",
        "project_name": "other-project",
        "model": "deepseek-8b-local",
        "total_input_tokens": 2000,
        "total_output_tokens": 500,
        "total_cost_rmb": 0.001,
        "api_cost_rmb": 0.0,
        "local_cost_rmb": 0.001,
        "tool_calls_count": 1,
        "duration_minutes": 5.0,
        "tokens_per_rmb": 2500000,
    })

    # Daily aggregates
    db.upsert_daily_aggregate("2026-06-01")

    # Project tracking
    db.upsert_project_tracking("test-project", "/home/test-project")
    db.upsert_project_tracking("other-project", "/home/other-project")

    # Optimization log entry
    db.insert_optimization_log({
        "rule_id": 1,
        "session_id": "sess-001",
        "detected_pattern": "Input tokens exceeded 8000 threshold",
        "affected_tokens": 5000,
        "potential_savings_rmb": 0.003,
    })

    return db


class TestOverviewQueries:
    def test_empty_db(self, db):
        metrics = get_overview_metrics(db)
        assert metrics["total_sessions"] == 0
        assert metrics["total_cost_rmb"] == 0
        assert metrics["total_tokens"] == 0

    def test_populated_metrics(self, populated_db):
        metrics = get_overview_metrics(populated_db)
        assert metrics["total_sessions"] == 3
        assert metrics["total_cost_rmb"] > 0
        assert metrics["total_tokens"] > 0
        assert metrics["avg_tokens_per_rmb"] > 0

    def test_daily_trends_empty(self, db):
        df = get_daily_trends(db)
        assert isinstance(df, pd.DataFrame)
        assert df.empty

    def test_daily_trends_populated(self, populated_db):
        df = get_daily_trends(populated_db)
        assert isinstance(df, pd.DataFrame)
        assert not df.empty
        assert "date" in df.columns
        assert "total_cost" in df.columns

    def test_model_distribution(self, populated_db):
        df = get_model_distribution(populated_db)
        assert len(df) == 3
        assert set(df["model"]) == {"deepseek-v4-pro", "deepseek-v4-flash", "deepseek-8b-local"}

    def test_recent_sessions(self, populated_db):
        df = get_recent_sessions(populated_db, limit=5)
        assert len(df) == 3
        assert "cost_rmb" in df.columns


class TestSessionQueries:
    def test_all_sessions_no_filter(self, populated_db):
        df = get_all_sessions(populated_db)
        assert len(df) == 3

    def test_all_sessions_filter_by_project(self, populated_db):
        df = get_all_sessions(populated_db, project="test-project")
        assert len(df) == 2

    def test_all_sessions_filter_by_model(self, populated_db):
        df = get_all_sessions(populated_db, model="deepseek-8b-local")
        assert len(df) == 1

    def test_session_detail_exists(self, populated_db):
        detail = get_session_detail(populated_db, "sess-001")
        assert detail is not None
        assert detail["model"] == "deepseek-v4-pro"
        assert detail["project"] == "test-project"
        assert detail["input_tokens"] > 0
        assert len(detail["tool_events"]) > 0

    def test_session_detail_missing(self, db):
        detail = get_session_detail(db, "nonexistent")
        assert detail is None

    def test_session_detail_tool_events(self, populated_db):
        detail = get_session_detail(populated_db, "sess-001")
        for te in detail["tool_events"]:
            assert "name" in te
            assert "est_input_tokens" in te


class TestProjectQueries:
    def test_project_summaries(self, populated_db):
        df = get_project_summaries(populated_db)
        assert len(df) == 2
        assert set(df["project"]) == {"test-project", "other-project"}
        assert df["total_cost"].sum() > 0

    def test_distinct_projects(self, populated_db):
        projects = get_distinct_projects(populated_db)
        assert len(projects) == 2
        assert "test-project" in projects

    def test_distinct_models(self, populated_db):
        models = get_distinct_models(populated_db)
        assert len(models) == 3


class TestOptimizationQueries:
    def test_rules(self, populated_db):
        df = get_optimization_rules(populated_db)
        assert len(df) == 8  # seed rules
        assert "severity" in df.columns
        assert "suggestion" in df.columns

    def test_log(self, populated_db):
        df = get_optimization_log(populated_db)
        assert len(df) >= 1
        assert df.iloc[0]["rule_name"] is not None

    def test_savings_by_type(self, populated_db):
        df = get_savings_by_rule_type(populated_db)
        assert isinstance(df, pd.DataFrame)
        assert "total_savings" in df.columns


class TestToolUsageQueries:
    def test_tool_usage_empty(self, db):
        df = get_tool_usage_stats(db)
        assert isinstance(df, pd.DataFrame)
        assert df.empty

    def test_tool_usage_populated(self, populated_db):
        df = get_tool_usage_stats(populated_db)
        assert len(df) >= 2  # Write + Bash
        assert "calls" in df.columns
        assert df["calls"].sum() == 3


class TestChartComponents:
    """Chart functions return go.Figure and handle empty DataFrames."""

    def test_daily_cost_chart_empty(self):
        df = pd.DataFrame()
        fig = daily_cost_chart(df)
        assert isinstance(fig, go.Figure)

    def test_daily_cost_chart_populated(self):
        df = pd.DataFrame({
            "date": ["2026-06-01", "2026-06-02"],
            "api_cost": [0.01, 0.02],
            "local_cost": [0.001, 0.0],
        })
        fig = daily_cost_chart(df)
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2

    def test_model_pie_chart(self):
        df = pd.DataFrame({
            "model": ["Pro", "Flash", "Local"],
            "count": [5, 3, 1],
        })
        fig = model_pie_chart(df)
        assert isinstance(fig, go.Figure)

    def test_model_pie_empty(self):
        fig = model_pie_chart(pd.DataFrame())
        assert isinstance(fig, go.Figure)

    def test_daily_sessions_bar(self):
        df = pd.DataFrame({
            "date": ["2026-06-01", "2026-06-02"],
            "sessions": [3, 5],
        })
        fig = daily_sessions_bar(df)
        assert isinstance(fig, go.Figure)

    def test_project_bar_chart(self):
        df = pd.DataFrame({
            "project": ["proj-a", "proj-b"],
            "total_cost": [0.01, 0.005],
        })
        fig = project_bar_chart(df)
        assert isinstance(fig, go.Figure)

    def test_model_comparison_bar(self):
        comparisons = [
            {"model": "deepseek-v4-pro", "cost_rmb": 0.021},
            {"model": "deepseek-v4-flash", "cost_rmb": 0.007},
            {"model": "deepseek-8b-local", "cost_rmb": 0.002},
        ]
        fig = model_comparison_bar(comparisons)
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 3  # px.bar with color= creates one trace per model

    def test_model_comparison_bar_empty(self):
        fig = model_comparison_bar([])
        assert isinstance(fig, go.Figure)

    def test_savings_by_type_bar(self):
        df = pd.DataFrame({
            "rule_type": ["prompt_length", "cache_miss"],
            "total_savings": [0.01, 0.002],
        })
        fig = savings_by_type_bar(df)
        assert isinstance(fig, go.Figure)

    def test_tool_frequency_bar(self):
        df = pd.DataFrame({
            "tool": ["Write", "Edit", "Bash"],
            "calls": [10, 5, 3],
        })
        fig = tool_frequency_bar(df)
        assert isinstance(fig, go.Figure)


class TestDBExistence:
    """Verify the DB file is created when Database is instantiated."""

    def test_db_file_created(self, db):
        assert Path(db.db_path).exists()
