"""Tests for Phase 4 — Analysis Engine.

Tests all 6 modules: settings_loader, rule_engine, anomaly_detector,
trend_analyzer, model_router, recommendations.
"""

import contextlib
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from src.analysis import settings_loader
from src.analysis.anomaly_detector import (
    _zscore,
    detect_all_anomalies,
    detect_cost_anomalies,
    detect_token_anomalies,
    detect_tool_anomalies,
)
from src.analysis.model_router import (
    get_routing_stats,
    log_routing_decision,
    recommend_model,
    score_complexity,
)
from src.analysis.recommendations import (
    generate_recommendations,
    get_savings_potential,
    get_top_recommendations,
)
from src.analysis.rule_engine import (
    evaluate_all_rules,
    run_analysis_cycle,
)
from src.analysis.trend_analyzer import (
    analyze_cost_trend,
    analyze_project_trends,
    get_cost_savings_summary,
    project_monthly_cost,
)
from src.core.database import Database, reset_db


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
    """DB with 5 sessions, cost summaries, tool events, daily aggregates."""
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
            "total_cache_hit_tokens": 0,
            "total_cost_rmb": api_cost + local_cost,
            "api_cost_rmb": api_cost,
            "local_cost_rmb": local_cost,
            "tool_calls_count": tools,
            "duration_minutes": dur,
            "tokens_per_rmb": int((in_tok + out_tok) / (api_cost + local_cost)) if (api_cost + local_cost) > 0 else 0,
        })

    # Tool events for repetition detection
    for _ in range(5):
        db.insert_tool_event({
            "session_id": "sess-001",
            "tool_name": "Write",
            "tool_input_size": 200,
            "tool_result_size": 100,
            "estimated_input_tokens": 50,
            "estimated_result_tokens": 30,
        })

    # Daily aggregates
    for day in ["2026-05-28", "2026-05-29", "2026-05-30", "2026-05-31", "2026-06-01"]:
        db.upsert_daily_aggregate(day)

    # Project tracking
    db.upsert_project_tracking("project-a", "/home/project-a")
    db.upsert_project_tracking("project-b", "/home/project-b")

    return db


class TestSettingsLoader:
    def test_load_settings(self):
        settings = settings_loader.load_settings()
        assert isinstance(settings, dict)
        assert "database" in settings
        assert "optimization" in settings

    def test_get_optimization_config(self):
        config = settings_loader.get_optimization_config()
        assert "anomaly_zscore_threshold" in config
        assert config["anomaly_zscore_threshold"] == 2.5
        assert config["learning_window_days"] == 30

    def test_get_model_router_config(self):
        config = settings_loader.get_model_router_config()
        assert config["local_threshold"] == 0.30
        assert config["flash_threshold"] == 0.70

    def test_get_dashboard_config(self):
        config = settings_loader.get_dashboard_config()
        assert config["port"] == 8501
        assert config["theme"] == "light"


class TestZScore:
    def test_zscore_empty(self):
        assert _zscore([]) == []

    def test_zscore_single(self):
        assert _zscore([5.0]) == [0.0]

    def test_zscore_uniform(self):
        scores = _zscore([3.0, 3.0, 3.0])
        assert scores == [0.0, 0.0, 0.0]

    def test_zscore_anomaly(self):
        # With 9 baseline + 1 outlier, z-score exceeds 2.0
        values = [1.0] * 9 + [20.0]
        scores = _zscore(values)
        assert scores[-1] > 2.0
        assert all(abs(s) < 0.6 for s in scores[:9])


class TestRuleEngine:
    def test_evaluate_all_rules_empty(self, db):
        findings = evaluate_all_rules(db)
        assert isinstance(findings, list)

    def test_evaluate_all_rules_populated(self, populated_db):
        findings = evaluate_all_rules(populated_db)
        assert isinstance(findings, list)
        # Should detect: Pro for simple (sess-005 with 3 tools), read-only waste,
        # possibly repetition (sess-001 with 5 Write calls)
        assert len(findings) > 0

    def test_run_analysis_cycle(self, populated_db):
        summary = run_analysis_cycle(populated_db)
        assert "total_findings" in summary
        assert "by_severity" in summary
        assert "total_potential_savings_rmb" in summary
        assert "rules_evaluated" in summary

    def test_run_analysis_cycle_empty(self, db):
        summary = run_analysis_cycle(db)
        assert summary["total_findings"] == 0

    def test_findings_have_required_fields(self, populated_db):
        findings = evaluate_all_rules(populated_db)
        for f in findings:
            assert "rule_id" in f
            assert "rule_name" in f
            assert "session_id" in f
            assert "detected_pattern" in f
            assert "potential_savings_rmb" in f

    def test_pro_for_simple_tasks_detected(self, populated_db):
        """sess-005 uses Pro with only 3 tool calls — should trigger R2."""
        findings = evaluate_all_rules(populated_db)
        r2_findings = [f for f in findings if f["rule_name"] == "R2_ProModelForSimpleTasks"]
        sess_ids = [f["session_id"] for f in r2_findings]
        assert "sess-005" in sess_ids

    def test_repetition_detected(self, populated_db):
        """sess-001 has 5 Write calls — should trigger R6."""
        findings = evaluate_all_rules(populated_db)
        r6_findings = [f for f in findings if f["rule_name"] == "R6_RepetitionDetection"]
        sess_ids = [f["session_id"] for f in r6_findings]
        assert "sess-001" in sess_ids

    def test_cache_miss_detected(self, populated_db):
        """All sessions have 0 cache hits — R3 should detect."""
        findings = evaluate_all_rules(populated_db)
        r3_findings = [f for f in findings if f["rule_name"] == "R3_CacheMissPattern"]
        assert len(r3_findings) > 0


class TestAnomalyDetector:
    def test_cost_anomalies_empty(self, db):
        anomalies = detect_cost_anomalies(db)
        assert isinstance(anomalies, list)
        assert len(anomalies) == 0  # < 5 data points

    def test_token_anomalies_empty(self, db):
        anomalies = detect_token_anomalies(db)
        assert len(anomalies) == 0

    def test_detect_all_anomalies_populated(self, populated_db):
        result = detect_all_anomalies(populated_db)
        assert "cost_anomalies" in result
        assert "token_anomalies" in result
        assert "tool_anomalies" in result
        assert "total_anomalies" in result
        assert "unique_sessions" in result

    def test_anomaly_structure(self, populated_db):
        """If anomalies found, verify their structure."""
        result = detect_all_anomalies(populated_db)
        for a in result["cost_anomalies"]:
            assert "session_id" in a
            assert "score" in a
            assert "value" in a
            assert "metric" in a

    def test_tool_anomalies_require_data(self, populated_db):
        anomalies = detect_tool_anomalies(populated_db)
        # sess-004 has 45 tool calls, others have 2-12 — should be detectable
        assert isinstance(anomalies, list)


class TestTrendAnalyzer:
    def test_analyze_cost_trend_populated(self, populated_db):
        trend = analyze_cost_trend(populated_db)
        assert "direction" in trend
        assert trend["direction"] in ("increasing", "decreasing", "stable")
        assert "daily_slope_rmb" in trend

    def test_analyze_cost_trend_insufficient(self, db):
        trend = analyze_cost_trend(db)
        assert trend["insufficient_data"] is True

    def test_project_monthly_cost(self, populated_db):
        projection = project_monthly_cost(populated_db)
        assert "projected_monthly_rmb" in projection
        assert "confidence_low" in projection
        assert "confidence_high" in projection

    def test_project_monthly_cost_empty(self, db):
        projection = project_monthly_cost(db)
        assert projection["insufficient_data"] is True

    def test_analyze_project_trends(self, populated_db):
        df = analyze_project_trends(populated_db)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert set(df["project"]) == {"project-a", "project-b"}

    def test_analyze_project_trends_empty(self, db):
        df = analyze_project_trends(db)
        assert df.empty

    def test_cost_savings_summary(self, populated_db):
        summary = get_cost_savings_summary(populated_db)
        assert "total_spend_rmb" in summary
        assert "savings_rate" in summary
        assert summary["total_spend_rmb"] > 0

    def test_cost_savings_summary_empty(self, db):
        summary = get_cost_savings_summary(db)
        assert summary["total_spend_rmb"] == 0
        assert summary["savings_rate"] == 0.0


class TestModelRouter:
    def test_score_complexity_simple(self):
        result = score_complexity("Hello, how are you?", tool_count=0)
        assert "complexity_score" in result
        assert result["complexity_score"] < 0.1
        assert result["tool_count"] == 0

    def test_score_complexity_moderate(self):
        long_prompt = "x" * 30000  # ~7500 tokens
        result = score_complexity(long_prompt, tool_count=15)
        assert 0.15 < result["complexity_score"] < 0.5

    def test_score_complexity_high(self):
        very_long = "y" * 200000  # ~50000 tokens
        result = score_complexity(very_long, tool_count=40)
        assert result["complexity_score"] > 0.5

    def test_recommend_local(self):
        result = recommend_model(0.15)
        assert result["model"] == "deepseek-8b-local"

    def test_recommend_flash(self):
        result = recommend_model(0.50)
        assert result["model"] == "deepseek-v4-flash"

    def test_recommend_pro(self):
        result = recommend_model(0.85)
        assert result["model"] == "deepseek-v4-pro"

    def test_recommend_boundary_at_local(self):
        result = recommend_model(0.30)
        assert result["model"] == "deepseek-8b-local"

    def test_recommend_boundary_at_flash(self):
        result = recommend_model(0.70)
        assert result["model"] == "deepseek-v4-flash"

    def test_log_routing_decision(self, populated_db):
        log_routing_decision(
            populated_db,
            session_id="router-test-001",
            prompt_text="Write a Python function to sort a list",
            selected_model="deepseek-v4-flash",
        )
        stats = get_routing_stats(populated_db)
        assert stats["total_routing_decisions"] >= 1

    def test_get_routing_stats_empty(self, db):
        stats = get_routing_stats(db)
        assert stats["total_routing_decisions"] == 0
        assert stats["potential_savings_rmb"] == 0.0

    def test_recommend_with_custom_thresholds(self):
        custom = {"local_threshold": 0.5, "flash_threshold": 0.8}
        result = recommend_model(0.6, thresholds=custom)
        assert result["model"] == "deepseek-v4-flash"


class TestRecommendations:
    def test_generate_recommendations_empty(self, db):
        recs = generate_recommendations(db)
        assert isinstance(recs, list)

    def test_generate_recommendations_populated(self, populated_db):
        recs = generate_recommendations(populated_db)
        assert isinstance(recs, list)
        for r in recs:
            assert "priority" in r
            assert r["priority"] in ("high", "medium", "low")
            assert "category" in r
            assert "title" in r
            assert "potential_savings" in r

    def test_recommendations_sorted_by_priority(self, populated_db):
        recs = generate_recommendations(populated_db)
        if len(recs) >= 2:
            priorities = [r["priority"] for r in recs]
            order = {"high": 0, "medium": 1, "low": 2}
            for i in range(len(priorities) - 1):
                assert order[priorities[i]] <= order[priorities[i + 1]]

    def test_top_recommendations(self, populated_db):
        top = get_top_recommendations(populated_db, n=3)
        assert len(top) <= 3

    def test_get_savings_potential(self, populated_db):
        potential = get_savings_potential(populated_db)
        assert "total_addressable_savings_rmb" in potential
        assert "recommendation_count" in potential
        assert "by_category" in potential

    def test_get_savings_potential_empty(self, db):
        potential = get_savings_potential(db)
        assert isinstance(potential, dict)
        assert potential["recommendation_count"] == 0


class TestAnalysisIntegration:
    """End-to-end: analysis cycle writes to DB and subsequent queries see results."""

    def test_analysis_cycle_writes_log(self, populated_db):
        summary = run_analysis_cycle(populated_db)
        assert summary["total_findings"] > 0

        log_entries = populated_db.fetch_all(
            "SELECT * FROM optimization_log ORDER BY created_at DESC"
        )
        assert len(log_entries) >= summary["total_findings"]

    def test_recommendations_reflect_analysis(self, populated_db):
        run_analysis_cycle(populated_db)
        recs = generate_recommendations(populated_db)
        # After analysis cycle, should have recommendations
        assert len(recs) > 0

    def test_anomalies_after_cycle(self, populated_db):
        """Anomaly detection still works after analysis cycle."""
        run_analysis_cycle(populated_db)
        result = detect_all_anomalies(populated_db)
        assert isinstance(result, dict)
        assert "total_anomalies" in result

    def test_routing_stats_accumulate(self, populated_db):
        log_routing_decision(populated_db, "rt-1", "simple query", "deepseek-v4-flash")
        log_routing_decision(populated_db, "rt-2", "complex analysis" * 100, "deepseek-v4-pro")
        stats = get_routing_stats(populated_db)
        assert stats["total_routing_decisions"] >= 2
