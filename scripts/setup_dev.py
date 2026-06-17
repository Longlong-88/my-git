#!/usr/bin/env python3
"""AI Cost Control Expert — 一键开发环境初始化脚本.

Usage:
    python scripts/setup_dev.py              # 完整初始化
    python scripts/setup_dev.py --skip-frontend  # 仅后端
    python scripts/setup_dev.py --seed       # 初始化 + 填充演示数据
    python scripts/setup_dev.py --check      # 仅检查环境, 不安装

Environment:
    COST_CONTROL_DB_PATH       — 数据库路径 (默认: data/cost_control.db)
    COST_CONTROL_SKIP_FRONTEND — 跳过前端初始化 (设为 1)
"""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
from pathlib import Path

# Windows 控制台 UTF-8 编码兼容
if sys.platform == "win32":
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent

C_BLUE = "\033[94m"
C_GREEN = "\033[92m"
C_YELLOW = "\033[93m"
C_RED = "\033[91m"
C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_DIM = "\033[2m"


def ok(msg: str) -> None:
    print(f"  {C_GREEN}[OK]{C_RESET}  {msg}")


def warn(msg: str) -> None:
    print(f"  {C_YELLOW}[WARN]{C_RESET}  {msg}")


def fail(msg: str) -> None:
    print(f"  {C_RED}[FAIL]{C_RESET}  {msg}")


def info(msg: str) -> None:
    print(f"  {C_BLUE}>>{C_RESET}  {msg}")


def section(title: str) -> None:
    print(f"\n{C_BOLD}{title}{C_RESET}")
    print("-" * 50)


def _run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None) -> bool:
    """Run a subprocess, return True on success."""
    try:
        subprocess.run(cmd, cwd=str(cwd) if cwd else str(PROJECT_ROOT),
                       check=True, env=env)
        return True
    except subprocess.CalledProcessError:
        return False
    except FileNotFoundError:
        return False


def _run_output(cmd: list[str]) -> str:
    """Run a subprocess and return stripped stdout."""
    try:
        result = subprocess.run(
            cmd, cwd=str(PROJECT_ROOT), capture_output=True, text=True, check=True,
        )
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def check_python() -> bool:
    """Verify Python >= 3.12."""
    section("1. Python 环境")
    version = sys.version_info
    ver_str = f"Python {version.major}.{version.minor}.{version.micro}"
    if version >= (3, 12):
        ok(f"{ver_str}  (要求 >= 3.12)")
        return True
    else:
        fail(f"{ver_str} — 需要 Python 3.12+")
        return False


def check_node() -> bool:
    """Verify Node.js is available."""
    section("2. Node.js 环境")
    node_ver = _run_output(["node", "--version"])
    if node_ver:
        ok(f"Node {node_ver}")
        npm_ver = _run_output(["npm", "--version"])
        if npm_ver:
            ok(f"npm {npm_ver}")
        return True
    else:
        warn("Node.js 未安装 — 前端初始化将跳过")
        return False


def setup_venv() -> bool:
    """Create .venv if it doesn't exist."""
    section("3. 虚拟环境")
    venv_dir = PROJECT_ROOT / ".venv"
    if venv_dir.is_dir():
        ok(f".venv 已存在: {venv_dir}")
        return True

    info("正在创建虚拟环境 ...")
    if _run([sys.executable, "-m", "venv", str(venv_dir)]):
        ok("虚拟环境创建完成")
        return True
    else:
        fail("虚拟环境创建失败")
        return False


def setup_python_deps() -> bool:
    """Install Python dependencies."""
    section("4. Python 依赖")
    info("安装项目依赖 (editable + dev) ...")

    pip = [sys.executable, "-m", "pip", "install", "-q"]
    if not _run([*pip, "-e", ".[dev]"]):
        fail("依赖安装失败")
        return False
    ok("Python 依赖安装完成")
    return True


def setup_frontend() -> bool:
    """Install frontend dependencies."""
    section("5. 前端依赖")
    frontend_dir = PROJECT_ROOT / "frontend"
    if not frontend_dir.is_dir():
        warn("frontend/ 目录不存在, 跳过")
        return False
    if os.environ.get("COST_CONTROL_SKIP_FRONTEND") == "1":
        warn("COST_CONTROL_SKIP_FRONTEND=1, 跳过")
        return False
    if not _run_output(["node", "--version"]):
        warn("Node.js 不可用, 跳过前端")
        return False

    info("npm ci ...")
    if _run(["npm", "ci"], cwd=frontend_dir):
        ok("前端依赖安装完成")
        return True
    else:
        warn("npm ci 失败, 尝试 npm install ...")
        if _run(["npm", "install"], cwd=frontend_dir):
            ok("前端依赖安装完成 (fallback)")
            return True
        warn("前端依赖安装失败 — 手动执行: cd frontend && npm install")
        return False


def setup_env() -> bool:
    """Create .env from template if it doesn't exist."""
    section("6. 环境配置 (.env)")
    env_path = PROJECT_ROOT / ".env"
    env_example = PROJECT_ROOT / ".env.example"

    if env_path.is_file():
        ok(f".env 已存在: {env_path}")
        return True

    if env_example.is_file():
        import shutil
        shutil.copy(env_example, env_path)
        ok("已从 .env.example 创建 .env")
    else:
        content = (
            "# AI Cost Control Expert — 环境变量\n"
            "COST_CONTROL_ENV=development\n"
            "COST_CONTROL_DB_PATH=data/cost_control.db\n"
            "# COST_CONTROL_API_PORT=8000\n"
            "# COST_CONTROL_DASHBOARD_PORT=8501\n"
            "# COST_CONTROL_LOG_LEVEL=DEBUG\n"
        )
        env_path.write_text(content, encoding="utf-8")
        ok("已创建 .env (默认值)")

    info("请根据需要编辑 .env 文件配置密钥和敏感信息")
    return True


def run_migrations() -> bool:
    """Run Alembic migrations."""
    section("7. 数据库迁移")
    try:
        result = subprocess.run(
            [sys.executable, "app.py", "--migrate"],
            cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            ok("数据库迁移完成")
            return True
        else:
            warn(f"迁移可能有问题:\n{result.stderr[:300]}")
            return False
    except subprocess.TimeoutExpired:
        warn("迁移超时")
        return False
    except Exception:
        warn("迁移失败 — 可能需要手动执行: python app.py --migrate")
        return False


def seed_data() -> bool:
    """Optionally seed demo data."""
    section("8. 填充演示数据")
    seed_script = PROJECT_ROOT / "scripts" / "seed_demo_data.py"
    if not seed_script.is_file():
        warn("seed_demo_data.py 不存在, 跳过")
        return False
    if _run([sys.executable, str(seed_script)]):
        ok("演示数据填充完成")
        return True
    return False


def verify() -> None:
    """Print verification summary."""
    section("验证结果")

    checks: list[tuple[str, str, bool]] = []

    # Python version
    checks.append(("Python 版本", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}", sys.version_info >= (3, 12)))

    # pip packages
    try:
        import fastapi  # noqa: F401
        checks.append(("fastapi", "已安装", True))
    except ImportError:
        checks.append(("fastapi", "未安装", False))

    try:
        import streamlit  # noqa: F401
        checks.append(("streamlit", "已安装", True))
    except ImportError:
        checks.append(("streamlit", "未安装", False))

    # Database
    db_path = os.environ.get("COST_CONTROL_DB_PATH", "data/cost_control.db")
    db_exists = (PROJECT_ROOT / db_path).is_file()
    checks.append(("数据库", f"{db_path} {'存在' if db_exists else '不存在'}", db_exists))

    # Node
    node_ver = _run_output(["node", "--version"])
    checks.append(("Node.js", node_ver or "未安装", bool(node_ver)))

    # Frontend
    frontend_built = (PROJECT_ROOT / "frontend" / "dist").is_dir()
    checks.append(("前端构建", "dist/ 存在" if frontend_built else "未构建", frontend_built))

    # Print
    all_ok = True
    for name, detail, good in checks:
        if good:
            ok(f"{name:<16} {detail}")
        else:
            all_ok = False
            fail(f"{name:<16} {detail}")

    print()
    if all_ok:
        print(f"  {C_GREEN}{C_BOLD}[OK] 环境就绪!{C_RESET}")
        print(f"  {C_BLUE}>>{C_RESET}  启动开发服务器:  {C_BOLD}python app.py{C_RESET}")
        print(f"  {C_BLUE}>>{C_RESET}  仅 API:           {C_BOLD}python app.py --api{C_RESET}")
        print(f"  {C_BLUE}>>{C_RESET}  运行测试:         {C_BOLD}pytest tests/{C_RESET}")
    else:
        print(f"  {C_YELLOW}[WARN]  部分组件未就绪, 请检查上述警告。{C_RESET}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Cost Control Expert — 一键开发环境初始化",
    )
    parser.add_argument(
        "--skip-frontend", action="store_true",
        help="跳过前端依赖安装",
    )
    parser.add_argument(
        "--seed", action="store_true",
        help="初始化后填充演示数据",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="仅检查环境, 不安装任何东西",
    )
    parser.add_argument(
        "--install", action="store_true", default=True,
        help="运行所有安装步骤 (默认)",
    )
    args = parser.parse_args()

    if args.skip_frontend:
        os.environ["COST_CONTROL_SKIP_FRONTEND"] = "1"

    print(f"\n{C_BOLD}{'='*60}{C_RESET}")
    print(f"  {C_BOLD}AI Cost Control Expert — 环境初始化{C_RESET}")
    print(f"  {C_DIM}项目路径: {PROJECT_ROOT}{C_RESET}")
    print(f"{C_BOLD}{'='*60}{C_RESET}")

    # Check only
    if args.check:
        check_python()
        check_node()
        verify()
        return

    # Step through setup
    check_python()
    check_node()
    setup_env()
    setup_python_deps()
    setup_frontend()
    run_migrations()

    if args.seed:
        seed_data()

    verify()


if __name__ == "__main__":
    main()
