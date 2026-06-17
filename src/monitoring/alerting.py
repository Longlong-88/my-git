"""通知分发：控制台、Slack Webhook、邮件和每日突增检测。"""

import json
import logging
import os
import smtplib
import urllib.request
from datetime import UTC, datetime, timedelta
from email.mime.text import MIMEText

from src.analysis.settings_loader import get_budgets_config, get_notifications_config
from src.core.database import Database

logger = logging.getLogger("cost_control.monitoring")


def dispatch_budget_alert(db: Database, budget_name: str, alert_level: str,
                          spend_rmb: float, limit_rmb: float,
                          spend_pct: float) -> dict:
    budget = db.get_budget_by_name(budget_name)
    budget_id = budget["id"] if budget else None

    # Cooldown check
    config = get_budgets_config()
    cooldown = config.get("alert_cooldown_minutes", 60)
    if budget_id and not _should_alert(db, budget_id, alert_level, cooldown):
        return {"dispatched": False, "reason": "cooldown"}

    notif_config = get_notifications_config()
    channels_used = []
    title = f"[{alert_level.upper()}] Budget Alert: {budget_name}"
    limit_str = f"¥{limit_rmb:.2f}" if limit_rmb > 0 else "unlimited"
    message = (
        f"Budget **{budget_name}** is at **{spend_pct:.1f}%** of monthly limit.\n"
        f"Current spend: ¥{spend_rmb:.4f} / {limit_str}\n"
        f"Triggered at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )

    # Console
    console_cfg = notif_config.get("console", {})
    if console_cfg.get("enabled", True) and _level_meets(alert_level, console_cfg.get("min_level", "warning")):
        send_console_alert(title, message)
        channels_used.append("console")

    # Slack
    slack_cfg = notif_config.get("slack", {})
    if slack_cfg.get("enabled", False) and _level_meets(alert_level, slack_cfg.get("min_level", "critical")):
        webhook_url = os.environ.get(slack_cfg.get("webhook_url_env", "SLACK_WEBHOOK_URL"), "")
        if webhook_url:
            color = "danger" if alert_level == "critical" else "warning"
            if send_slack_webhook(webhook_url, title, message, color,
                                  slack_cfg.get("bot_name", "Cost Control Bot"),
                                  slack_cfg.get("channel", "#cost-alerts")):
                channels_used.append("slack")

    # Email
    email_cfg = notif_config.get("email", {})
    if (
        email_cfg.get("enabled", False)
        and _level_meets(alert_level, email_cfg.get("min_level", "critical"))
        and send_email_alert(email_cfg, title, message)
    ):
        channels_used.append("email")

    # Record in alert_log
    db.insert_alert_log({
        "budget_id": budget_id,
        "budget_name": budget_name,
        "alert_level": alert_level,
        "alert_title": title,
        "alert_message": message,
        "channels_used": ",".join(channels_used) if channels_used else "none",
        "current_spend": spend_rmb,
        "monthly_limit": limit_rmb,
        "spend_pct": spend_pct,
    })

    # Update budget's last alerted
    if budget_id:
        db.execute(
            "UPDATE budgets SET last_alerted_at = CURRENT_TIMESTAMP, "
            "last_alert_level = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (alert_level, budget_id),
        )

    return {"dispatched": True, "channels": channels_used}


def send_console_alert(title: str, message: str) -> None:
    logger.warning("%s\n%s", title, message)


def send_slack_webhook(webhook_url: str, title: str, message: str,
                       color: str = "warning", bot_name: str = "Cost Control Bot",
                       channel: str = "#cost-alerts") -> bool:
    from src.utils.input_validator import validate_url

    try:
        validate_url(webhook_url, allowed_hosts=["hooks.slack.com"])  # type: ignore[arg-type]
    except ValueError as e:
        logger.error("Slack Webhook SSRF 检查失败：%s", e)
        return False
    try:
        payload = json.dumps({
            "channel": channel,
            "username": bot_name,
            "attachments": [{
                "fallback": title,
                "title": title,
                "text": message,
                "color": color,
            }],
        }).encode("utf-8")
        req = urllib.request.Request(
            webhook_url, data=payload,
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=10)
        return True
    except Exception:
        logger.exception("发送 Slack Webhook 失败")
        return False


def send_email_alert(smtp_config: dict, title: str, message: str) -> bool:
    try:
        username = os.environ.get(smtp_config.get("username_env", ""), "")
        password = os.environ.get(smtp_config.get("password_env", ""), "")
        if not username or not password:
            return False

        msg = MIMEText(message.replace("**", ""), "plain", "utf-8")
        msg["Subject"] = title
        msg["From"] = smtp_config.get("from_addr", "cost-alerts@example.com")
        msg["To"] = smtp_config.get("to_addrs", "admin@example.com")

        host = smtp_config.get("smtp_host", "smtp.example.com")
        port = int(smtp_config.get("smtp_port", 587))

        if smtp_config.get("smtp_use_tls", True):
            server = smtplib.SMTP(host, port, timeout=15)
            server.starttls()
        else:
            server = smtplib.SMTP_SSL(host, port, timeout=15)

        server.login(username, password)
        server.send_message(msg)
        server.quit()
        return True
    except Exception:
        logger.exception("发送邮件告警失败")
        return False


def check_daily_spike(db: Database, threshold_multiplier: float | None = None) -> list[dict]:
    config = get_notifications_config()
    spike_cfg = config.get("daily_spike", {})
    if not spike_cfg.get("enabled", True):
        return []

    if threshold_multiplier is None:
        threshold_multiplier = spike_cfg.get("threshold_multiplier", 3.0)
    lookback_days = int(spike_cfg.get("lookback_days", 7))

    today = datetime.now().strftime("%Y-%m-%d")
    today_row = db.fetch_one(
        "SELECT COALESCE(SUM(total_cost_rmb), 0) as cost FROM cost_summaries "
        "WHERE DATE(created_at) = ?", (today,)
    )
    today_cost = today_row["cost"] if today_row else 0.0

    past_start = (datetime.now() - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    past_row = db.fetch_one(
        "SELECT COALESCE(AVG(daily), 0) as avg_cost FROM ("
        "SELECT COALESCE(SUM(total_cost_rmb), 0) as daily "
        "FROM cost_summaries "
        "WHERE DATE(created_at) BETWEEN ? AND DATE(?, '-1 day') "
        "GROUP BY DATE(created_at)"
        ")", (past_start, today)
    )
    avg_daily = past_row["avg_cost"] if past_row else 0.0

    if avg_daily <= 0 or today_cost <= avg_daily * threshold_multiplier:
        return []

    return [{
        "budget_name": "global",
        "today_cost": today_cost,
        "avg_daily_cost": avg_daily,
        "spike_ratio": round(today_cost / avg_daily, 2),
    }]


def _should_alert(db: Database, budget_id: int, alert_level: str,
                  cooldown_minutes: int = 60) -> bool:
    if cooldown_minutes <= 0:
        return True
    last = db.get_last_alert_for_budget(budget_id, alert_level)
    if not last:
        return True
    try:
        last_time = datetime.strptime(last["triggered_at"], "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        last_time = datetime.strptime(last["triggered_at"][:19], "%Y-%m-%d %H:%M:%S")
    # SQLite CURRENT_TIMESTAMP is UTC; use UTC for consistent comparison
    return (datetime.now(UTC).replace(tzinfo=None) - last_time).total_seconds() > cooldown_minutes * 60


def _level_meets(alert_level: str, min_level: str) -> bool:
    order = {"warning": 1, "critical": 2, "daily_spike": 2}
    return order.get(alert_level, 0) >= order.get(min_level, 0)
