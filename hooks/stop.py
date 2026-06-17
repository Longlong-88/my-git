"""Stop hook: computes session-level cost when Claude Code stops responding.

Invoked by Claude Code at the end of a response cycle. Reads session metadata
from stdin, parses the transcript to estimate total token usage, computes
the full cost breakdown, and writes a cost_summary row. Also triggers
daily aggregate and project tracking updates.

Timeout budget: < 25s (per settings.yaml hooks.stop.transcript_parse_timeout).
"""

import json
import sys
from datetime import datetime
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

from src.core.cost_calculator import compute_session_cost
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
        transcript_path = payload.get("transcript_path", "")
        cwd = payload.get("cwd", "")
        model = payload.get("model", "deepseek-v4-pro")
        started_at = payload.get("started_at")
        ended_at = payload.get("ended_at")

        if not session_id:
            write_hook_output({"continue": True, "warning": "no session_id"})
            return

        db = get_db()
        project_name = get_project_name(cwd)

        # Count tool events for this session
        tool_count = db.get_session_tool_count(session_id)

        # Compute session cost from transcript
        cost_result = compute_session_cost(
            session_id=session_id,
            model=model,
            transcript_path=transcript_path,
            tool_events_count=tool_count,
            started_at=started_at,
            ended_at=ended_at,
        )

        # Update session record
        db.update_session_end(session_id, "completed")

        # Write cost summary
        db.upsert_cost_summary({
            "session_id": session_id,
            "project_name": project_name,
            "model": model,
            "total_input_tokens": cost_result["input_tokens"],
            "total_output_tokens": cost_result["output_tokens"],
            "total_cache_hit_tokens": cost_result.get("cache_hit_tokens", 0),
            "total_cost_rmb": cost_result["total_cost_rmb"],
            "local_cost_rmb": cost_result["local_cost_rmb"],
            "api_cost_rmb": cost_result["api_cost_rmb"],
            "tool_calls_count": tool_count,
            "duration_minutes": cost_result["duration_minutes"],
            "tokens_per_rmb": cost_result["tokens_per_rmb"],
        })

        # Populate granular token_usage record
        try:
            db.insert_token_usage({
                "session_id": session_id,
                "model": model,
                "input_tokens": cost_result["input_tokens"],
                "output_tokens": cost_result["output_tokens"],
                "cache_hit_tokens": cost_result.get("cache_hit_tokens", 0),
                "cache_write_tokens": cost_result.get("cache_write_tokens", 0),
                "estimated": cost_result.get("estimated", True),
                "cost_input": cost_result.get("cost_input", 0),
                "cost_output": cost_result.get("cost_output", 0),
                "cost_total": cost_result["total_cost_rmb"],
            })
        except Exception:
            pass  # never block the hook for token_usage

        # Update daily aggregate
        today = datetime.now().strftime("%Y-%m-%d")
        db.upsert_daily_aggregate(today)

        # Update project tracking
        if project_name:
            db.upsert_project_tracking(project_name, cwd or "")
            try:
                db.update_project_savings(project_name)
            except Exception:
                pass

        # Periodic auto-report
        _maybe_generate_report(db)

        # Budget check — proactive cost control
        try:
            _maybe_check_budgets(db)
        except Exception:
            pass

        write_hook_output({"continue": True})
    except Exception as exc:
        fail_gracefully(str(exc))


def _maybe_generate_report(db):
    """Generate a periodic cost report if session count reaches the configured interval."""
    try:
        from src.analysis.settings_loader import get_auto_report_config
        config = get_auto_report_config()
        interval = config.get("auto_report_every_n_sessions", 0)
        if interval <= 0:
            return

        count = db.get_session_count()
        if count > 0 and count % interval == 0:
            from src.report.report_generator import generate_report
            generate_report(db, output_dir="reports", format="pdf")
    except Exception:
        pass  # report failure must not block the hook


def _maybe_check_budgets(db):
    """Check budget thresholds after each session; dispatch alerts if exceeded."""
    from src.analysis.settings_loader import get_budgets_config
    config = get_budgets_config()
    if not config.get("check_on_every_session", True):
        return

    from src.monitoring.alerting import check_daily_spike, dispatch_budget_alert
    from src.monitoring.budget_manager import (
        check_all_budgets,
        ensure_global_budget,
    )

    if config.get("auto_create_global_budget", True):
        ensure_global_budget(db)

    results = check_all_budgets(db)
    for r in results:
        if r["status"] in ("warning", "critical"):
            dispatch_budget_alert(
                db,
                budget_name=r["budget_name"],
                alert_level=r["status"],
                spend_rmb=r["current_spend"],
                limit_rmb=r["monthly_limit"],
                spend_pct=r["spend_pct"],
            )

    spikes = check_daily_spike(db)
    for spike in spikes:
        dispatch_budget_alert(
            db,
            budget_name=spike.get("budget_name", "global"),
            alert_level="daily_spike",
            spend_rmb=spike["today_cost"],
            limit_rmb=spike["avg_daily_cost"],
            spend_pct=spike["spike_ratio"] * 100,
        )


if __name__ == "__main__":
    main()
