#!/usr/bin/env python3
"""数据保留策略 — 归档和清理过期数据。

用法:
    python scripts/data_retention.py                          # 预览（dry-run）
    python scripts/data_retention.py --execute                # 执行清理
    python scripts/data_retention.py --retain-sessions 90     # 保留90天会话
    python scripts/data_retention.py --retain-audit 365       # 保留365天审计日志
    python scripts/data_retention.py --retain-alerts 180      # 保留180天告警记录

策略:
    - sessions: 默认保留 90 天。超期的会话及关联数据（cost_summaries,
      tool_events, token_usage）一并清理。
    - audit_logs: 默认保留 365 天。
    - alert_log: 默认保留 180 天。
    - 所有清理日志记录到 data/retention.log
"""

import argparse
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def setup_logging(root: Path) -> logging.Logger:
    log_dir = root / "data"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "retention.log"

    logger = logging.getLogger("data_retention")
    logger.setLevel(logging.INFO)
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(fh)
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    logger.addHandler(ch)
    return logger


def run_retention(
    db,
    logger: logging.Logger,
    *,
    retain_sessions: int = 90,
    retain_audit: int = 365,
    retain_alerts: int = 180,
    dry_run: bool = True,
) -> dict:
    """Execute data retention cleanup."""
    now = datetime.now(timezone.utc)
    cutoff_sessions = (now - timedelta(days=retain_sessions)).isoformat()
    cutoff_audit = (now - timedelta(days=retain_audit)).isoformat()
    cutoff_alerts = (now - timedelta(days=retain_alerts)).isoformat()

    stats: dict[str, int] = {}
    prefix = "[DRY-RUN] " if dry_run else ""

    # ── 清理超期会话 ──────────────────────────────────────────────────
    old_sessions = db.fetch_all(
        "SELECT id FROM sessions WHERE ended_at IS NOT NULL AND ended_at < ?",
        (cutoff_sessions,),
    )
    session_ids = [s["id"] for s in old_sessions]

    if session_ids:
        placeholders = ",".join(["?"] * len(session_ids))
        params = tuple(session_ids)

        stats["tool_events"] = db.execute(
            f"DELETE FROM tool_events WHERE session_id IN ({placeholders})",
            params,
        ).rowcount
        stats["token_usage"] = db.execute(
            f"DELETE FROM token_usage WHERE session_id IN ({placeholders})",
            params,
        ).rowcount
        stats["cost_summaries"] = db.execute(
            f"DELETE FROM cost_summaries WHERE session_id IN ({placeholders})",
            params,
        ).rowcount
        stats["sessions"] = db.execute(
            f"DELETE FROM sessions WHERE id IN ({placeholders})", params,
        ).rowcount

        logger.info(
            "%s清理了 %d 个会话 (%d tool_events, %d token_usage, %d cost_summaries)",
            prefix, stats["sessions"],
            stats.get("tool_events", 0),
            stats.get("token_usage", 0),
            stats.get("cost_summaries", 0),
        )

    # ── 清理过期审计日志 ─────────────────────────────────────────────
    audit_deleted = db.execute(
        "DELETE FROM audit_logs WHERE created_at < ?", (cutoff_audit,),
    ).rowcount
    if audit_deleted:
        stats["audit_logs"] = audit_deleted
        logger.info("%s清理了 %d 条审计日志 (超过 %d 天)", prefix, audit_deleted, retain_audit)

    # ── 清理过期告警记录 ─────────────────────────────────────────────
    alert_deleted = db.execute(
        "DELETE FROM alert_log WHERE triggered_at < ?", (cutoff_alerts,),
    ).rowcount
    if alert_deleted:
        stats["alert_log"] = alert_deleted
        logger.info("%s清理了 %d 条告警记录 (超过 %d 天)", prefix, alert_deleted, retain_alerts)

    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Cost Control 数据保留策略")
    parser.add_argument("--execute", action="store_true", help="实际执行清理（默认 dry-run）")
    parser.add_argument("--retain-sessions", type=int, default=90, help="会话保留天数（默认 90）")
    parser.add_argument("--retain-audit", type=int, default=365, help="审计日志保留天数（默认 365）")
    parser.add_argument("--retain-alerts", type=int, default=180, help="告警保留天数（默认 180）")
    parser.add_argument("--db-path", default="", help="数据库路径（默认 data/cost_control.db）")
    args = parser.parse_args()

    root = get_project_root()
    logger = setup_logging(root)

    db_path = args.db_path or str(root / "data" / "cost_control.db")
    if not os.path.exists(db_path):
        logger.error("数据库不存在: %s", db_path)
        sys.exit(1)

    from src.core.database import Database
    db = Database(db_path=db_path)
    db.initialize()

    mode = "DRY-RUN (预览)" if not args.execute else "EXECUTE (执行)"
    logger.info(
        "数据保留策略 %s — sessions:%dd audit:%dd alerts:%dd",
        mode, args.retain_sessions, args.retain_audit, args.retain_alerts,
    )

    stats = run_retention(
        db, logger,
        retain_sessions=args.retain_sessions,
        retain_audit=args.retain_audit,
        retain_alerts=args.retain_alerts,
        dry_run=not args.execute,
    )

    total = sum(stats.values())
    logger.info("完成: 共 %d 条记录%s", total, " (dry-run, 未实际删除)" if not args.execute else "")

    if not args.execute:
        print("\n使用 --execute 参数执行实际清理。")


if __name__ == "__main__":
    main()
