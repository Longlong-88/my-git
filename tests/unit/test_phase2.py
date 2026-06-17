"""Tests for Phase 2 — Hook Integration.

Tests all three hook scripts: session_start, post_tool_use, stop.
"""

import contextlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

HOOKS_DIR = Path(__file__).parent.parent.parent / "hooks"
TRANSCRIPT_PATH = str(Path(__file__).parent.parent / "fixtures" / "sample_transcript.txt")


def run_hook(script_name: str, stdin_data: dict, env: dict | None = None) -> dict:
    """Run a hook script as a subprocess with JSON on stdin."""
    proc_env = os.environ.copy()
    if env:
        proc_env.update(env)
    proc = subprocess.run(
        [sys.executable, str(HOOKS_DIR / script_name)],
        input=json.dumps(stdin_data),
        capture_output=True,
        text=True,
        timeout=15,
        cwd=str(HOOKS_DIR),
        env=proc_env,
    )
    stdout = proc.stdout.strip()
    if stdout:
        return json.loads(stdout)
    return {}


@pytest.fixture
def temp_db():
    """Create a temp DB, expose its path via env var for subprocess hooks."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    # Reset the DB singleton so next get_db() picks up the env var
    import src.core.database as db_mod
    db_mod.reset_db()

    yield db_path

    db_mod.reset_db()
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


class TestPostToolUse:
    def test_valid_input_writes_event(self, temp_db):
        # Seed session first (FK constraint)
        import src.core.database as db_mod
        db = db_mod.Database(temp_db)
        db.insert_session("hook-sess-001", "deepseek-v4-pro")

        result = run_hook("post_tool_use.py", {
            "session_id": "hook-sess-001",
            "tool_name": "Write",
            "tool_input": {"file_path": "/test/file.py", "content": "print('hello')"},
            "tool_result": {"output": "File created", "metadata": {"lines": 1}},
        }, env={"COST_CONTROL_DB_PATH": temp_db})

        assert result.get("continue") is True
        assert "hook_error" not in result

        row = db.fetch_one(
            "SELECT * FROM tool_events WHERE session_id='hook-sess-001'"
        )
        assert row is not None
        assert row["tool_name"] == "Write"
        assert row["tool_input_size"] > 0
        assert row["estimated_input_tokens"] > 0

    def test_empty_stdin_returns_continue(self):
        result = run_hook("post_tool_use.py", {})
        assert result.get("continue") is True

    def test_no_session_id(self):
        result = run_hook("post_tool_use.py", {
            "tool_name": "Write",
            "tool_input": {},
        })
        assert result.get("continue") is True


class TestSessionStart:
    def test_valid_input_creates_session(self, temp_db):
        result = run_hook("session_start.py", {
            "session_id": "hook-sess-002",
            "model": "deepseek-v4-flash",
            "cwd": "/home/user/projects/my-project",
            "transcript_path": TRANSCRIPT_PATH,
        }, env={"COST_CONTROL_DB_PATH": temp_db})

        assert result.get("continue") is True
        assert "hook_error" not in result

        import src.core.database as db_mod
        db = db_mod.Database(temp_db)
        row = db.fetch_one("SELECT * FROM sessions WHERE id='hook-sess-002'")
        assert row is not None
        assert row["model_used"] == "deepseek-v4-flash"
        assert row["project_name"] == "my-project"
        assert row["status"] == "active"

    def test_empty_stdin_returns_continue(self):
        result = run_hook("session_start.py", {})
        assert result.get("continue") is True

    def test_no_session_id(self):
        result = run_hook("session_start.py", {"model": "deepseek-v4-pro"})
        assert result.get("continue") is True


class TestStop:
    def test_valid_input_computes_cost(self, temp_db):
        import src.core.database as db_mod
        db = db_mod.Database(temp_db)

        db.insert_session(
            "hook-sess-003", "deepseek-v4-flash",
            project_name="test-project", cwd="/home/user/projects/test-project",
            transcript_path=TRANSCRIPT_PATH,
        )
        for i in range(3):
            db.insert_tool_event({
                "session_id": "hook-sess-003",
                "tool_name": "Write",
                "tool_input_size": 200 + i * 50,
                "tool_result_size": 80 + i * 20,
                "estimated_input_tokens": 50 + i * 10,
                "estimated_result_tokens": 20 + i * 5,
            })

        result = run_hook("stop.py", {
            "session_id": "hook-sess-003",
            "transcript_path": TRANSCRIPT_PATH,
            "cwd": "/home/user/projects/test-project",
            "model": "deepseek-v4-flash",
            "started_at": "2026-06-01T10:00:00",
            "ended_at": "2026-06-01T10:15:00",
        }, env={"COST_CONTROL_DB_PATH": temp_db})

        assert result.get("continue") is True
        assert "hook_error" not in result

        session = db.fetch_one("SELECT * FROM sessions WHERE id='hook-sess-003'")
        assert session["status"] == "completed"
        assert session["ended_at"] is not None

        summary = db.fetch_one(
            "SELECT * FROM cost_summaries WHERE session_id='hook-sess-003'"
        )
        assert summary is not None
        assert summary["total_cost_rmb"] > 0
        assert summary["duration_minutes"] == 15.0
        assert summary["tool_calls_count"] == 3

        today = datetime.now().strftime("%Y-%m-%d")
        agg = db.fetch_one(
            f"SELECT * FROM daily_aggregates WHERE date='{today}'"
        )
        assert agg is not None
        assert agg["total_sessions"] >= 1

        proj = db.fetch_one(
            "SELECT * FROM project_tracking WHERE project_name='test-project'"
        )
        assert proj is not None

    def test_empty_stdin_returns_continue(self):
        result = run_hook("stop.py", {})
        assert result.get("continue") is True

    def test_no_session_id(self):
        result = run_hook("stop.py", {"model": "deepseek-v4-pro"})
        assert result.get("continue") is True

    def test_local_model_cost(self, temp_db):
        import src.core.database as db_mod
        db = db_mod.Database(temp_db)

        db.insert_session(
            "hook-sess-local", "deepseek-8b-local",
            project_name="local-test", cwd="/test",
            transcript_path=TRANSCRIPT_PATH,
        )

        result = run_hook("stop.py", {
            "session_id": "hook-sess-local",
            "transcript_path": TRANSCRIPT_PATH,
            "model": "deepseek-8b-local",
        }, env={"COST_CONTROL_DB_PATH": temp_db})

        assert result.get("continue") is True

        summary = db.fetch_one(
            "SELECT * FROM cost_summaries WHERE session_id='hook-sess-local'"
        )
        assert summary is not None
        assert summary["local_cost_rmb"] > 0
        assert summary["api_cost_rmb"] == 0.0


class TestGracefulErrorHandling:
    """Hooks must never block Claude Code — always return continue=true."""

    def test_invalid_json_stdin_post(self):
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "post_tool_use.py")],
            input="not valid json {{{",
            capture_output=True, text=True, timeout=10,
            cwd=str(HOOKS_DIR),
        )
        stdout = proc.stdout.strip()
        if stdout:
            result = json.loads(stdout)
            assert result.get("continue") is True

    def test_invalid_json_stdin_start(self):
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "session_start.py")],
            input="garbage input",
            capture_output=True, text=True, timeout=10,
            cwd=str(HOOKS_DIR),
        )
        stdout = proc.stdout.strip()
        if stdout:
            result = json.loads(stdout)
            assert result.get("continue") is True

    def test_invalid_json_stdin_stop(self):
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "stop.py")],
            input="}{",
            capture_output=True, text=True, timeout=10,
            cwd=str(HOOKS_DIR),
        )
        stdout = proc.stdout.strip()
        if stdout:
            result = json.loads(stdout)
            assert result.get("continue") is True
