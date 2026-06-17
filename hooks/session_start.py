"""SessionStart hook: initializes a session record when Claude Code starts.

Invoked by Claude Code at the beginning of a new session. Creates the
session row in the database so that subsequent tool events and cost
calculations can reference it.
"""

import json
import sys
from pathlib import Path

# Ensure the hooks directory is on sys.path for both subprocess and import usage
_HOOK_DIR = Path(__file__).resolve().parent
if str(_HOOK_DIR) not in sys.path:
    sys.path.insert(0, str(_HOOK_DIR))

from hook_base import (
    fail_gracefully,
    get_project_name,
    read_hook_input,
    write_hook_output,
)

from src.core.database import get_db


def main():
    try:
        payload = read_hook_input()
    except (json.JSONDecodeError, Exception):
        write_hook_output({"continue": True})
        return

    if not payload:
        write_hook_output({"continue": True})
        return

    try:
        session_id = payload.get("session_id", "")
        model = payload.get("model", "deepseek-v4-pro")
        cwd = payload.get("cwd", "")
        transcript_path = payload.get("transcript_path", "")
        project_name = get_project_name(cwd)

        if not session_id:
            write_hook_output({"continue": True, "warning": "no session_id"})
            return

        db = get_db()
        db.insert_session(
            session_id=session_id,
            model_used=model,
            project_name=project_name,
            cwd=cwd,
            transcript_path=transcript_path,
        )

        write_hook_output({"continue": True})
    except Exception as exc:
        fail_gracefully(str(exc))


if __name__ == "__main__":
    main()
