"""审计日志工具 — 记录安全敏感操作到 audit_logs 表。"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger("cost_control.audit")


def write_audit_log(
    db: Any,
    *,
    user_id: int | None = None,
    username: str | None = None,
    action: str,
    resource: str | None = None,
    resource_id: str | None = None,
    detail: str | None = None,
    ip_address: str | None = None,
) -> None:
    """写入一条审计日志。

    审计日志写入失败时会记录错误日志但不会中断主流程，
    避免因审计子系统故障导致业务不可用。
    """
    try:
        db.execute(
            """INSERT INTO audit_logs
               (user_id, username, action, resource, resource_id, detail, ip_address, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                username,
                action,
                resource,
                resource_id,
                detail,
                ip_address,
                datetime.now(UTC).isoformat(),
            ),
        )
        db.commit()
    except Exception:
        logger.exception(
            "审计日志写入失败 | action=%s user=%s resource=%s",
            action, username, resource,
        )
