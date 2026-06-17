"""Shared utilities for Claude Code hook scripts.

Each hook script is invoked by Claude Code with a JSON payload on stdin.
The script processes the payload, writes to the cost-tracking database,
and returns a JSON response on stdout indicating whether Claude should continue.
"""

import json
import os
import sys
from pathlib import Path

# ── 路径自愈：无论以何种方式调用，确保能找到模块和数据库 ────────────────────

# 项目根目录 (hooks/hook_base.py → 上级再上级)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 确保项目根目录在 sys.path 中，使 `src.*` 和 `config.*` 等模块可被导入
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 确保数据库路径是绝对路径 — 无论 cwd 是什么，都指向项目 data/ 目录
if not os.environ.get("COST_CONTROL_DB_PATH"):
    default_db = PROJECT_ROOT / "data" / "cost_control.db"
    os.environ["COST_CONTROL_DB_PATH"] = str(default_db)

# 确保 config 路径可被找到 (SettingsService 已有自己的绝对路径逻辑，此处兜底)
if not os.environ.get("COST_CONTROL_SETTINGS_PATH"):
    default_settings = PROJECT_ROOT / "config" / "settings.yaml"
    if default_settings.exists():
        os.environ["COST_CONTROL_SETTINGS_PATH"] = str(default_settings)


def read_hook_input() -> dict:
    """Read and parse the JSON hook payload from stdin."""
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    return json.loads(raw)


def write_hook_output(data: dict) -> None:
    """Write a JSON response to stdout. Claude Code reads this to decide next action."""
    json.dump(data, sys.stdout)
    sys.stdout.write("\n")
    sys.stdout.flush()


def fail_gracefully(error_msg: str) -> None:
    """Output a continue=true response even on error so Claude Code is not blocked."""
    write_hook_output({"continue": True, "hook_error": error_msg})


def get_project_name(cwd: str | None) -> str | None:
    """Derive a project name from the working directory."""
    if not cwd:
        return None
    return Path(cwd).name or None
