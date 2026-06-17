"""Settings Service 内部数据模型。

这些不是 Pydantic API 模型 — 它们位于 ``src/core/``，与 service 类并列，
用于数据库支持的版本历史。
"""

from __future__ import annotations

from datetime import UTC, datetime


class SettingsVersion:
    """A single configuration snapshot stored in the database."""

    __slots__ = ("id", "env", "config_json", "config_hash", "created_at", "created_by", "comment")

    def __init__(
        self,
        id: int,
        env: str,
        config_json: str,
        config_hash: str = "",
        created_at: str | None = None,
        created_by: str = "",
        comment: str = "",
    ) -> None:
        self.id = id
        self.env = env
        self.config_json = config_json
        self.config_hash = config_hash
        self.created_at = created_at or datetime.now(UTC).isoformat()
        self.created_by = created_by
        self.comment = comment

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "env": self.env,
            "config_hash": self.config_hash,
            "created_at": self.created_at,
            "created_by": self.created_by,
            "comment": self.comment,
        }


class RollbackResult:
    """Outcome of a config rollback operation."""

    def __init__(self, version_id: int, env: str, changes: dict, reverted_from: str = "") -> None:
        self.version_id = version_id
        self.env = env
        self.changes = changes
        self.reverted_from = reverted_from

    def to_dict(self) -> dict:
        return {
            "version_id": self.version_id,
            "env": self.env,
            "changes": self.changes,
            "reverted_from": self.reverted_from,
        }
