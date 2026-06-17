#!/usr/bin/env python3
"""AI 成本控制专家 — 统一启动入口。

启动 API 服务器、Streamlit 仪表盘、运行分析或生成报告。

用法:
    python app.py                  # 启动 API + 仪表盘（默认）
    python app.py --api             # 仅启动 API（:8000）
    python app.py --dashboard       # 仅启动仪表盘（:8501, 已弃用）
    python app.py --analyze         # 运行成本分析引擎
    python app.py --report          # 生成成本报告（PDF/HTML）
    python app.py --status          # 查看项目状态
    python app.py --migrate         # 运行数据库迁移
    python app.py --check-migrations # 检查待处理的迁移
"""

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from colorama import Fore, Style
from colorama import init as colorama_init

PROJECT_ROOT = Path(__file__).resolve().parent

# ── Apple-Design CLI Colors ───────────────────────────────────────
C_BLUE = Fore.BLUE
C_GREEN = Fore.GREEN
C_YELLOW = Fore.YELLOW
C_RED = Fore.RED
C_RESET = Style.RESET_ALL
C_BOLD = "\033[1m"
C_DIM = "\033[2m"


def _env_api_port() -> int:
    return int(os.environ.get("COST_CONTROL_API_PORT", "8000"))


def _env_dashboard_port() -> int:
    return int(os.environ.get("COST_CONTROL_DASHBOARD_PORT", "8501"))


def start_api(port: int | None = None) -> subprocess.Popen:
    """通过 uvicorn 启动 FastAPI 服务器。"""
    port = port or _env_api_port()
    cmd = [
        sys.executable, "-m", "uvicorn", "src.api:create_app",
        "--host", "0.0.0.0", "--port", str(port),
        "--factory",
    ]
    print(f" {C_BLUE}\u25C9{C_RESET}  API  {C_DIM}\u2192{C_RESET}  http://0.0.0.0:{port}  {C_DIM}(文档：http://localhost:{port}/docs){C_RESET}")
    return subprocess.Popen(cmd, cwd=str(PROJECT_ROOT))


def start_dashboard(port: int | None = None) -> subprocess.Popen:
    """\u542f\u52a8 Streamlit \u4eea\u8868\u76d8\uff08\u5df2\u5f03\u7528 \u2014 \u8bf7\u4f7f\u7528 React \u524d\u7aef\uff09\u3002"""
    port = port or _env_dashboard_port()
    base_url = os.environ.get("COST_CONTROL_DASHBOARD_BASE_URL", "")
    cmd = [
        sys.executable, "-m", "streamlit", "run",
        "src/dashboard/__init__.py",
        "--server.address=0.0.0.0",
        f"--server.port={port}",
        "--server.headless=true",
    ]
    if base_url:
        cmd.append(f"--server.baseUrlPath={base_url}")
    print(f"\n{C_YELLOW}\u26A0{C_RESET}  {C_BOLD}Streamlit \u4EEA\u8868\u76D8\u5DF2\u5F03\u7528{C_RESET}")
    print(f" {C_DIM}\u2192 \u8BF7\u4F7F\u7528 React \u524D\u7AEF\uFF1Acd frontend && npm run dev{C_RESET}")
    print(f" {C_GREEN}\u25C9{C_RESET}  Dashboard (legacy) {C_DIM}\u2192{C_RESET}  http://localhost:{port}")
    return subprocess.Popen(cmd, cwd=str(PROJECT_ROOT))


def run_analysis() -> dict:
    """运行完整分析周期并打印结果。"""
    from src.analysis.rule_engine import run_analysis_cycle
    from src.core.database import get_db

    db = get_db()
    result = run_analysis_cycle(db)
    print(f"\n {C_BLUE}\u25C9{C_RESET}  \u5206\u6790  {C_GREEN}\u5B8C\u6210{C_RESET}")
    for severity, count in result.items():
        print(f"   {severity}: {count}")
    return result


def run_report(output_dir: str | None = None, fmt: str = "pdf") -> dict:
    """生成成本报告（PDF/HTML）。"""
    from src.core.database import get_db
    from src.report.report_generator import generate_report

    db = get_db()
    result = generate_report(db, output_dir=output_dir, format=fmt)
    print(f"\n {C_BLUE}\u25C9{C_RESET}  \u62A5\u544A  {C_GREEN}\u5DF2\u751F\u6210{C_RESET}")
    print(f"   HTML: {result.get('html_path', 'N/A')}")
    if result.get("pdf_path"):
        print(f"   PDF:  {result['pdf_path']}")
    if result.get("pdf_error"):
        print(f"   {C_RED}PDF Error:{C_RESET} {result['pdf_error']}")
    print(f"   Sessions: {result['session_count']}")
    return result


def run_migrate() -> dict:
    """运行待处理的 Alembic 数据库迁移。"""
    from alembic.config import Config

    from alembic import command

    alembic_cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    command.upgrade(alembic_cfg, "heads")

    # List current revision
    from alembic.script import ScriptDirectory
    script = ScriptDirectory.from_config(alembic_cfg)
    heads = script.get_heads()
    head_scripts = [script.get_revision(h) for h in heads]
    head_info = [f"{s.revision} ({s.doc})" for s in head_scripts if s]

    print(f"\n {C_BLUE}\u25C9{C_RESET}  Migrations  {C_GREEN}complete{C_RESET}")
    for h in head_info:
        print(f"   {C_DIM}\u2192{C_RESET}  head: {h}")
    return {"heads": heads, "head_info": head_info}


def check_migrations() -> dict:
    """检查待处理的迁移。如有未执行的迁移则退出码为 1。"""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    alembic_cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    script = ScriptDirectory.from_config(alembic_cfg)
    heads = script.get_heads()

    from alembic.runtime.migration import MigrationContext
    from sqlalchemy import create_engine

    from src.data.engine import _build_database_url

    url = _build_database_url()
    engine = create_engine(url)
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        current = ctx.get_current_heads()

    pending = [h for h in heads if h not in current]
    current_info = [script.get_revision(c) for c in current]
    current_labels = [f"{s.revision} ({s.doc})" for s in current_info if s]
    pending_labels = [f"{s.revision} ({s.doc})" for s in [script.get_revision(p) for p in pending] if s]

    print(f"\n {C_BLUE}\u25C9{C_RESET}  Current:  {', '.join(current_labels) if current_labels else 'none'}")
    if pending_labels:
        print(f" {C_YELLOW}\u26A0{C_RESET}  Pending:  {', '.join(pending_labels)}")
    else:
        print(f" {C_GREEN}\u2714{C_RESET}  No pending migrations")

    return {"current": current, "pending": pending, "is_pending": len(pending) > 0}


def show_status() -> None:
    """打印项目状态：配置、数据库统计、服务健康。

    注意：stdout 编码修复和 colorama_init() 由 main()
    在此函数调用之前处理，因此此处不再重复。
    """

    print(f"\n{C_BOLD}  AI Cost Control Expert{C_RESET}  {C_DIM}v1.0.0{C_RESET}")
    print(f"  {C_DIM}\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500{C_RESET}")

    # Config validation
    try:
        from src.analysis.settings_loader import load_settings, validate_config
        warnings = validate_config()
        if warnings:
            print(f"  {C_YELLOW}\u26A0{C_RESET}  Config warnings:")
            for w in warnings:
                print(f"     {C_DIM}{w}{C_RESET}")
        settings = load_settings()
        api_cfg = settings.get("api", {})
        db_cfg = settings.get("database", {})
        dashboard_cfg = settings.get("dashboard", {})
        print(f"\n  {C_BOLD}Config{C_RESET}   {C_DIM}{PROJECT_ROOT / 'config' / 'settings.yaml'}{C_RESET}")
        print(f"  {C_BOLD}DB{C_RESET}      {db_cfg.get('path', 'data/cost_control.db')}  {C_DIM}(WAL: {db_cfg.get('wal_mode', True)}){C_RESET}")
        print(f"  {C_BOLD}API{C_RESET}     http://{api_cfg.get('host', '0.0.0.0')}:{api_cfg.get('port', 8000)}")
        print(f"  {C_BOLD}Dashboard{C_RESET} http://{dashboard_cfg.get('host', 'localhost')}:{dashboard_cfg.get('port', 8501)}")
    except Exception as e:
        print(f"  {C_RED}Config error:{C_RESET} {e}")
        return

    # DB stats
    try:
        from src.core.database import get_db
        from src.data.queries import get_overview_metrics
        db = get_db()
        stats = get_overview_metrics(db)
        n = stats.get('total_sessions', 0)
        cost = stats.get('total_cost_rmb', 0)
        toks = stats.get('total_tokens', 0)
        eff = stats.get('avg_tokens_per_rmb', 0)
        print(f"\n  {C_BOLD}Sessions{C_RESET}     {n}")
        print(f"  {C_BOLD}Total Cost{C_RESET}   \u00a5{cost:.4f}")
        print(f"  {C_BOLD}Total Tokens{C_RESET} {toks:,}")
        print(f"  {C_BOLD}Efficiency{C_RESET}  {eff:.0f} tok/RMB")
    except Exception as e:
        print(f"  {C_RED}DB error:{C_RESET} {e}")

    print()


def main():
    parser = argparse.ArgumentParser(
        description="AI Cost Control Expert — Unified launcher",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python app.py                    Start API + Dashboard
  python app.py --api              API server only (port 8000)
  python app.py --dashboard        Dashboard only (port 8501)
  python app.py --api --port 9000  API on custom port
  python app.py --analyze          Run optimization analysis
  python app.py --report           Generate PDF cost report
  python app.py --status           Show project health
  python app.py --migrate          Run pending database migrations
  python app.py --migrate-check    Check for pending migrations
        """,
    )
    parser.add_argument("--api", action="store_true", help="Start FastAPI server")
    parser.add_argument("--dashboard", action="store_true", help="Start Streamlit dashboard")
    parser.add_argument("--all", action="store_true", help="Start both API + Dashboard (default)")
    parser.add_argument("--port", type=int, help="Override port for --api or --dashboard")
    parser.add_argument("--dashboard-port", type=int, help="Override dashboard port")
    parser.add_argument("--analyze", action="store_true", help="Run analysis cycle")
    parser.add_argument("--report", action="store_true", help="Generate cost report (PDF)")
    parser.add_argument("--report-format", choices=["pdf", "html"], default="pdf")
    parser.add_argument("--report-dir", help="Output directory for reports")
    parser.add_argument("--scheduler", action="store_true",
                        help="Start scheduled report engine (with --api/--dashboard)")
    parser.add_argument("--scheduler-only", action="store_true",
                        help="Run only the scheduled report engine")
    parser.add_argument("--status", action="store_true", help="Show project status")
    parser.add_argument("--migrate", action="store_true", help="Run pending database migrations")
    parser.add_argument("--migrate-check", action="store_true",
                        help="Check for pending migrations (exit code 1 if any)")

    args = parser.parse_args()
    colorama_init()

    # Force UTF-8 on Windows consoles that default to GBK
    if sys.platform == "win32":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    # ── 状态模式（非服务）────────────────────────────────────────
    if args.status:
        show_status()
        return

    # ── 一次性模式（非服务）──────────────────────────────────────
    if args.analyze:
        run_analysis()

    if args.report:
        run_report(output_dir=args.report_dir, fmt=args.report_format)

    if args.migrate:
        run_migrate()

    if args.migrate_check:
        result = check_migrations()
        if result["is_pending"]:
            sys.exit(1)

    if (args.analyze or args.report or args.migrate or args.migrate_check) and \
            not (args.api or args.dashboard or args.all):
        return  # one-shot only, don't start services

    # ── Scheduler-only mode ──────────────────────────────────────────────
    if args.scheduler_only:
        from src.core.database import get_db
        from src.scheduler import get_scheduler_status, start_scheduler, stop_scheduler

        db = get_db()
        start_scheduler(db)
        status = get_scheduler_status()
        if status["running"]:
            for job in status["jobs"]:
                print(f" {C_BLUE}\u25CB{C_RESET}  {job['name']}  {C_DIM}\u2192{C_RESET}  next: {job['next_run']}")
            print(f"\n{C_GREEN}\u25C9 Scheduler running{C_RESET}  {C_DIM}Press Ctrl+C to stop.{C_RESET}\n")
        else:
            print(f" {C_YELLOW}Scheduler not started (enabled={status.get('enabled', False)}).{C_RESET}")

        try:
            signal.pause()
        except (KeyboardInterrupt, AttributeError):
            pass
        finally:
            stop_scheduler()
        return

    # ── 服务模式 ───────────────────────────────────────────────────
    # Default: if no flags given, start both
    start_both = args.all or (not args.api and not args.dashboard)
    processes: list[subprocess.Popen] = []

    def shutdown(signum, frame):
        print(f"\n{C_DIM}[Shutdown] Stopping services...{C_RESET}")
        try:
            from src.scheduler import stop_scheduler
            stop_scheduler()
        except ImportError:
            pass
        for p in processes:
            p.terminate()
        for p in processes:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        print(f"{C_DIM}[Shutdown] All services stopped.{C_RESET}")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        if start_both or args.api:
            port = args.port if args.api else None
            processes.append(start_api(port=port))

        if start_both or args.dashboard:
            dport = args.dashboard_port or (args.port if args.dashboard else None)
            processes.append(start_dashboard(port=dport))

        if not processes:
            print(f"{C_DIM}No services started. Use --api, --dashboard, or --all.{C_RESET}")
            return

        print(f"\n{C_GREEN}\u25C9 Ready{C_RESET}  Press Ctrl+C to stop all services.\n")

        # Start scheduler if requested
        if args.scheduler:
            try:
                from src.core.database import get_db
                from src.scheduler import get_scheduler_status, start_scheduler

                db = get_db()
                start_scheduler(db)
                status = get_scheduler_status()
                for job in status["jobs"]:
                    print(f" {C_BLUE}\u25CB{C_RESET}  Scheduler: {job['name']}  {C_DIM}{job['next_run']}{C_RESET}")
            except Exception as e:
                print(f" {C_YELLOW}\u26A0 Scheduler:{C_RESET} {e}")

        # Monitor subprocesses; restart if one dies unexpectedly
        while True:
            for p in processes:
                ret = p.poll()
                if ret is not None:
                    name = "API" if p.args and "uvicorn" in str(p.args) else "Dashboard"
                    print(f"\n{C_YELLOW}\u26A0{C_RESET}  {name} process exited (code={ret}). Restarting...")
                    processes.remove(p)
                    if "uvicorn" in str(p.args):
                        processes.append(start_api())
                    else:
                        processes.append(start_dashboard())
            time.sleep(2)

    except KeyboardInterrupt:
        shutdown(None, None)


if __name__ == "__main__":
    main()
