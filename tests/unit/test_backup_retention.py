"""P10-5: Unit tests for backup_db.py and data_retention.py scripts."""

from __future__ import annotations

import gzip
import os
import sqlite3
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts.backup_db import (
    _extract_password,
    backup_sqlite,
    cleanup_old_backups,
    get_project_root,
)
from scripts.data_retention import run_retention, setup_logging


class TestBackupDB:
    def test_get_project_root_returns_path(self):
        root = get_project_root()
        assert isinstance(root, Path)
        assert root.is_dir()
        assert (root / "scripts" / "backup_db.py").is_file()

    def test_extract_password_from_url(self):
        pw = _extract_password("postgresql://user:secret@localhost:5432/db")
        assert pw == "secret"

    def test_extract_password_no_password(self):
        pw = _extract_password("postgresql://user@localhost:5432/db")
        assert pw == ""

    def test_extract_password_empty_url(self):
        pw = _extract_password("")
        assert pw == ""

    def test_backup_sqlite_creates_gz_file(self):
        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()

        try:
            conn = sqlite3.connect(tmp_db.name)
            conn.execute("CREATE TABLE test (id INTEGER)")
            conn.execute("INSERT INTO test VALUES (1)")
            conn.commit()
            conn.close()

            with tempfile.TemporaryDirectory() as out_dir:
                out_path = backup_sqlite(tmp_db.name, Path(out_dir), compress=True)
                assert out_path.suffix == ".gz"
                assert out_path.exists()
                assert out_path.stat().st_size > 0

                # Verify it's valid gzip
                with gzip.open(out_path, "rb") as f:
                    content = f.read()
                assert len(content) > 0
        finally:
            os.unlink(tmp_db.name)

    def test_backup_sqlite_no_compress(self):
        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()

        try:
            conn = sqlite3.connect(tmp_db.name)
            conn.execute("CREATE TABLE test (id INTEGER)")
            conn.commit()
            conn.close()

            with tempfile.TemporaryDirectory() as out_dir:
                out_path = backup_sqlite(tmp_db.name, Path(out_dir), compress=False)
                assert out_path.suffix == ".db"
                assert out_path.exists()
        finally:
            os.unlink(tmp_db.name)

    def test_backup_sqlite_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            backup_sqlite("/nonexistent/db_12345.db", Path("/tmp"))

    def test_cleanup_old_backups_removes_expired(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            old_file = out_dir / "cost_control_old.gz"
            old_file.write_text("old backup")
            # Set mtime to 30 days ago
            old_mtime = (datetime.now(UTC) - timedelta(days=30)).timestamp()
            os.utime(str(old_file), (old_mtime, old_mtime))

            new_file = out_dir / "cost_control_new.gz"
            new_file.write_text("new backup")

            removed = cleanup_old_backups(out_dir, retain_days=7)
            assert removed == 1
            assert not old_file.exists()
            assert new_file.exists()

    def test_cleanup_old_backups_no_expired(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            new_file = out_dir / "cost_control_recent.gz"
            new_file.write_text("recent backup")

            removed = cleanup_old_backups(out_dir, retain_days=30)
            assert removed == 0
            assert new_file.exists()

    def test_cleanup_old_backups_empty_dir(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            removed = cleanup_old_backups(Path(tmp_dir), retain_days=7)
            assert removed == 0

    def test_cleanup_old_backups_skips_non_matching(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            other_file = out_dir / "readme.txt"
            other_file.write_text("not a backup")
            old_mtime = (datetime.now(UTC) - timedelta(days=30)).timestamp()
            os.utime(str(other_file), (old_mtime, old_mtime))

            removed = cleanup_old_backups(out_dir, retain_days=7)
            assert removed == 0
            assert other_file.exists()


class TestDataRetention:
    def test_setup_logging_returns_logger(self, tmp_path: Path):
        log_dir = tmp_path / "data"
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / "cost_control.db").write_text("")

        # Mock get_project_root by patching
        import scripts.data_retention as dr

        orig_get_root = dr.get_project_root

        def mock_root():
            return tmp_path

        dr.get_project_root = mock_root
        try:
            logger = setup_logging(tmp_path)
            assert logger.name == "data_retention"
            assert logger.level == 20  # INFO
            assert len(logger.handlers) >= 2
        finally:
            dr.get_project_root = orig_get_root

    def test_run_retention_dry_run(self, db):
        logger = __import__("logging").getLogger("test_retention")
        logger.setLevel(30)  # WARNING — suppress output

        stats = run_retention(
            db, logger,
            retain_sessions=90,
            retain_audit=365,
            retain_alerts=180,
            dry_run=True,
        )
        assert isinstance(stats, dict)
        # Dry-run should return empty stats when DB has no old data
        assert sum(stats.values()) == 0

    def test_run_retention_empty_db(self, db):
        logger = __import__("logging").getLogger("test_retention")
        logger.setLevel(30)

        stats = run_retention(
            db, logger,
            retain_sessions=30,
            retain_audit=30,
            retain_alerts=30,
            dry_run=False,
        )
        assert isinstance(stats, dict)

    def test_run_retention_custom_retention_days(self, db):
        logger = __import__("logging").getLogger("test_retention")
        logger.setLevel(30)

        stats = run_retention(
            db, logger,
            retain_sessions=7,
            retain_audit=30,
            retain_alerts=14,
            dry_run=True,
        )
        assert isinstance(stats, dict)
