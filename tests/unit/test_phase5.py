"""Tests for Phase 5 automation, LLM, and reporting modules.

Tests: database extensions, settings loader extensions, auto-apply engine,
prompt optimizer (mocked LLM), report generator, and integration tests.
"""

import contextlib
import os
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from src.analysis import settings_loader
from src.analysis.auto_apply import (
    auto_apply_recommendations,
    compute_confidence,
    get_apply_stats,
    get_auto_apply_candidates,
)
from src.core.database import Database, reset_db
from src.llm.prompt_optimizer import (
    analyze_prompt_with_deepseek,
    estimate_token_savings,
    optimize_prompt,
)
from src.report.report_generator import (
    collect_report_data,
    generate_report,
    render_html,
    render_pdf,
)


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
            "total_cache_hit_tokens": 0,
            "total_cost_rmb": api_cost + local_cost,
            "api_cost_rmb": api_cost,
            "local_cost_rmb": local_cost,
            "tool_calls_count": tools,
            "duration_minutes": dur,
            "tokens_per_rmb": int((in_tok + out_tok) / (api_cost + local_cost)) if (api_cost + local_cost) > 0 else 0,
        })

    # Tool events for repetition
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


@pytest.fixture
def db_with_findings(populated_db):
    """DB with optimization log entries at varying severities."""
    from src.analysis.rule_engine import run_analysis_cycle
    run_analysis_cycle(populated_db)
    return populated_db


# ── Database Extensions ─────────────────────────────────────────────────────

class TestDatabaseExtensions:
    def test_mark_optimization_applied(self, db):
        db.insert_session("test-sess", "deepseek-v4-flash")
        db.insert_optimization_log({
            "rule_id": 1, "session_id": "test-sess",
            "detected_pattern": "test pattern", "potential_savings_rmb": 0.05,
        })
        log_entry = db.fetch_one(
            "SELECT id FROM optimization_log WHERE session_id = 'test-sess'"
        )
        log_id = log_entry["id"]
        assert db.mark_optimization_applied(log_id) is True

        row = db.fetch_one("SELECT * FROM optimization_log WHERE id = ?", (log_id,))
        assert row["was_applied"] == 1
        assert row["applied_at"] is not None

    def test_mark_already_applied(self, db):
        """Idempotent: already-applied rows are not updated again."""
        db.insert_session("test-sess", "deepseek-v4-flash")
        db.execute(
            "INSERT INTO optimization_log (rule_id, session_id, detected_pattern, was_applied) "
            "VALUES (1, 'test-sess', 'already done', 1)"
        )
        log_id = db.fetch_one("SELECT last_insert_rowid() as id")["id"]
        assert db.mark_optimization_applied(log_id) is False

    def test_mark_nonexistent(self, db):
        assert db.mark_optimization_applied(99999) is False

    def test_get_session_count(self, db_with_findings):
        assert db_with_findings.get_session_count() == 5

    def test_get_session_count_empty(self, db):
        assert db.get_session_count() == 0


# ── Settings Loader Extensions ──────────────────────────────────────────────

class TestSettingsLoaderExtensions:
    def test_get_ollama_config(self):
        config = settings_loader.get_ollama_config()
        assert "host" in config
        assert "model" in config
        assert "timeout" in config
        assert config["model"] == "deepseek-8b"

    def test_get_deepseek_api_config(self):
        config = settings_loader.get_deepseek_api_config()
        assert "base_url" in config
        assert "api_key_env" in config
        assert config["api_key_env"] == "DEEPSEEK_API_KEY"

    def test_get_auto_report_config(self):
        config = settings_loader.get_auto_report_config()
        assert "auto_report_every_n_sessions" in config
        assert config["auto_report_every_n_sessions"] == 10


# ── Auto-Apply Engine ───────────────────────────────────────────────────────

class TestAutoApply:
    def test_compute_confidence_high(self):
        finding = {"severity": "high", "potential_savings_rmb": 0.5}
        confidence = compute_confidence(finding, total_spend=1.0, detection_count=5)
        assert confidence > 0.7

    def test_compute_confidence_low(self):
        finding = {"severity": "low", "potential_savings_rmb": 0.0}
        confidence = compute_confidence(finding, total_spend=1.0, detection_count=1)
        assert confidence < 0.3

    def test_compute_confidence_repetition_bonus(self):
        finding = {"severity": "medium", "potential_savings_rmb": 0.1}
        low_rep = compute_confidence(finding, total_spend=1.0, detection_count=1)
        high_rep = compute_confidence(finding, total_spend=1.0, detection_count=10)
        assert high_rep > low_rep

    def test_get_auto_apply_candidates_empty(self, db):
        candidates = get_auto_apply_candidates(db)
        assert candidates == []

    def test_get_auto_apply_candidates_populated(self, db_with_findings):
        candidates = get_auto_apply_candidates(db_with_findings, threshold=0.0)
        assert len(candidates) > 0
        for c in candidates:
            assert "confidence" in c
            assert "log_id" in c
            assert 0.0 <= c["confidence"] <= 1.0

    def test_auto_apply_dry_run(self, db_with_findings):
        result = auto_apply_recommendations(db_with_findings, threshold=0.0, dry_run=True)
        assert result["dry_run"] is True
        assert "candidates" in result

        # Verify nothing was actually written
        row = db_with_findings.fetch_one(
            "SELECT COUNT(*) as cnt FROM optimization_log WHERE was_applied = 1"
        )
        assert row["cnt"] == 0

    def test_auto_apply_wet_run(self, db_with_findings):
        result = auto_apply_recommendations(db_with_findings, threshold=0.0)
        assert result["applied_count"] > 0
        assert result["total_savings_applied"] > 0

        row = db_with_findings.fetch_one(
            "SELECT COUNT(*) as cnt FROM optimization_log WHERE was_applied = 1"
        )
        assert row["cnt"] == result["applied_count"]

    def test_get_apply_stats(self, db_with_findings):
        auto_apply_recommendations(db_with_findings, threshold=0.0)
        stats = get_apply_stats(db_with_findings)
        assert stats["total_logs"] > 0
        assert stats["applied_count"] > 0
        assert stats["unapplied_count"] >= 0
        assert stats["apply_rate"] > 0.0
        assert stats["total_applied_savings"] > 0


# ── Prompt Optimizer ────────────────────────────────────────────────────────

class TestPromptOptimizer:
    def test_estimate_token_savings(self):
        long_text = "hello world " * 100
        short_text = "hello"
        result = estimate_token_savings(long_text, short_text)
        assert result["original_tokens"] > result["optimized_tokens"]
        assert result["tokens_saved"] > 0
        assert result["savings_pct"] > 0

    def test_estimate_token_savings_empty_original(self):
        result = estimate_token_savings("", "hello")
        assert result["original_tokens"] == 0
        assert result["savings_pct"] == 0.0

    @mock.patch("src.llm.prompt_optimizer.analyze_prompt_with_ollama")
    def test_optimize_prompt_ollama(self, mock_analyze):
        mock_analyze.return_value = {
            "original_tokens": 500,
            "optimized_text": "shorter version",
            "optimized_tokens": 300,
            "tokens_saved": 200,
            "savings_pct": 40.0,
            "suggestions": ["Remove filler words"],
            "provider": "ollama",
            "model": "deepseek-8b",
            "available": True,
        }
        result = optimize_prompt("Hello world " * 100, provider="ollama")
        assert result["available"] is True
        assert result["tokens_saved"] == 200
        assert result["savings_pct"] == 40.0

    @mock.patch("src.llm.prompt_optimizer.analyze_prompt_with_ollama")
    def test_optimize_prompt_ollama_unavailable(self, mock_analyze):
        mock_analyze.return_value = {
            "error": "Ollama not reachable", "available": False,
        }
        result = optimize_prompt("test", provider="ollama")
        assert result["available"] is False
        assert "error" in result

    @mock.patch("src.llm.prompt_optimizer.analyze_prompt_with_deepseek")
    def test_optimize_prompt_deepseek(self, mock_analyze):
        mock_analyze.return_value = {
            "original_tokens": 800,
            "optimized_text": "concise prompt",
            "optimized_tokens": 400,
            "tokens_saved": 400,
            "savings_pct": 50.0,
            "suggestions": ["Be more direct", "Remove examples"],
            "provider": "deepseek",
            "model": "deepseek-chat",
            "available": True,
        }
        result = optimize_prompt("test " * 200, provider="deepseek")
        assert result["available"] is True
        assert result["provider"] == "deepseek"

    @mock.patch("src.llm.prompt_optimizer.analyze_prompt_with_deepseek")
    def test_optimize_prompt_deepseek_no_key(self, mock_analyze):
        mock_analyze.return_value = {
            "error": "DEEPSEEK_API_KEY not set", "available": False,
        }
        result = optimize_prompt("test", provider="deepseek")
        assert result["available"] is False

    def test_optimize_prompt_empty(self):
        result = optimize_prompt("", provider="ollama")
        assert result["available"] is False

    def test_analyze_deepseek_no_key_real(self):
        """Without mocking, DeepSeek should gracefully report missing API key."""
        with mock.patch.dict(os.environ, {}, clear=True):
            result = analyze_prompt_with_deepseek("test prompt")
            assert result["available"] is False
            assert "DEEPSEEK_API_KEY" in result.get("error", "")


# ── Report Generator ────────────────────────────────────────────────────────

class TestReportGenerator:
    def test_collect_report_data_empty(self, db):
        data = collect_report_data(db)
        assert "kpi" in data
        assert data["kpi"]["total_sessions"] == 0
        assert data["kpi"]["total_cost_rmb"] == 0
        assert "recommendations" in data
        assert "projects" in data

    def test_collect_report_data_populated(self, db_with_findings):
        data = collect_report_data(db_with_findings)
        assert data["kpi"]["total_sessions"] == 5
        assert data["kpi"]["total_cost_rmb"] > 0
        assert "trend" in data
        assert "projection" in data
        assert "savings" in data
        assert "apply_stats" in data
        assert "period" in data

    def test_render_html(self, db_with_findings):
        data = collect_report_data(db_with_findings)
        html = render_html(data)
        assert "<html" in html.lower()
        assert "Total Cost" in html or "total" in html.lower()
        assert "AI Cost Control Report" in html

    def test_render_pdf(self, db_with_findings):
        data = collect_report_data(db_with_findings)
        html = render_html(data)
        try:
            pdf_bytes = render_pdf(html)
            assert len(pdf_bytes) > 0
        except RuntimeError as e:
            if "WeasyPrint" in str(e):
                pytest.skip("WeasyPrint not available (likely missing GTK3 DLLs on Windows)")

    def test_generate_report(self, db_with_findings, tmp_path):
        result = generate_report(db_with_findings, output_dir=str(tmp_path), format="html")
        assert result["session_count"] == 5
        assert os.path.exists(result["html_path"])

    def test_generate_report_creates_pdf(self, db_with_findings, tmp_path):
        try:
            result = generate_report(db_with_findings, output_dir=str(tmp_path), format="pdf")
            if result.get("pdf_error"):
                pytest.skip(f"WeasyPrint error: {result['pdf_error']}")
            assert os.path.exists(result["pdf_path"])
        except RuntimeError:
            pytest.skip("WeasyPrint not available")


# ── Integration Tests ───────────────────────────────────────────────────────

class TestPhase5Integration:
    def test_analysis_to_auto_apply_pipeline(self, populated_db):
        """Full pipeline: run analysis cycle → auto-apply → verify."""
        from src.analysis.rule_engine import run_analysis_cycle

        summary = run_analysis_cycle(populated_db)
        assert summary["total_findings"] > 0

        result = auto_apply_recommendations(populated_db, threshold=0.0)
        assert result["applied_count"] > 0

        stats = get_apply_stats(populated_db)
        assert stats["applied_count"] > 0

    def test_auto_apply_then_query(self, db_with_findings):
        auto_apply_recommendations(db_with_findings, threshold=0.0)
        stats = get_apply_stats(db_with_findings)
        assert stats["applied_count"] > 0
        assert stats["total_applied_savings"] >= 0
        assert stats["apply_rate"] > 0.0

    def test_report_reflects_auto_apply(self, db_with_findings):
        auto_apply_recommendations(db_with_findings, threshold=0.0)
        data = collect_report_data(db_with_findings)
        assert data["apply_stats"]["applied_count"] > 0
        assert data["apply_stats"]["total_applied_savings"] >= 0

    def test_report_after_analysis_cycle(self, populated_db):
        from src.analysis.rule_engine import run_analysis_cycle
        run_analysis_cycle(populated_db)
        data = collect_report_data(populated_db)
        assert data["kpi"]["total_sessions"] == 5
        assert len(data["recommendations"]) > 0
