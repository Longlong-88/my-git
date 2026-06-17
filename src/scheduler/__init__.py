"""定时报告生成、数据库备份和通知分发。

使用 APScheduler 按 cron 计划运行报告任务，复用现有的报告生成器和通知渠道（Slack、Email）。
"""

import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from src.analysis.settings_loader import (
    get_notifications_config,
    get_scheduled_reports_config,
)
from src.core.database import Database, get_db
from src.monitoring.alerting import send_email_alert, send_slack_webhook
from src.report.report_generator import generate_report

logger = logging.getLogger("cost_control.scheduler")

_scheduler: BackgroundScheduler | None = None


def _execute_report_job(job_config: dict, db: Database | None = None) -> None:
    """Execute a single scheduled report job: generate report, notify.

    Args:
        job_config: Job definition dict from settings.yaml (name, schedule, notify, etc.).
        db: Database instance (auto-detected if None).
    """
    try:
        if db is None:
            db = get_db()

        name = job_config["name"]
        fmt = job_config.get("report_format", "pdf")
        desc = job_config.get("description", name)

        logger.info("定时报告 '%s' 开始（%s）...", name, desc)
        result = generate_report(db, format=fmt)

        pdf_path = result.get("pdf_path")
        html_path = result.get("html_path", "N/A")
        session_count = result.get("session_count", 0)

        logger.info(
            "报告 '%s' 已完成 -- %d 个会话, PDF: %s",
            name, session_count, pdf_path or "N/A",
        )

        notify_cfg = job_config.get("notify", {})
        notif_config = get_notifications_config()
        title = f"[Scheduled Report] {desc}"
        message = (
            f"*{desc}*\n"
            f"Sessions: {session_count}\n"
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"HTML: {html_path}\n"
            f"PDF: {pdf_path or 'N/A'}"
        )

        if notify_cfg.get("slack"):
            slack_cfg = notif_config.get("slack", {})
            webhook_url = os.environ.get(
                slack_cfg.get("webhook_url_env", "SLACK_WEBHOOK_URL"), ""
            )
            if webhook_url:
                send_slack_webhook(
                    webhook_url, title, message,
                    bot_name=slack_cfg.get("bot_name", "Cost Control Bot"),
                    channel=slack_cfg.get("channel", "#cost-alerts"),
                )

        if notify_cfg.get("email"):
            email_cfg = dict(notif_config.get("email", {}))
            if notify_cfg.get("email_to"):
                email_cfg["to_addrs"] = notify_cfg["email_to"]
            send_email_alert(email_cfg, title, message)

    except Exception:
        logger.exception("定时报告任务 '%s' 失败", job_config.get("name", "?"))


def _run_backup(db: Database | None = None) -> None:
    """Execute database backup via the backup script."""
    try:
        root = Path(__file__).resolve().parent.parent.parent
        script = root / "scripts" / "backup_db.py"
        if not script.exists():
            logger.warning("备份脚本未找到：%s", script)
            return

        retain_days = os.environ.get("BACKUP_RETAIN_DAYS", "7")
        result = subprocess.run(
            [sys.executable, str(script), "--retain", retain_days],
            capture_output=True, text=True, timeout=300, cwd=str(root),
        )
        if result.returncode == 0:
            last_line = result.stdout.strip().split("\n")[-1] if result.stdout.strip() else "done"
            logger.info("数据库备份完成：%s", last_line)
        else:
            logger.error("数据库备份失败：%s", result.stderr.strip())
    except Exception:
        logger.exception("数据库备份任务失败")


def start_scheduler(db: Database | None = None) -> BackgroundScheduler | None:
    """Start the background scheduler with all configured report jobs.

    Always registers a daily database backup job at 03:00 UTC unless
    backup_enabled is explicitly set to false.

    Args:
        db: Optional Database instance (auto-detected if None).

    Returns:
        The started BackgroundScheduler instance, or None if fully disabled.
    """
    global _scheduler

    config = get_scheduled_reports_config()
    report_enabled = config.get("enabled")
    backup_enabled = config.get("backup_enabled", True)
    jobs: list[dict] = config.get("jobs", [])

    has_jobs = bool(jobs) or backup_enabled
    if not has_jobs:
        logger.info("定时报告：未配置任务且备份已禁用，跳过。")
        return None

    _scheduler = BackgroundScheduler(daemon=True)

    # ── 数据库自动备份 (每日 03:00 UTC) ──────────────────────────────
    if backup_enabled:
        _scheduler.add_job(
            _run_backup,
            trigger=CronTrigger(hour=3, minute=0),
            args=[db],
            id="db_backup_daily",
            name="DB Backup (daily)",
            replace_existing=True,
        )
        logger.info("已注册：数据库备份 -- 每日 UTC 03:00（保留=%s天）",
                    os.environ.get("BACKUP_RETAIN_DAYS", "7"))

    if report_enabled:
        for job_cfg in jobs:
            cron_expr = job_cfg["schedule"]
            job_name = job_cfg["name"]
            _scheduler.add_job(
                _execute_report_job,
                trigger=CronTrigger.from_crontab(cron_expr),
                args=[job_cfg, db],
                id=job_name,
                name=job_name,
                replace_existing=True,
            )
            logger.info("已注册：'%s'，cron '%s'", job_name, cron_expr)

    _scheduler.start()
    total = len(jobs) + (1 if backup_enabled else 0)
    logger.info("调度器已启动，共 %d 个任务。", total)
    return _scheduler


def stop_scheduler() -> None:
    """Gracefully shut down the background scheduler."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("调度器已停止。")
    _scheduler = None


def get_scheduler_status() -> dict:
    """Return current scheduler status and next-run times."""
    global _scheduler

    if not _scheduler:
        return {"running": False, "jobs": []}

    config = get_scheduled_reports_config()
    if not config.get("enabled"):
        return {"running": False, "enabled": False, "jobs": []}

    jobs_info = []
    for job in _scheduler.get_jobs():
        jobs_info.append({
            "id": job.id,
            "name": job.name,
            "next_run": str(job.next_run_time) if job.next_run_time else None,
        })

    return {
        "running": _scheduler.running,
        "enabled": config.get("enabled", False),
        "job_count": len(jobs_info),
        "jobs": jobs_info,
    }
