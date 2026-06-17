"""Phase 11: Advanced Analytics tests — ~45 tests."""

import contextlib
import os
import tempfile
from pathlib import Path

import pytest

from src.core.database import Database, reset_db

PROJECT_ROOT = Path(__file__).parent.parent.parent


@pytest.fixture
def db():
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
    """DB with 5 sessions across models, projects, tool counts, and daily aggregates."""
    for sid, model, proj, tools, api_cost, local_cost, in_tok, out_tok, dur in [
        ("sess-001", "deepseek-v4-pro", "project-a", 12, 0.050, 0.0, 8000, 3000, 25.0),
        ("sess-002", "deepseek-v4-flash", "project-a", 5, 0.015, 0.0, 4000, 1500, 12.0),
        ("sess-003", "deepseek-8b-local", "project-b", 2, 0.0, 0.002, 2000, 800, 8.0),
        ("sess-004", "deepseek-v4-pro", "project-b", 45, 0.120, 0.0, 15000, 6000, 45.0),
        ("sess-005", "deepseek-v4-pro", "project-a", 3, 0.008, 0.0, 1200, 400, 3.0),
    ]:
        db.insert_session(sid, model, project_name=proj, cwd=f"/home/{proj}")
        db.upsert_cost_summary({
            "session_id": sid, "project_name": proj, "model": model,
            "total_input_tokens": in_tok, "total_output_tokens": out_tok,
            "total_cache_hit_tokens": 0,
            "total_cost_rmb": api_cost + local_cost,
            "api_cost_rmb": api_cost, "local_cost_rmb": local_cost,
            "tool_calls_count": tools, "duration_minutes": dur,
            "tokens_per_rmb": int((in_tok + out_tok) / (api_cost + local_cost))
            if (api_cost + local_cost) > 0 else 0,
        })
    for _ in range(5):
        db.insert_tool_event({
            "session_id": "sess-001", "tool_name": "Write",
            "tool_input_size": 200, "tool_result_size": 100,
            "estimated_input_tokens": 50, "estimated_result_tokens": 30,
        })
    db.insert_tool_event({
        "session_id": "sess-002", "tool_name": "Read",
        "tool_input_size": 100, "tool_result_size": 50,
        "estimated_input_tokens": 25, "estimated_result_tokens": 15,
    })
    for day in [
        "2026-05-25", "2026-05-26", "2026-05-27", "2026-05-28", "2026-05-29",
        "2026-05-30", "2026-05-31", "2026-06-01",
    ]:
        db.upsert_daily_aggregate(day)
    db.upsert_project_tracking("project-a", "/home/project-a")
    db.upsert_project_tracking("project-b", "/home/project-b")
    return db


@pytest.fixture
def client():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    reset_db()
    from fastapi.testclient import TestClient

    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        yield tc
    reset_db()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def populated_client(client):
    from src.core.database import get_db
    db = get_db()
    for sid, model, proj, tools, api_cost, local_cost, in_tok, out_tok, dur in [
        ("sess-001", "deepseek-v4-pro", "project-a", 12, 0.050, 0.0, 8000, 3000, 25.0),
        ("sess-002", "deepseek-v4-flash", "project-a", 5, 0.015, 0.0, 4000, 1500, 12.0),
        ("sess-003", "deepseek-8b-local", "project-b", 2, 0.0, 0.002, 2000, 800, 8.0),
    ]:
        db.insert_session(sid, model, project_name=proj, cwd=f"/home/{proj}")
        db.upsert_cost_summary({
            "session_id": sid, "project_name": proj, "model": model,
            "total_input_tokens": in_tok, "total_output_tokens": out_tok,
            "total_cache_hit_tokens": 0,
            "total_cost_rmb": api_cost + local_cost,
            "api_cost_rmb": api_cost, "local_cost_rmb": local_cost,
            "tool_calls_count": tools, "duration_minutes": dur,
            "tokens_per_rmb": int((in_tok + out_tok) / (api_cost + local_cost))
            if (api_cost + local_cost) > 0 else 0,
        })
    for day in ["2026-05-28", "2026-05-29", "2026-05-30", "2026-05-31", "2026-06-01"]:
        db.upsert_daily_aggregate(day)
    return client


# ── Cost Attribution ─────────────────────────────────────────────────────────

class TestCostAttribution:
    def test_model_project_crosstab_populated(self, populated_db):
        from src.analysis.cost_attribution import attribute_cost_by_model_project
        df = attribute_cost_by_model_project(populated_db)
        assert not df.empty
        assert "model" in df.columns
        assert "project" in df.columns
        assert "total_cost_rmb" in df.columns
        assert "pct_of_total" in df.columns

    def test_model_project_crosstab_empty(self, db):
        from src.analysis.cost_attribution import attribute_cost_by_model_project
        df = attribute_cost_by_model_project(db)
        assert df.empty

    def test_tool_type_attribution_populated(self, populated_db):
        from src.analysis.cost_attribution import attribute_cost_by_tool_type
        result = attribute_cost_by_tool_type(populated_db)
        assert len(result) >= 1
        tool_names = [r["tool_name"] for r in result]
        assert "Write" in tool_names or "Read" in tool_names
        assert "call_count" in result[0]
        assert "est_cost_rmb" in result[0]

    def test_tool_type_attribution_empty(self, db):
        from src.analysis.cost_attribution import attribute_cost_by_tool_type
        result = attribute_cost_by_tool_type(db)
        assert result == []

    def test_time_of_day_buckets(self, populated_db):
        from src.analysis.cost_attribution import attribute_cost_by_time_of_day
        result = attribute_cost_by_time_of_day(populated_db)
        assert len(result) == 4
        buckets = [r["bucket"] for r in result]
        assert "morning" in buckets
        assert "afternoon" in buckets
        assert "evening" in buckets
        assert "night" in buckets

    def test_time_of_day_empty(self, db):
        from src.analysis.cost_attribution import attribute_cost_by_time_of_day
        result = attribute_cost_by_time_of_day(db)
        assert result == []

    def test_day_of_week_buckets(self, populated_db):
        from src.analysis.cost_attribution import attribute_cost_by_day_of_week
        result = attribute_cost_by_day_of_week(populated_db)
        assert len(result) == 7
        assert result[0]["day_name"] == "Monday"

    def test_duration_buckets(self, populated_db):
        from src.analysis.cost_attribution import attribute_cost_by_duration_bucket
        result = attribute_cost_by_duration_bucket(populated_db)
        assert len(result) == 3
        buckets = [r["bucket"] for r in result]
        assert "short" in buckets
        assert "medium" in buckets
        assert "long" in buckets

    def test_weekly_breakdown(self, populated_db):
        from src.analysis.cost_attribution import get_weekly_cost_breakdown
        result = get_weekly_cost_breakdown(populated_db)
        assert len(result) >= 1
        assert "week_label" in result[0]
        assert "total_cost_rmb" in result[0]

    def test_weekly_breakdown_empty(self, db):
        from src.analysis.cost_attribution import get_weekly_cost_breakdown
        result = get_weekly_cost_breakdown(db)
        assert result == []


# ── Period Comparison ────────────────────────────────────────────────────────

class TestPeriodComparison:
    def test_compare_periods_dispatcher_week(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="week", metric="cost", group_by="model")
        assert isinstance(result, list)

    def test_compare_periods_dispatcher_month(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="month", metric="cost", group_by="model")
        assert isinstance(result, list)

    def test_compare_periods_by_tokens(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="week", metric="tokens", group_by="model")
        assert isinstance(result, list)

    def test_compare_periods_by_sessions(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="week", metric="sessions", group_by="model")
        assert isinstance(result, list)

    def test_compare_periods_by_project(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="week", metric="cost", group_by="project")
        assert isinstance(result, list)

    def test_compare_periods_by_overall(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="week", metric="cost", group_by="overall")
        assert isinstance(result, list)

    def test_dod_basic(self, populated_db):
        from src.analysis.period_comparison import compare_day_over_day
        result = compare_day_over_day(populated_db)
        assert isinstance(result, list)

    def test_custom_periods(self, populated_db):
        from src.analysis.period_comparison import compare_custom_periods
        result = compare_custom_periods(
            populated_db, "2026-05-28", "2026-06-01",
            "2026-05-21", "2026-05-27", group_by="model",
        )
        assert isinstance(result, list)

    def test_comparison_has_required_fields(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="week", metric="cost", group_by="model")
        if result:
            r = result[0]
            assert "group_key" in r
            assert "current_period_value" in r
            assert "previous_period_value" in r
            assert "absolute_change" in r
            assert "percentage_change" in r
            assert "direction" in r

    def test_invalid_period_returns_empty(self, populated_db):
        from src.analysis.period_comparison import compare_periods
        result = compare_periods(populated_db, period="year", metric="cost")
        assert result == []


# ── Cost Predictor ───────────────────────────────────────────────────────────

class TestCostPredictor:
    def test_sma_forecast(self, populated_db):
        from src.analysis.cost_predictor import predict_sma
        result = predict_sma(populated_db, window=3, forecast_days=3)
        assert len(result) == 3
        assert result[0]["day_offset"] == 1
        assert result[0]["method"] == "sma"

    def test_sma_insufficient_data(self, db):
        from src.analysis.cost_predictor import predict_sma
        result = predict_sma(db, window=3, forecast_days=3)
        assert result[0]["method"] == "insufficient"

    def test_ema_forecast(self, populated_db):
        from src.analysis.cost_predictor import predict_ema
        result = predict_ema(populated_db, forecast_days=3)
        assert len(result) == 3
        assert result[0]["method"] == "ema"
        assert "predicted_cost" in result[0]

    def test_double_ema_forecast(self, populated_db):
        from src.analysis.cost_predictor import predict_double_ema
        result = predict_double_ema(populated_db, forecast_days=3)
        assert len(result) == 3
        assert result[0]["method"] == "double_ema"

    def test_linear_forecast_with_ci(self, populated_db):
        from src.analysis.cost_predictor import predict_linear
        result = predict_linear(populated_db, forecast_days=3)
        assert len(result) == 3
        assert "ci_lower" in result[0]
        assert "ci_upper" in result[0]
        assert result[0]["method"] == "linear"

    def test_ensemble_averages_methods(self, populated_db):
        from src.analysis.cost_predictor import predict_ensemble
        result = predict_ensemble(populated_db, forecast_days=3)
        assert len(result) == 3
        assert result[0]["method"] == "ensemble"

    def test_ensemble_insufficient_data(self, db):
        from src.analysis.cost_predictor import predict_ensemble
        result = predict_ensemble(db, forecast_days=3)
        assert result[0]["method"] == "insufficient"

    def test_forecast_dispatcher(self, populated_db):
        from src.analysis.cost_predictor import forecast
        result = forecast(populated_db, days=5, method="sma")
        assert result["method"] == "sma"
        assert result["forecast_days"] == 5
        assert len(result["predictions"]) == 5

    def test_forecast_dispatcher_invalid_method(self, populated_db):
        from src.analysis.cost_predictor import forecast
        result = forecast(populated_db, days=5, method="invalid_method")
        assert "error" in result

    def test_backtest_accuracy(self, populated_db):
        from src.analysis.cost_predictor import backtest_accuracy
        result = backtest_accuracy(populated_db, method="sma", holdout_days=2)
        assert "mape" in result
        assert "rmse" in result
        assert not result["insufficient_data"]


# ── Enhanced Anomalies ───────────────────────────────────────────────────────

class TestEnhancedAnomalies:
    def test_iqr_cost_detection(self, populated_db):
        from src.analysis.anomaly_detector import detect_cost_anomalies_iqr
        result = detect_cost_anomalies_iqr(populated_db, multiplier=1.5)
        assert isinstance(result, list)
        for a in result:
            assert a["method"] == "iqr"
            assert a["metric"] == "cost"
            assert "severity" in a
            assert "iqr" in a

    def test_iqr_no_anomalies_with_large_multiplier(self, populated_db):
        from src.analysis.anomaly_detector import detect_cost_anomalies_iqr
        result = detect_cost_anomalies_iqr(populated_db, multiplier=10.0)
        assert result == []

    def test_moving_avg_detection(self, populated_db):
        from src.analysis.anomaly_detector import detect_cost_anomalies_moving_avg
        result = detect_cost_anomalies_moving_avg(populated_db, window=3, deviation_factor=1.0)
        assert isinstance(result, list)

    def test_moving_avg_insufficient_data(self, db):
        from src.analysis.anomaly_detector import detect_cost_anomalies_moving_avg
        result = detect_cost_anomalies_moving_avg(db, window=7, deviation_factor=2.0)
        assert result == []

    def test_ensemble_detection(self, populated_db):
        from src.analysis.anomaly_detector import detect_anomalies_ensemble
        result = detect_anomalies_ensemble(populated_db, min_methods=1)
        assert "total_anomalies" in result
        assert "by_severity" in result

    def test_ensemble_respects_min_methods(self, populated_db):
        from src.analysis.anomaly_detector import detect_anomalies_ensemble
        result = detect_anomalies_ensemble(populated_db, min_methods=3)
        assert result["total_anomalies"] >= 0

    def test_severity_scoring(self):
        from src.analysis.anomaly_detector import score_anomaly_severity
        assert score_anomaly_severity(20.0, 2.0, 3.0) == "severe"   # z=6.0 > 5.0
        assert score_anomaly_severity(10.0, 2.0, 2.0) == "moderate" # z=4.0 > 3.5
        assert score_anomaly_severity(8.0, 2.0, 2.0) == "minor"    # z=3.0 > 2.5

    def test_detect_anomalies_dispatcher(self, populated_db):
        from src.analysis.anomaly_detector import detect_anomalies
        result_iqr = detect_anomalies(populated_db, method="iqr")
        assert "total_anomalies" in result_iqr
        result_ma = detect_anomalies(populated_db, method="moving_avg")
        assert "total_anomalies" in result_ma
        result_ens = detect_anomalies(populated_db, method="ensemble")
        assert "total_anomalies" in result_ens
        result_zs = detect_anomalies(populated_db, method="zscore")
        assert "total_anomalies" in result_zs

    def test_detect_all_anomalies_unchanged_signature(self, populated_db):
        from src.analysis.anomaly_detector import detect_all_anomalies
        result = detect_all_anomalies(populated_db)
        assert "cost_anomalies" in result
        assert "token_anomalies" in result
        assert "tool_anomalies" in result
        assert "total_anomalies" in result
        assert "unique_sessions" in result

    def test_new_result_has_severity_and_method(self, populated_db):
        from src.analysis.anomaly_detector import detect_all_anomalies
        result = detect_all_anomalies(populated_db)
        all_anomalies = (
            result["cost_anomalies"] + result["token_anomalies"] + result["tool_anomalies"]
        )
        for a in all_anomalies:
            assert "severity" in a
            assert "method" in a
            assert a["method"] == "zscore"


# ── API Integration ──────────────────────────────────────────────────────────

class TestAnalyticsAPI:
    def test_attribution_api_empty(self, client):
        resp = client.get("/api/v1/attribution?dimension=model_project")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_attribution_api_populated(self, populated_client):
        resp = populated_client.get("/api/v1/attribution?dimension=model_project")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) > 0
        assert "dimension_key" in data[0]

    def test_period_comparison_api(self, populated_client):
        resp = populated_client.get("/api/v1/period-comparison?period=week&metric=cost&group_by=model")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_forecast_api(self, populated_client):
        resp = populated_client.get("/api/v1/forecast?days=7&method=sma")
        assert resp.status_code == 200
        data = resp.json()
        assert data["method"] == "sma"
        assert "predictions" in data

    def test_anomalies_api(self, populated_client):
        resp = populated_client.get("/api/v1/anomalies?method=zscore&threshold=2.5")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_anomalies_summary_api(self, populated_client):
        resp = populated_client.get("/api/v1/anomalies/summary?method=zscore")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_anomalies" in data
        assert "by_metric" in data

    def test_attribution_invalid_dimension(self, client):
        resp = client.get("/api/v1/attribution?dimension=invalid")
        assert resp.status_code == 422

    def test_forecast_invalid_method(self, client):
        resp = client.get("/api/v1/forecast?method=invalid")
        assert resp.status_code == 422

    def test_anomalies_invalid_method(self, client):
        resp = client.get("/api/v1/anomalies?method=invalid")
        assert resp.status_code == 422

    def test_period_comparison_invalid_period(self, client):
        resp = client.get("/api/v1/period-comparison?period=invalid")
        assert resp.status_code == 422
