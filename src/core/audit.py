"""审计日志工具 — 记录安全敏感操作到 audit_logs 表。"""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime
from typing import Any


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
    """写入一条审计日志。失败时静默忽略（不影响主流程）。"""
    with contextlib.suppress(Exception):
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
