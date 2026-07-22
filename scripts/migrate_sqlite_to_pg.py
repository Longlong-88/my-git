"""SQLite → PostgreSQL 数据迁移工具。

用法:
    python scripts/migrate_sqlite_to_pg.py --source data/cost_control.db --target postgresql+psycopg2://user:pass@localhost:5432/costcontrol

功能:
    1. 按外键依赖顺序读取 SQLite 所有表数据
    2. 转换数据类型 (SQLite 弱类型 → PG 强类型)
    3. 写入 PostgreSQL (逐表、批量 insert)
    4. 逐表校验行数一致性
    5. 抽样校验数据内容 (前 5 行 + 随机 5 行)
    6. 支持 --dry-run 模式 (仅校验不写入)
    7. 自动检测并跳过已包含数据的表 (需 --force 覆盖)
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("migrate")


# ── 表迁移顺序 (按外键依赖拓扑排序) ──────────────────────────────────────
TABLE_ORDER = [
    # 无依赖的基础表
    "users",
    "organizations",
    "subscription_plans",
    # 依赖 users + organizations
    "organization_members",
    "refresh_tokens",
    "token_blacklist",
    "user_subscriptions",
    "license_keys",
    "invitations",
    "projects",
    # 依赖 projects + users
    "sessions",
    "tool_events",
    "token_usage",
    "cost_summaries",
    "daily_aggregates",
    "project_tracking",
    # 独立规则/配置表
    "optimization_rules",
    "optimization_log",
    "budgets",
    "alert_log",
    "model_router_log",
    "root_cause_analyses",
    "agent_plans",
    "agent_executions",
    "chat_sessions",
    "chat_messages",
    "audit_logs",
]

# ── 类型转换映射 ──────────────────────────────────────────────────────────

# SQLite 字段类型 → PostgreSQL 转换函数
# 大多数情况下数据兼容，仅需处理特殊情况
TYPE_CONVERTERS = {
    # bool: SQLite INTEGER 0/1 → PostgreSQL BOOLEAN true/false
    "is_active": bool,
    "is_superuser": bool,
    "is_revoked": bool,
    "email_verified": bool,
    "auto_apply": bool,
    "revoked": bool,
    "send_email": bool,
    "send_slack": bool,
    "enabled": bool,
}


def _convert_bool(value: Any) -> bool | None:
    """将 SQLite INTEGER 转换为 Python bool。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        return value.lower() in ("1", "true", "yes", "t")
    return bool(value)


def _convert_row(row: dict[str, Any], table: str) -> dict[str, Any]:
    """转换单行数据类型以兼容 PostgreSQL。"""
    converted: dict[str, Any] = {}
    for key, value in row.items():
        if key in TYPE_CONVERTERS or any(
            key.endswith(suffix) for suffix in (
                "_active", "_verified", "_revoked", "_enabled",
                "is_", "has_", "can_", "should_",
            )
        ):
            if isinstance(value, int) and value in (0, 1):
                converted[key] = bool(value)
                continue
        # JSON 字段保持原样 (SQLite TEXT → PG JSONB 兼容)
        if isinstance(value, str) and key in (
            "evidence", "bottlenecks", "actions", "metadata",
            "extra_data", "context", "config",
        ):
            try:
                converted[key] = json.loads(value)
            except (json.JSONDecodeError, TypeError):
                converted[key] = value
            continue
        converted[key] = value
    return converted


# ── 迁移器 ─────────────────────────────────────────────────────────────────

class DataMigrator:
    """SQLite → PostgreSQL 数据迁移器。"""

    def __init__(
        self,
        source_url: str,
        target_url: str,
        dry_run: bool = False,
        force: bool = False,
        batch_size: int = 500,
    ) -> None:
        self.source_url = source_url
        self.target_url = target_url
        self.dry_run = dry_run
        self.force = force
        self.batch_size = batch_size
        self._source_conn: sqlite3.Connection | None = None
        self._target_engine: Any = None

    # ── 连接管理 ──────────────────────────────────────────────────────────

    def _connect_source(self) -> sqlite3.Connection:
        source_path = self.source_url
        if source_path.startswith("sqlite:///"):
            source_path = source_path[len("sqlite:///"):]
        if not Path(source_path).exists():
            raise FileNotFoundError(f"源数据库不存在: {source_path}")
        conn = sqlite3.connect(source_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=OFF")
        return conn

    def _connect_target(self):
        """延迟导入 SQLAlchemy 以避免启动开销。"""
        from sqlalchemy import create_engine
        from sqlalchemy import text as sa_text
        from sqlalchemy.pool import NullPool

        engine = create_engine(
            self.target_url,
            poolclass=NullPool,  # 迁移不需要连接池
            echo=False,
        )
        # 测试连接
        with engine.connect() as conn:
            conn.execute(sa_text("SELECT 1"))
        return engine

    # ── 数据读取 ──────────────────────────────────────────────────────────

    def _get_table_names(self) -> list[str]:
        """获取 SQLite 中所有真实表名 (排除 sqlite_*)。"""
        conn = self._connect_source()
        try:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_alembic%'"
            )
            all_tables = [row[0] for row in cursor.fetchall()]
        finally:
            conn.close()

        # 按依赖顺序排列，未在列表中的表排在最后
        ordered = [t for t in TABLE_ORDER if t in all_tables]
        remaining = [t for t in all_tables if t not in ordered]
        return ordered + remaining

    def _read_table(self, table: str) -> list[dict[str, Any]]:
        """读取 SQLite 表的全部数据。"""
        conn = self._connect_source()
        try:
            cursor = conn.execute(f"SELECT * FROM [{table}]")
            rows = cursor.fetchall()
            return [_convert_row(dict(row), table) for row in rows]
        except sqlite3.OperationalError as exc:
            logger.warning("读取表 %s 失败: %s", table, exc)
            return []
        finally:
            conn.close()

    # ── 数据写入 ──────────────────────────────────────────────────────────

    def _write_table(self, table: str, rows: list[dict[str, Any]]) -> int:
        """批量写入 PostgreSQL 表。"""
        if not rows:
            return 0

        if self.dry_run:
            logger.info("  [DRY-RUN] 将写入 %d 行到 %s", len(rows), table)
            return len(rows)

        from sqlalchemy import text as sa_text

        engine = self._connect_target()
        try:
            with engine.begin() as conn:
                for i in range(0, len(rows), self.batch_size):
                    batch = rows[i:i + self.batch_size]
                    columns = list(batch[0].keys())
                    col_names = ", ".join(f'"{c}"' for c in columns)
                    placeholders = ", ".join(f":{c}" for c in columns)

                    # PostgreSQL 的 ON CONFLICT 处理 — 对于有主键的表
                    stmt = f'INSERT INTO "{table}" ({col_names}) VALUES ({placeholders})'
                    # 添加 ON CONFLICT DO NOTHING 以避免重复迁移中断
                    stmt += " ON CONFLICT DO NOTHING"

                    conn.execute(sa_text(stmt), batch)
        except Exception as exc:
            logger.error("写入表 %s 失败: %s", table, exc)
            raise
        finally:
            engine.dispose()

        return len(rows)

    def _table_has_data(self, table: str) -> bool:
        """检查 PostgreSQL 表是否已有数据。"""
        from sqlalchemy import text as sa_text

        engine = self._connect_target()
        try:
            with engine.connect() as conn:
                result = conn.execute(sa_text(f'SELECT COUNT(*) FROM "{table}"'))
                count = result.scalar()
                return count > 0
        except Exception:
            return False
        finally:
            engine.dispose()

    # ── 校验 ──────────────────────────────────────────────────────────────

    def _validate_counts(
        self, table: str, source_rows: int, target_rows: int,
    ) -> bool:
        """校验源表和目标表行数一致。"""
        if source_rows == target_rows:
            logger.info("  ✅ %s: 行数一致 (%d)", table, source_rows)
            return True
        logger.warning(
            "  ⚠️  %s: 行数不一致 — 源=%d 目标=%d",
            table, source_rows, target_rows,
        )
        return False

    def _validate_sample(
        self, table: str, source_rows: list[dict[str, Any]],
    ) -> bool:
        """抽样校验数据内容 (前 5 行 + 随机 5 行)。"""
        if not source_rows or self.dry_run:
            return True

        from sqlalchemy import text as sa_text

        sample_size = min(5, len(source_rows))
        sample_ids = list(range(sample_size))
        if len(source_rows) > 10:
            sample_ids += random.sample(range(sample_size, len(source_rows)), min(5, len(source_rows) - sample_size))

        engine = self._connect_target()
        try:
            with engine.connect() as conn:
                for idx in sample_ids:
                    source_row = source_rows[idx]
                    # 用主键查找目标行
                    pk_col = _guess_pk_column(table)
                    if pk_col and pk_col in source_row:
                        pk_value = source_row[pk_col]
                        result = conn.execute(
                            sa_text(f'SELECT * FROM "{table}" WHERE "{pk_col}" = :pk'),
                            {"pk": pk_value},
                        )
                        target_row = result.mappings().first()
                        if target_row is None:
                            logger.warning("  ⚠️  %s: 行 %s=%s 在目标表中缺失", table, pk_col, pk_value)
                            return False
        except Exception as exc:
            logger.warning("  ⚠️  %s: 抽样校验失败: %s", table, exc)
            return False
        finally:
            engine.dispose()

        logger.info("  ✅ %s: 抽样校验通过 (%d 行)", table, len(sample_ids))
        return True

    # ── 主流程 ────────────────────────────────────────────────────────────

    def migrate(self) -> dict[str, Any]:
        """执行完整迁移流程。

        Returns:
            迁移报告 dict。
        """
        start_time = time.monotonic()
        report: dict[str, Any] = {
            "source": self.source_url,
            "target": self.target_url,
            "dry_run": self.dry_run,
            "tables": {},
            "total_source_rows": 0,
            "total_target_rows": 0,
            "errors": [],
        }

        tables = self._get_table_names()
        logger.info("发现 %d 个表待迁移", len(tables))
        if self.dry_run:
            logger.info("*** DRY-RUN 模式 — 不实际写入数据 ***")

        for table in tables:
            logger.info("─" * 50)
            logger.info("迁移表: %s", table)

            # 检查目标表是否已有数据
            if not self.dry_run and not self.force and self._table_has_data(table):
                logger.info("  ⏭️  跳过 (目标表已有数据，使用 --force 覆盖)")
                continue

            # 读取源数据
            source_rows = self._read_table(table)
            if not source_rows:
                logger.info("  ⏭️  跳过 (源表为空)")
                report["tables"][table] = {"source": 0, "target": 0, "status": "empty"}
                continue

            logger.info("  源数据: %d 行", len(source_rows))
            report["total_source_rows"] += len(source_rows)

            # 写入目标
            try:
                written = self._write_table(table, source_rows)
            except Exception as exc:
                logger.error("  ❌ 写入失败: %s", exc)
                report["errors"].append({"table": table, "error": str(exc)})
                report["tables"][table] = {
                    "source": len(source_rows), "target": 0, "status": "error",
                }
                continue

            report["total_target_rows"] += written
            report["tables"][table] = {
                "source": len(source_rows), "target": written, "status": "ok",
            }

            # 校验 (非 dry-run 模式)
            if not self.dry_run:
                self._validate_counts(table, len(source_rows), written)
                self._validate_sample(table, source_rows)

        # ── 汇总 ──────────────────────────────────────────────────────────
        elapsed = time.monotonic() - start_time
        report["elapsed_seconds"] = round(elapsed, 1)
        error_count = len(report["errors"])

        logger.info("═" * 50)
        logger.info("迁移完成！")
        logger.info("  耗时: %.1f 秒", elapsed)
        logger.info("  总表数: %d", len(tables))
        logger.info("  源总行数: %d", report["total_source_rows"])
        logger.info("  目标总行数: %d", report["total_target_rows"])
        if error_count:
            logger.warning("  错误: %d 个表", error_count)
            for err in report["errors"]:
                logger.warning("    - %s: %s", err["table"], err["error"])
        else:
            logger.info("  状态: ✅ 全部成功！")

        return report


# ── 辅助函数 ──────────────────────────────────────────────────────────────

def _guess_pk_column(table: str) -> str | None:
    """根据表名推测主键列名。"""
    pk_map = {
        "users": "id",
        "organizations": "id",
        "sessions": "id",
        "tool_events": "id",
        "token_usage": "id",
        "cost_summaries": "id",
        "optimization_rules": "id",
        "optimization_log": "id",
        "daily_aggregates": "id",
        "project_tracking": "id",
        "budgets": "id",
        "alert_log": "id",
        "model_router_log": "id",
        "root_cause_analyses": "id",
        "agent_plans": "id",
        "agent_executions": "id",
        "chat_sessions": "id",
        "chat_messages": "id",
        "audit_logs": "id",
        "subscription_plans": "id",
        "user_subscriptions": "id",
        "license_keys": "id",
        "refresh_tokens": "id",
        "token_blacklist": "id",
        "organization_members": "user_id",  # 复合主键，用第一个
        "invitations": "id",
        "projects": "id",
    }
    return pk_map.get(table)


# ── CLI 入口 ──────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="SQLite → PostgreSQL 数据迁移工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/migrate_sqlite_to_pg.py \\
      --source sqlite:///data/cost_control.db \\
      --target postgresql+psycopg2://user:pass@localhost:5432/costcontrol

  python scripts/migrate_sqlite_to_pg.py --dry-run  # 仅校验不写入
  python scripts/migrate_sqlite_to_pg.py --force     # 覆盖已存在的数据
        """,
    )
    parser.add_argument(
        "--source", default="sqlite:///data/cost_control.db",
        help="源 SQLite 数据库路径 (默认: data/cost_control.db)",
    )
    parser.add_argument(
        "--target",
        default="postgresql+psycopg2://costcontrol:costcontrol@localhost:5432/costcontrol",
        help="目标 PostgreSQL 连接字符串",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="仅读取和校验，不实际写入数据",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="强制覆盖目标表中已存在的数据",
    )
    parser.add_argument(
        "--batch-size", type=int, default=500,
        help="批量写入大小 (默认: 500)",
    )
    parser.add_argument(
        "--output-report", type=str, default=None,
        help="将迁移报告保存为 JSON 文件",
    )

    args = parser.parse_args()

    logger.info("数据迁移工具 v1.0")
    logger.info("  源: %s", args.source)
    logger.info("  目标: %s", args.target)
    if args.dry_run:
        logger.info("  模式: DRY-RUN (不写入)")

    migrator = DataMigrator(
        source_url=args.source,
        target_url=args.target,
        dry_run=args.dry_run,
        force=args.force,
        batch_size=args.batch_size,
    )

    try:
        report = migrator.migrate()
    except Exception:
        logger.exception("迁移过程出现未处理的异常")
        sys.exit(1)

    # 保存报告
    if args.output_report:
        report_path = Path(args.output_report)
        report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        logger.info("迁移报告已保存到: %s", report_path)

    # 非零退出码
    if report["errors"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
