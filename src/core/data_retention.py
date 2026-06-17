"""数据保留策略 — 归档和清理旧数据，超出可配置阈值的数据将被处理。

涉及表：sessions、cost_summaries、token_usage、tool_events、
model_router_log、chat_sessions、chat_messages。

Usage::

    from src.core.data_retention import DataRetentionService

    service = DataRetentionService(db)
    deleted, archived = service.cleanup(retention_days=90)
"""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime, timedelta
from typing import Any

from src.core.database import Database

logger = logging.getLogger("cost_control.data_retention")

# Tables cleaned up in order (children first due to FK constraints)
_RETENTION_TABLES: list[tuple[str, str]] = [
    ("token_usage", "created_at"),
    ("tool_events", "timestamp"),
    ("cost_summaries", "created_at"),
    ("model_router_log", "routed_at"),
    ("chat_messages", "created_at"),
    ("chat_sessions", "updated_at"),
    ("sessions", "started_at"),
]


class DataRetentionService:
    """Service for data archival and cleanup based on retention policy."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def cleanup(
        self,
        retention_days: int = 90,
        archive: bool = False,
        archive_dir: str = "data/archive",
        dry_run: bool = False,
    ) -> dict:
        """Delete rows older than *retention_days* from tracked tables.

        Args:
            retention_days: Delete rows older than this many days.
            archive: If True, write deleted rows to JSON files before deleting.
            archive_dir: Directory for archive files.
            dry_run: If True, count rows but don't delete.

        Returns:
            Dict with deleted_count, archived_count, and per-table breakdown.
        """
        cutoff = (datetime.now(UTC) - timedelta(days=retention_days)).isoformat()
        result: dict[str, Any] = {"deleted_count": 0, "archived_count": 0, "tables": {}}

        for table, date_col in _RETENTION_TABLES:
            # Count affected rows
            count_row = self._db.fetch_one(
                f"SELECT COUNT(*) as cnt FROM {table} WHERE {date_col} < ?",
                (cutoff,),
            )
            count = count_row["cnt"] if count_row else 0
            if count == 0:
                result["tables"][table] = {"deleted": 0, "archived": 0}
                continue

            # Archive if requested
            archived = 0
            if archive and not dry_run:
                archived = self._archive_table(table, date_col, cutoff, archive_dir)

            # Delete
            if not dry_run:
                self._db.execute(
                    f"DELETE FROM {table} WHERE {date_col} < ?", (cutoff,),
                )
                logger.info("从 %s 清理了 %d 行（早于 %s）", table, count, cutoff)

            result["deleted_count"] += count
            result["archived_count"] += archived
            result["tables"][table] = {"deleted": count, "archived": archived}

        return result

    def _archive_table(
        self, table: str, date_col: str, cutoff: str, archive_dir: str,
    ) -> int:
        """Export rows to a JSON file and return the count."""
        rows = self._db.fetch_all(
            f"SELECT * FROM {table} WHERE {date_col} < ?", (cutoff,),
        )
        if not rows:
            return 0

        os.makedirs(archive_dir, exist_ok=True)
        filename = f"{table}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.json"
        filepath = os.path.join(archive_dir, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump([dict(r) for r in rows], f, ensure_ascii=False, default=str)

        logger.info("从 %s 归档了 %d 行 -> %s", table, len(rows), filepath)
        return len(rows)

    def get_retention_stats(self, retention_days: int = 90) -> dict:
        """Return a preview of what would be deleted (dry run)."""
        return self.cleanup(retention_days=retention_days, dry_run=True)
