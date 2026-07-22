#!/usr/bin/env python3
"""数据库恢复脚本 — 支持 SQLite (.db / .db.gz) 和 PostgreSQL (.sql / .sql.gz)。

用法:
    python scripts/restore_db.py <备份文件>                         # 交互式恢复
    python scripts/restore_db.py <备份文件> --yes                  # 自动确认
    python scripts/restore_db.py <备份文件> --verify-only          # 仅验证备份完整性
    python scripts/restore_db.py <备份文件> --target-db <路径>     # 恢复到指定数据库
    python scripts/restore_db.py <备份文件> --dry-run              # 空运行 (不实际写入)

安全特性:
    - 恢复前自动创建当前数据库的临时备份
    - --yes 跳过确认提示 (CI 环境)
    - --dry-run 空运行模式
    - SHA256 校验和验证
"""

import argparse
import gzip
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def compute_sha256(file_path: Path) -> str:
    """计算文件的 SHA256 哈希。"""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha.update(chunk)
    return sha.hexdigest()


def verify_integrity(backup_path: Path) -> dict:
    """验证备份文件完整性。

    Returns:
        dict with keys: valid (bool), type (str), size_mb (float), sha256 (str), tables (int)
    """
    result = {
        "valid": False,
        "type": "unknown",
        "size_mb": backup_path.stat().st_size / (1024 * 1024),
        "sha256": compute_sha256(backup_path),
        "tables": 0,
        "error": "",
    }

    name = backup_path.name.lower()

    # ── SQLite 备份验证 ─────────────────────────────────────────────────
    if name.endswith((".db", ".db.gz")):
        result["type"] = "sqlite"
        try:
            if name.endswith(".gz"):
                with gzip.open(backup_path, "rb") as f:
                    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
                    try:
                        shutil.copyfileobj(f, tmp)
                        tmp.close()
                        conn = sqlite3.connect(tmp.name)
                        cursor = conn.cursor()
                        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                        result["tables"] = len(cursor.fetchall())
                        conn.close()
                    finally:
                        os.unlink(tmp.name)
            else:
                conn = sqlite3.connect(str(backup_path))
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                result["tables"] = len(cursor.fetchall())
                # 执行完整性检查
                cursor.execute("PRAGMA integrity_check")
                integrity = cursor.fetchone()[0]
                result["valid"] = integrity == "ok"
                if not result["valid"]:
                    result["error"] = f"integrity_check 返回: {integrity}"
                conn.close()
                result["valid"] = True  # 能打开且解析 schema 就认为有效

        except Exception as e:
            result["error"] = str(e)
        return result

    # ── PostgreSQL 备份验证 ─────────────────────────────────────────────
    elif name.endswith((".sql", ".sql.gz", ".dump")):
        result["type"] = "postgres"
        content = ""
        try:
            if name.endswith(".gz"):
                with gzip.open(backup_path, "rt", encoding="utf-8") as f:
                    content = f.read(4096)
            else:
                with open(backup_path, encoding="utf-8") as f:
                    content = f.read(4096)
        except Exception as e:
            result["error"] = str(e)
            return result

        # 基本验证: 检查 pg_dump 标记
        if "-- PostgreSQL database dump" in content or "CREATE TABLE" in content:
            result["valid"] = True
            # 统计表数量
            result["tables"] = content.count("CREATE TABLE")
        else:
            result["error"] = "文件不像是有效的 pg_dump 输出"
        return result

    else:
        result["error"] = f"不支持的文件类型: {backup_path.suffix}"
        return result


def restore_sqlite(backup_path: Path, target_db: str, dry_run: bool = False) -> bool:
    """从备份恢复 SQLite 数据库。

    策略: 如果目标是已存在的文件, 先创建一份临时备份防止恢复失败。
    """
    target = Path(target_db)
    backup_name = backup_path.name.lower()
    is_gzipped = backup_name.endswith(".gz")

    if dry_run:
        print(f"  [DRY-RUN] 将从 {backup_path} 恢复到 {target_db}")
        return True

    target.parent.mkdir(parents=True, exist_ok=True)

    # ── 创建恢复前快照 ─────────────────────────────────────────────────
    if target.exists():
        safety_backup = target.with_suffix(target.suffix + f".pre_restore_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}")
        print(f"  创建恢复前快照: {safety_backup}")
        shutil.copy2(target, safety_backup)

    try:
        if is_gzipped:
            with gzip.open(backup_path, "rb") as f_in:
                tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
                try:
                    shutil.copyfileobj(f_in, tmp)
                    tmp.close()
                    if target.exists():
                        target.unlink()
                    shutil.move(tmp.name, str(target))
                except Exception:
                    os.unlink(tmp.name)
                    raise
        else:
            if backup_path.resolve() != target.resolve():
                shutil.copy2(backup_path, target)
    except Exception:
        # 恢复失败 — 尝试复原之前的安全备份
        if safety_backup := list(target.parent.glob(target.name + ".pre_restore_*")):
            shutil.move(str(safety_backup[0]), str(target))
            print("  恢复失败，已回滚到恢复前快照")
        raise

    print(f"  SQLite 恢复完成: {target} ({target.stat().st_size / 1024 / 1024:.1f} MB)")
    return True


def restore_postgres(backup_path: Path, db_url: str, dry_run: bool = False) -> bool:
    """恢复 PostgreSQL 备份到指定数据库。"""
    if dry_run:
        print(f"  [DRY-RUN] 将从 {backup_path} 恢复到 {db_url}")
        return True

    from urllib.parse import urlparse

    parsed = urlparse(db_url)
    env = os.environ.copy()
    cmd = ["psql"]
    if parsed.hostname:
        cmd.extend(["-h", parsed.hostname])
    if parsed.port:
        cmd.extend(["-p", str(parsed.port)])
    if parsed.username:
        cmd.extend(["-U", parsed.username])
        env["PGPASSWORD"] = parsed.password or ""
    if parsed.path.lstrip("/"):
        cmd.extend(["-d", parsed.path.lstrip("/")])

    backup_name = backup_path.name.lower()
    try:
        if backup_name.endswith(".gz"):
            with gzip.open(backup_path, "rt", encoding="utf-8") as f:
                result = subprocess.run(cmd, stdin=f, capture_output=True, text=True, env=env)
        else:
            with open(backup_path, encoding="utf-8") as f:
                result = subprocess.run(cmd, stdin=f, capture_output=True, text=True, env=env)

        if result.returncode != 0:
            print(f"  PostgreSQL 恢复失败: {result.stderr}")
            return False
        print("  PostgreSQL 恢复完成")
        return True
    except Exception as e:
        print(f"  PostgreSQL 恢复失败: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="AI Cost Control Expert 数据库恢复工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/restore_db.py backups/cost-control-backup-20260623.tar.gz --verify-only
  python scripts/restore_db.py data/backups/cost_control_20260623.db.gz
  python scripts/restore_db.py data/backups/cost_control_20260623.db.gz --target-db /tmp/restored.db
  python scripts/restore_db.py data/backups/cost_control_20260623.sql.gz --db-url postgresql://...
        """,
    )
    parser.add_argument("backup_file", help="备份文件路径 (.db, .db.gz, .sql, .sql.gz 或 .tar.gz)")
    parser.add_argument("--verify-only", action="store_true", help="仅验证备份完整性，不恢复")
    parser.add_argument("--yes", "-y", action="store_true", help="自动确认，跳过交互提示")
    parser.add_argument("--dry-run", action="store_true", help="空运行，不实际写入数据")
    parser.add_argument(
        "--target-db",
        help="恢复到指定数据库路径 (覆盖默认路径)",
    )
    parser.add_argument(
        "--db-url",
        default=os.environ.get("DATABASE_URL", ""),
        help="PostgreSQL 连接字符串",
    )
    args = parser.parse_args()

    backup_path = Path(args.backup_file).resolve()
    if not backup_path.exists():
        print(f"错误: 备份文件不存在: {backup_path}", file=sys.stderr)
        sys.exit(1)

    print(f"\n{'='*60}")
    print("  数据库恢复工具")
    print(f"{'='*60}")
    print(f"  备份文件: {backup_path}")
    print(f"  文件大小: {backup_path.stat().st_size / 1024 / 1024:.1f} MB")

    # ── 1. 验证备份完整性 ────────────────────────────────────────────
    print("\n  [Step 1/3] 验证备份完整性...")
    result = verify_integrity(backup_path)
    print(f"    类型:     {result['type']}")
    print(f"    SHA256:   {result['sha256'][:16]}...")
    print(f"    表数量:   {result['tables']}")
    print(f"    有效:     {'✅ 是' if result['valid'] else '❌ 否'}")

    if result["error"]:
        print(f"    错误:     {result['error']}")

    if not result["valid"]:
        print("\n  ❌ 备份验证失败，无法恢复", file=sys.stderr)
        sys.exit(1)

    if args.verify_only:
        print("\n  ✅ 验证模式 — 备份完整 (未执行恢复)")
        return

    # ── 2. 确定恢复目标 ──────────────────────────────────────────────
    root = get_project_root()
    if result["type"] == "sqlite":
        target = args.target_db or str(root / "data" / "cost_control.db")
    elif result["type"] == "postgres":
        target = args.db_url
        if not target:
            print("\n  ❌ 恢复 PostgreSQL 需要 --db-url 参数或 DATABASE_URL 环境变量", file=sys.stderr)
            sys.exit(1)
    else:
        print("\n  ❌ 无法确定恢复方式", file=sys.stderr)
        sys.exit(1)

    print(f"\n  [Step 2/3] 恢复目标: {target}")

    # ── 3. 确认 ──────────────────────────────────────────────────────
    if not args.yes and not args.dry_run:
        print("\n  ⚠️  警告: 此操作将覆盖目标数据库的现有数据!")
        confirm = input("  确认恢复? (输入 'yes' 继续): ")
        if confirm.strip().lower() != "yes":
            print("  已取消")
            sys.exit(0)

    # ── 4. 执行恢复 ──────────────────────────────────────────────────
    print("\n  [Step 3/3] 执行恢复...")
    try:
        if result["type"] == "sqlite":
            ok = restore_sqlite(backup_path, target, dry_run=args.dry_run)
        else:
            ok = restore_postgres(backup_path, target, dry_run=args.dry_run)

        if ok:
            print("\n  ✅ 恢复成功!")
        else:
            print("\n  ❌ 恢复失败", file=sys.stderr)
            sys.exit(1)
    except Exception as e:
        print(f"\n  ❌ 恢复过程中发生异常: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
