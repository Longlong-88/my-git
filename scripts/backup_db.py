#!/usr/bin/env python3
"""数据库自动备份脚本 — 支持 SQLite 和 PostgreSQL。

用法:
    python scripts/backup_db.py                        # 使用默认配置备份
    python scripts/backup_db.py --db-url postgresql://... # 指定数据库 URL
    python scripts/backup_db.py --output /backups/       # 指定输出目录
    python scripts/backup_db.py --retain 14              # 保留最近 14 天的备份

环境变量:
    COST_CONTROL_DB_PATH  — SQLite 数据库路径 (默认 data/cost_control.db)
    DATABASE_URL          — PostgreSQL 连接字符串
    BACKUP_DIR            — 备份输出目录 (默认 data/backups/)
    BACKUP_RETAIN_DAYS    — 保留天数 (默认 7)
"""

import argparse
import gzip
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def backup_sqlite(db_path: str, output_dir: Path, compress: bool = True) -> Path:
    """使用 sqlite3 .backup 命令备份 SQLite 数据库。"""
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"数据库文件不存在: {db_path}")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_name = f"cost_control_{timestamp}.db"
    backup_path = output_dir / backup_name

    # sqlite3 .backup 需要先连接到目标数据库
    import sqlite3

    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(str(backup_path))
    src.backup(dst)
    src.close()
    dst.close()

    if compress:
        compressed_path = backup_path.with_suffix(backup_path.suffix + ".gz")
        with open(backup_path, "rb") as f_in, gzip.open(compressed_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        backup_path.unlink()
        return compressed_path

    return backup_path


def backup_postgres(db_url: str, output_dir: Path, compress: bool = True) -> Path:
    """使用 pg_dump 备份 PostgreSQL 数据库。"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_name = f"cost_control_{timestamp}.sql"
    backup_path = output_dir / backup_name

    env = os.environ.copy()
    if db_url:
        env["PGPASSWORD"] = _extract_password(db_url)

    cmd = ["pg_dump"]
    if db_url:
        # 解析连接参数
        from urllib.parse import urlparse
        parsed = urlparse(db_url)
        if parsed.hostname:
            cmd.extend(["-h", parsed.hostname])
        if parsed.port:
            cmd.extend(["-p", str(parsed.port)])
        if parsed.username:
            cmd.extend(["-U", parsed.username])
        if parsed.path.lstrip("/"):
            cmd.append(parsed.path.lstrip("/"))

    with open(backup_path, "w", encoding="utf-8") as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, env=env, check=True)

    if compress:
        compressed_path = backup_path.with_suffix(backup_path.suffix + ".gz")
        with open(backup_path, "rb") as f_in, gzip.open(compressed_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        backup_path.unlink()
        return compressed_path

    return backup_path


def _extract_password(db_url: str) -> str:
    from urllib.parse import urlparse
    parsed = urlparse(db_url)
    return parsed.password or ""


def cleanup_old_backups(output_dir: Path, retain_days: int) -> int:
    """删除超过保留天数的备份文件。"""
    cutoff = datetime.now(timezone.utc) - timedelta(days=retain_days)
    removed = 0
    for f in output_dir.glob("cost_control_*"):
        if f.is_file():
            mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
            if mtime < cutoff:
                f.unlink()
                removed += 1
                print(f"  [清理] 删除过期备份: {f.name}")
    return removed


def main():
    parser = argparse.ArgumentParser(description="AI Cost Control Expert 数据库备份")
    parser.add_argument(
        "--db-url",
        default=os.environ.get("DATABASE_URL", ""),
        help="PostgreSQL 连接字符串 (设置此项使用 pg_dump)",
    )
    parser.add_argument(
        "--db-path",
        default=os.environ.get("COST_CONTROL_DB_PATH", ""),
        help="SQLite 数据库路径",
    )
    parser.add_argument(
        "--output",
        default=os.environ.get("BACKUP_DIR", ""),
        help="备份输出目录",
    )
    parser.add_argument(
        "--retain",
        type=int,
        default=int(os.environ.get("BACKUP_RETAIN_DAYS", "7")),
        help="保留最近 N 天的备份 (默认 7)",
    )
    parser.add_argument(
        "--no-compress",
        action="store_true",
        help="不压缩备份文件",
    )
    args = parser.parse_args()

    root = get_project_root()
    output_dir = Path(args.output) if args.output else root / "data" / "backups"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 数据库备份开始")
    print(f"  输出目录: {output_dir}")
    print(f"  保留天数: {args.retain}")

    try:
        if args.db_url and args.db_url.startswith("postgres"):
            print(f"  数据库类型: PostgreSQL")
            backup_path = backup_postgres(args.db_url, output_dir, compress=not args.no_compress)
        else:
            db_path = args.db_path or str(root / "data" / "cost_control.db")
            print(f"  数据库类型: SQLite ({db_path})")
            backup_path = backup_sqlite(db_path, output_dir, compress=not args.no_compress)

        size_mb = backup_path.stat().st_size / (1024 * 1024)
        print(f"  备份完成: {backup_path.name} ({size_mb:.1f} MB)")

        removed = cleanup_old_backups(output_dir, args.retain)
        if removed > 0:
            print(f"  清理了 {removed} 个过期备份")
        else:
            print(f"  无过期备份需要清理 (当前保留 {len(list(output_dir.glob('cost_control_*')))} 个文件)")

        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 备份成功")
    except Exception as e:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 备份失败: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
