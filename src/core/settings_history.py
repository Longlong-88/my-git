"""配置版本历史，基于应用数据库存储。

存储完整合并配置的快照，以便每次重载都可追踪，且可通过 Settings API 恢复任意版本。
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime

from src.core.settings_models import RollbackResult, SettingsVersion

logger = logging.getLogger("cost_control.config.history")

_MAX_VERSIONS = 50
_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS settings_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    env         TEXT NOT NULL DEFAULT 'dev',
    config_json TEXT NOT NULL,
    config_hash TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL DEFAULT '',
    comment     TEXT NOT NULL DEFAULT ''
)
"""


class SettingsHistory:
    """Stores and retrieves configuration versions from the database."""

    def __init__(self, db) -> None:
        self._db = db
        self._ensure_table()

    def _ensure_table(self) -> None:
        """Create the settings_history table if it doesn't exist."""
        try:
            self._db.execute(_CREATE_TABLE_SQL)
        except Exception:
            logger.exception("创建 settings_history 表失败")

    # ---- save ---------------------------------------------------------------

    def save(self, config: dict, env: str, comment: str = "", created_by: str = "system") -> int:
        """Persist a config snapshot. Returns the new version id, or -1 on failure."""
        config_json = json.dumps(config, ensure_ascii=False, default=str, sort_keys=True)
        config_hash = hashlib.sha256(config_json.encode()).hexdigest()[:12]
        created_at = datetime.now(UTC).isoformat()

        try:
            self._db.execute(
                """INSERT INTO settings_history (env, config_json, config_hash, created_at, created_by, comment)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (env, config_json, config_hash, created_at, created_by, comment),
            )
            row = self._db.fetch_one("SELECT last_insert_rowid() AS id")
            version_id = int(row["id"]) if row else -1
            logger.info("已保存配置版本 %d（hash=%s, 备注=%r）", version_id, config_hash, comment)
            self._prune(env)
            return version_id
        except Exception:
            logger.exception("保存配置版本失败")
            return -1

    # ---- list ---------------------------------------------------------------

    def list(self, env: str | None = None, limit: int = 20) -> list[SettingsVersion]:
        """Return recent versions, optionally filtered by environment."""
        if env:
            rows = self._db.fetch_all(
                """SELECT id, env, config_json, config_hash, created_at, created_by, comment
                   FROM settings_history WHERE env = ? ORDER BY id DESC LIMIT ?""",
                (env, limit),
            )
        else:
            rows = self._db.fetch_all(
                """SELECT id, env, config_json, config_hash, created_at, created_by, comment
                   FROM settings_history ORDER BY id DESC LIMIT ?""",
                (limit,),
            )
        return [self._row_to_version(r) for r in rows]

    # ---- get ----------------------------------------------------------------

    def get(self, version_id: int) -> SettingsVersion | None:
        """Retrieve a specific version by id."""
        row = self._db.fetch_one(
            """SELECT id, env, config_json, config_hash, created_at, created_by, comment
               FROM settings_history WHERE id = ?""",
            (version_id,),
        )
        if row is None:
            return None
        return self._row_to_version(row)

    # ---- rollback -----------------------------------------------------------

    def rollback(self, version_id: int) -> RollbackResult | None:
        """Load a specific version's config. Caller writes it back to YAML."""
        version = self.get(version_id)
        if version is None:
            return None
        try:
            config = json.loads(version.config_json)
        except json.JSONDecodeError:
            logger.exception("配置版本 %d 已损坏", version_id)
            return None

        return RollbackResult(
            version_id=version_id,
            env=version.env,
            changes=config,
            reverted_from=version.config_hash,
        )

    # ---- helpers ------------------------------------------------------------

    def _prune(self, env: str) -> None:
        """Remove versions beyond _MAX_VERSIONS for *env*."""
        try:
            self._db.execute(
                """DELETE FROM settings_history WHERE env = ? AND id NOT IN (
                       SELECT id FROM settings_history WHERE env = ?
                       ORDER BY id DESC LIMIT ?)""",
                (env, env, _MAX_VERSIONS),
            )
        except Exception:
            logger.debug("清理旧配置版本失败（env=%s）", env)

    @staticmethod
    def _row_to_version(row) -> SettingsVersion:
        return SettingsVersion(
            id=row["id"],
            env=row["env"],
            config_json=row["config_json"],
            config_hash=row["config_hash"],
            created_at=row["created_at"],
            created_by=row["created_by"],
            comment=row["comment"],
        )
