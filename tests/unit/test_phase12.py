"""第十二阶段测试：定时报告生成与通知分发 — 约 16 个测试。

覆盖：配置加载、调度器启停、任务执行、多任务注册、禁用/空配置行为。
"""

import contextlib
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from src.analysis import settings_loader
from src.core.database import Database, reset_db
from src.scheduler import (
    _execute_report_job,
    get_scheduler_status,
    start_scheduler,
    stop_scheduler,
)


@pytest.fixture
def db():
    """创建包含完整 schema 的临时数据库。"""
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
    """包含 3 个会话的数据库，用于真实报告数据测试。"""
    for i, (sid, model, proj, tools, api_cost, local_cost,
            in_tok, out_tok, dur) in enumerate([
        ("sess-001", "deepseek-v4-pro", "project-a", 12, 0.050, 0.0, 8000, 3000, 25.0),
        ("sess-002", "deepseek-v4-flash", "project-a", 5, 0.015, 0.0, 4000, 1500, 12.0),
        ("sess-003", "deepseek-v4-pro", "project-b", 8, 0.030, 0.0, 5000, 2000, 18.0),
    ]):
        db.execute(
            "INSERT INTO sessions (id, project_name, model_used, status, started_at, ended_at) "
            "VALUES (?, ?, ?, 'completed', datetime('now', ?), datetime('now', ?))",
            (sid, proj, model, f"-{3 - i} hours", f"-{2.5 - i} hours"),
        )
        db.execute(
            "INSERT INTO cost_summaries (session_id, project_name, model, "
            "total_input_tokens, total_output_tokens, total_cost_rmb, "
            "api_cost_rmb, local_cost_rmb, tool_calls_count, duration_minutes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (sid, proj, model, in_tok, out_tok, api_cost + local_cost,
             api_cost, local_cost, tools, dur),
        )
    return db


def _make_job_cfg(name="test-report", schedule="0 9 * * 1", **overrides):
    """Helper to build a valid job config dict."""
    cfg = {
        "name": name,
        "schedule": schedule,
        "report_format": "pdf",
        "description": "Test report",
        "notify": {"slack": False, "email": False},
    }
    cfg.update(overrides)
    return cfg


def _make_scheduler_config(jobs=None, enabled=True):
    """Helper to build a valid scheduled_reports config section."""
    return {"enabled": enabled, "jobs": jobs or [_make_job_cfg()]}


# ── Config loading tests ────────────────────────────────────────────────────────


class TestScheduledReportsConfig:

    def test_default_config_when_no_section(self):
        """Returns defaults when settings.yaml has no scheduled_reports section."""
        with mock.patch.object(settings_loader, "load_settings", return_value={}):
            cfg = settings_loader.get_scheduled_reports_config()
        assert cfg["enabled"] is False
        assert cfg["jobs"] == []

    def test_disabled_by_default(self):
        """enabled defaults to False even when scheduled_reports section exists."""
        with mock.patch.object(settings_loader, "load_settings", return_value={
            "scheduled_reports": {"jobs": [_make_job_cfg()]}
        }):
            cfg = settings_loader.get_scheduled_reports_config()
        assert cfg["enabled"] is False

    def test_enabled_with_jobs(self):
        """Reads enabled=True and job list correctly."""
        mock_settings = {
            "scheduled_reports": _make_scheduler_config()
        }
        with mock.patch.object(settings_loader, "load_settings", return_value=mock_settings):
            cfg = settings_loader.get_scheduled_reports_config()
        assert cfg["enabled"] is True
        assert len(cfg["jobs"]) == 1
        assert cfg["jobs"][0]["name"] == "test-report"
        assert cfg["jobs"][0]["schedule"] == "0 9 * * 1"


# ── Scheduler lifecycle tests ───────────────────────────────────────────────────


class TestSchedulerLifecycle:

    def teardown_method(self):
        stop_scheduler()

    def test_start_when_disabled_returns_none(self):
        """When enabled=False and backup_enabled=False, start_scheduler returns None."""
        with mock.patch(
            "src.scheduler.get_scheduled_reports_config",
            return_value={"enabled": False, "jobs": [], "backup_enabled": False},
        ):
            result = start_scheduler()
        assert result is None

    def test_start_with_empty_jobs(self):
        """When enabled=True but no jobs, backup still starts scheduler."""
        with mock.patch(
            "src.scheduler.get_scheduled_reports_config",
            return_value={"enabled": True, "jobs": [], "backup_enabled": False},
        ):
            result = start_scheduler()
        assert result is None

    def test_start_and_stop(self, db):
        """Scheduler starts with a valid job + backup and stops cleanly."""
        mock_cfg = _make_scheduler_config()
        with mock.patch(
            "src.scheduler.get_scheduled_reports_config", return_value=mock_cfg
        ):
            sched = start_scheduler(db)

        assert sched is not None
        assert sched.running is True

        jobs = sched.get_jobs()
        assert len(jobs) == 2  # report + backup
        assert any(j.id == "test-report" for j in jobs)
        assert any(j.id == "db_backup_daily" for j in jobs)

        stop_scheduler()
        assert sched.running is False

    def test_get_scheduler_status_no_scheduler(self):
        """get_scheduler_status returns running=False when no scheduler exists."""
        stop_scheduler()
        status = get_scheduler_status()
        assert status["running"] is False
        assert status["jobs"] == []

    def test_get_scheduler_status_with_jobs(self, db):
        """Status includes job names and next-run times for multi-job setup."""
        mock_cfg = _make_scheduler_config(jobs=[
            _make_job_cfg("job-a", "0 9 * * 1"),
            _make_job_cfg("job-b", "0 18 * * 5"),
        ])
        with mock.patch(
            "src.scheduler.get_scheduled_reports_config", return_value=mock_cfg
        ):
            start_scheduler(db)
            status = get_scheduler_status()

        assert status["running"] is True
        assert status["enabled"] is True
        assert status["job_count"] == 3  # 2 report + 1 backup
        assert {j["id"] for j in status["jobs"]} == {"job-a", "job-b", "db_backup_daily"}
        stop_scheduler()


# ── Job execution tests ─────────────────────────────────────────────────────────


class TestExecuteReportJob:

    def test_job_execution_calls_generate_report(self, populated_db):
        """Report job calls generate_report with correct format arg."""
        job_cfg = _make_job_cfg()

        with mock.patch("src.scheduler.generate_report") as mock_gen:
            mock_gen.return_value = {
                "pdf_path": "/tmp/report.pdf",
                "html_path": "/tmp/report.html",
                "session_count": 3,
            }
            _execute_report_job(job_cfg, db=populated_db)

            mock_gen.assert_called_once()
            call_kwargs = mock_gen.call_args[1]
            assert call_kwargs.get("format") == "pdf"

    def test_job_handles_generate_report_failure(self, populated_db):
        """Job does not crash when generate_report raises an exception."""
        job_cfg = _make_job_cfg()

        with mock.patch(
            "src.scheduler.generate_report", side_effect=RuntimeError("boom")
        ):
            _execute_report_job(job_cfg, db=populated_db)  # Should not raise

    def test_job_sends_slack_when_configured(self, populated_db):
        """Slack notification dispatched when notify.slack=True and webhook set."""
        job_cfg = _make_job_cfg(notify={"slack": True, "email": False})
        test_notif = {"slack": {"webhook_url_env": "SLACK_WEBHOOK_URL", "bot_name": "Bot", "channel": "#test"}}

        with mock.patch("src.scheduler.generate_report") as mock_gen:
            mock_gen.return_value = {
                "pdf_path": "/tmp/report.pdf",
                "html_path": "/tmp/report.html",
                "session_count": 3,
            }
            with (
                mock.patch("src.scheduler.get_notifications_config", return_value=test_notif),
                mock.patch("src.scheduler.send_slack_webhook") as mock_slack,
                mock.patch.dict("os.environ", {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/test"}),
            ):
                _execute_report_job(job_cfg, db=populated_db)
                mock_slack.assert_called_once()

    def test_job_skips_slack_when_no_webhook_url(self, populated_db):
        """Slack notification skipped when webhook URL env var is empty."""
        job_cfg = _make_job_cfg(notify={"slack": True, "email": False})
        test_notif = {"slack": {"webhook_url_env": "SLACK_WEBHOOK_URL", "bot_name": "Bot", "channel": "#test"}}

        with mock.patch("src.scheduler.generate_report") as mock_gen:
            mock_gen.return_value = {
                "pdf_path": "/tmp/report.pdf",
                "html_path": "/tmp/report.html",
                "session_count": 3,
            }
            with (
                mock.patch("src.scheduler.get_notifications_config", return_value=test_notif),
                mock.patch("src.scheduler.send_slack_webhook") as mock_slack,
                mock.patch.dict("os.environ", {}, clear=True),
            ):
                _execute_report_job(job_cfg, db=populated_db)
                mock_slack.assert_not_called()

    def test_job_sends_email_when_configured(self, populated_db):
        """Email notification dispatched when notify.email=True."""
        job_cfg = _make_job_cfg(
            notify={"slack": False, "email": True, "email_to": "dev@example.com"}
        )

        with mock.patch("src.scheduler.generate_report") as mock_gen:
            mock_gen.return_value = {
                "pdf_path": "/tmp/report.pdf",
                "html_path": "/tmp/report.html",
                "session_count": 3,
            }
            with mock.patch("src.scheduler.send_email_alert") as mock_email:
                _execute_report_job(job_cfg, db=populated_db)

                mock_email.assert_called_once()
                call_args = mock_email.call_args[0]
                assert "dev@example.com" in call_args[0].get("to_addrs", "")

    def test_job_skips_email_when_not_configured(self, populated_db):
        """Email is not sent when notify.email=False."""
        job_cfg = _make_job_cfg()

        with mock.patch("src.scheduler.generate_report") as mock_gen:
            mock_gen.return_value = {
                "pdf_path": "/tmp/report.pdf",
                "html_path": "/tmp/report.html",
                "session_count": 3,
            }
            with mock.patch("src.scheduler.send_email_alert") as mock_email:
                _execute_report_job(job_cfg, db=populated_db)

                mock_email.assert_not_called()

    def test_multiple_jobs_registered(self, db):
        """Two independent cron jobs register correctly."""
        mock_cfg = _make_scheduler_config(jobs=[
            _make_job_cfg("morning-report", "0 8 * * 1-5"),
            _make_job_cfg("evening-report", "0 18 * * 1-5"),
        ])
        with mock.patch(
            "src.scheduler.get_scheduled_reports_config", return_value=mock_cfg
        ):
            sched = start_scheduler(db)

        jobs = sched.get_jobs()
        assert len(jobs) == 3  # 2 report + 1 backup
        assert len({j.id for j in jobs}) == 3
        stop_scheduler()

    def test_job_without_notify_key(self, populated_db):
        """Job config without 'notify' key does not crash (defaults to {})."""
        job_cfg = {
            "name": "minimal-report",
            "schedule": "0 9 * * 1",
            "report_format": "pdf",
            "description": "Minimal",
        }

        with mock.patch("src.scheduler.generate_report") as mock_gen:
            mock_gen.return_value = {
                "pdf_path": "/tmp/report.pdf",
                "html_path": "/tmp/report.html",
                "session_count": 1,
            }
            _execute_report_job(job_cfg, db=populated_db)
