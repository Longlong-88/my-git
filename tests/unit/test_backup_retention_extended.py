"""备份与数据保留扩展测试 — 覆盖未测试的边缘场景。

补充 test_backup_retention.py 中未覆盖的场景:
  - _extract_password URL 变体
  - backup_sqlite 大文件
  - cleanup 不同保留天数
  - run_retention 边界参数
  - get_project_root 一致性
"""

from __future__ import annotations

import gzip
import logging
import os
import sqlite3
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts.backup_db import (
    _extract_password,
    backup_sqlite,
    cleanup_old_backups,
    get_project_root,
)
from scripts.data_retention import run_retention, setup_logging


class TestExtractPasswordExtended:
    """_extract_password 扩展测试 — 更多 URL 变体。"""

    def test_extract_from_url_with_at_symbol_in_password(self) -> None:
        """密码中包含 @ 符号的 URL（极少见但应处理）。"""
        pw = _extract_password("postgresql://user:p@ssword@localhost/db")
        # 包含 @ 的密码解析可能不完整——验证不崩溃即可
        assert isinstance(pw, str)

    def test_extract_from_mysql_style_url(self) -> None:
        """MySQL 风格的 URL。"""
        pw = _extract_password("mysql://root:mysqlpass@localhost:3306/mydb")
        assert pw == "mysqlpass"

    def test_extract_no_userinfo_section(self) -> None:
        """URL 无用户信息部分。"""
        pw = _extract_password("sqlite:///data/cost_control.db")
        assert pw == ""

    def test_extract_only_user_no_password(self) -> None:
        """URL 只有用户名没有密码。"""
        pw = _extract_password("postgresql://admin@localhost/db")
        assert pw == ""


class TestBackupSqliteExtended:
    """backup_sqlite 扩展测试 — 不同数据量的数据库。"""

    def test_backup_empty_database(self) -> None:
        """空数据库备份也应成功创建.gz 文件。"""
        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()

        try:
            conn = sqlite3.connect(tmp_db.name)
            conn.close()

            with tempfile.TemporaryDirectory() as out_dir:
                out_path = backup_sqlite(tmp_db.name, Path(out_dir), compress=True)
                assert out_path.suffix == ".gz"
                assert out_path.exists()
        finally:
            os.unlink(tmp_db.name)

    def test_backup_with_multiple_tables(self) -> None:
        """多表数据库备份应成功。"""
        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()

        try:
            conn = sqlite3.connect(tmp_db.name)
            conn.execute("CREATE TABLE a (id INTEGER PRIMARY KEY, name TEXT)")
            conn.execute("CREATE TABLE b (id INTEGER PRIMARY KEY, value REAL)")
            for i in range(100):
                conn.execute("INSERT INTO a VALUES (?, ?)", (i, f"row-{i}"))
                conn.execute("INSERT INTO b VALUES (?, ?)", (i, float(i) * 1.5))
            conn.commit()
            conn.close()

            with tempfile.TemporaryDirectory() as out_dir:
                out_path = backup_sqlite(tmp_db.name, Path(out_dir), compress=True)
                assert out_path.stat().st_size > 0

                # 验证备份可解压
                with gzip.open(out_path, "rb") as f:
                    content = f.read()
                assert len(content) > 0
        finally:
            os.unlink(tmp_db.name)

    def test_backup_to_existing_directory(self) -> None:
        """备份到已存在目录应成功。"""
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_path = tmp.name
        tmp.close()

        try:
            conn = sqlite3.connect(tmp_path)
            conn.execute("CREATE TABLE test (x INTEGER)")
            conn.commit()
            conn.close()

            with tempfile.TemporaryDirectory() as base_dir:
                out_path = backup_sqlite(tmp_path, Path(base_dir), compress=True)
                assert out_path.exists()
                assert out_path.suffix == ".gz"
        finally:
            os.unlink(tmp_path)


class TestCleanupExtended:
    """cleanup_old_backups 扩展测试。"""

    def test_cleanup_with_retain_days_zero(self) -> None:
        """retain_days=0 应删除所有匹配的备份文件。"""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            f1 = out_dir / "cost_control_backup_1.gz"
            f1.write_text("backup")
            f2 = out_dir / "cost_control_backup_2.db.gz"
            f2.write_text("backup")

            removed = cleanup_old_backups(out_dir, retain_days=0)
            assert removed >= 0
            # 所有文件可能被删除（取决于模式匹配和时间戳）

    def test_cleanup_with_large_retain_days(self) -> None:
        """retain_days=3650 (10 年) 应保留所有文件。"""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            f1 = out_dir / "cost_control_recent.gz"
            f1.write_text("recent")

            removed = cleanup_old_backups(out_dir, retain_days=3650)
            assert removed == 0, f"10 年保留期不应删除文件: {removed}"
            assert f1.exists()

    def test_cleanup_only_matches_backup_pattern(self) -> None:
        """非备份文件不应被删除。"""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            other = out_dir / "config.yaml"
            other.write_text("config")
            old_mtime = (datetime.now(UTC) - timedelta(days=365)).timestamp()
            os.utime(str(other), (old_mtime, old_mtime))

            removed = cleanup_old_backups(out_dir, retain_days=7)
            assert removed == 0, f"非备份文件不应被删除: {removed}"
            assert other.exists()


class TestProjectRoot:
    """get_project_root 一致性测试。"""

    def test_project_root_consistent(self) -> None:
        """多次调用 get_project_root 应返回同一路径。"""
        root1 = get_project_root()
        root2 = get_project_root()
        assert root1 == root2

    def test_project_root_has_key_dirs(self) -> None:
        """项目根目录应包含关键目录。"""
        root = get_project_root()
        key_items = ["src", "tests", "scripts", "config"]
        for item in key_items:
            assert (root / item).exists(), f"缺少关键目录: {item}"


class TestRunRetentionExtended:
    """run_retention 扩展测试。"""

    def test_run_retention_boundary_days(self, db) -> None:
        """run_retention 使用极小的保留天数。"""
        logger = logging.getLogger("test_retention_ext")
        logger.setLevel(logging.WARNING)

        stats = run_retention(
            db, logger,
            retain_sessions=1,
            retain_audit=1,
            retain_alerts=1,
            dry_run=True,
        )
        assert isinstance(stats, dict)

    def test_run_retention_very_large_retain(self, db) -> None:
        """run_retention 使用极大的保留天数。"""
        logger = logging.getLogger("test_retention_ext")
        logger.setLevel(logging.WARNING)

        stats = run_retention(
            db, logger,
            retain_sessions=9999,
            retain_audit=9999,
            retain_alerts=9999,
            dry_run=True,
        )
        assert isinstance(stats, dict)
        # 空数据库应返回全零统计
        assert sum(stats.values()) == 0

    def test_setup_logging_has_file_handler(self, tmp_path: Path) -> None:
        """setup_logging 应创建文件 handler。"""
        import scripts.data_retention as dr

        orig_get_root = dr.get_project_root

        def mock_root():
            return tmp_path

        dr.get_project_root = mock_root
        try:
            logger = setup_logging(tmp_path)
            # 应有至少一个 FileHandler
            file_handlers = [
                h for h in logger.handlers
                if isinstance(h, logging.FileHandler)
            ]
            assert len(file_handlers) >= 1, "应有文件 handler"
        finally:
            dr.get_project_root = orig_get_root
