"""PostToolUse hook: captures tool call metrics after each tool execution.

Invoked by Claude Code after every tool use. Reads tool_name, tool_input,
and tool_result from stdin, estimates token consumption, and writes a
tool_events row to the database.

Timeout budget: < 5000ms (per settings.yaml hooks.post_tool_use.max_latency_ms).
"""

import json
import sys
from pathlib import Path

# Ensure the hooks directory is on sys.path for both subprocess and import usage
_HOOK_DIR = Path(__file__).resolve().parent
if str(_HOOK_DIR) not in sys.path:
    sys.path.insert(0, str(_HOOK_DIR))

from hook_base import fail_gracefully, read_hook_input, write_hook_output

from src.core.database import get_db
from src.core.token_counter import estimate_tool_tokens


def main():
    try:
        payload = read_hook_input()
    except (json.JSONDecodeError, Exception):
        # Non-JSON or empty input — nothing to do
        write_hook_output({"continue": True})
        return

    if not payload:
        write_hook_output({"continue": True})
        return

    try:
        session_id = payload.get("session_id", "")
        tool_name = payload.get("tool_name", "unknown")
        tool_input = payload.get("tool_input", {})
        tool_result = payload.get("tool_result")

        if not session_id:
            write_hook_output({"continue": True, "warning": "no session_id"})
            return

        # Estimate tokens from the tool input/result
        estimates = estimate_tool_tokens(tool_input, tool_result)

        # Estimate latency from result size (simple heuristic: ~1ms per 1KB result)
        est_latency = max(1, estimates.get("tool_result_size", 0) // 1024)

        db = get_db()
        db.insert_tool_event({
            "session_id": session_id,
            "tool_name": tool_name,
            "tool_input_size": estimates["tool_input_size"],
            "tool_result_size": estimates.get("tool_result_size", 0),
            "estimated_input_tokens": estimates["estimated_input_tokens"],
            "estimated_result_tokens": estimates.get("estimated_result_tokens", 0),
            "latency_ms": est_latency,
            "event_type": "post",
        })

        write_hook_output({"continue": True})
    except Exception as exc:
        fail_gracefully(str(exc))


if __name__ == "__main__":
    main()
