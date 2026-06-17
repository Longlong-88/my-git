"""Seed demo data to make the dashboard visually compelling immediately.

Inserts 14 days of realistic sessions, tool events, cost summaries,
daily aggregates, budgets, and alerts.
"""

import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.database import Database, get_db, reset_db

SEED_START = date(2026, 5, 19)
SEED_END = date(2026, 6, 1)
MODELS = ["deepseek-v4-pro", "deepseek-v4-flash", "deepseek-8b-local"]
PROJECTS = ["backend-api", "frontend-app", "data-pipeline"]
TOOLS = ["Read", "Write", "Edit", "Bash", "Glob", "Grep", "Agent"]
MODEL_PRICING = {
    "deepseek-v4-pro": {"input_per_1k": 0.001, "output_per_1k": 0.004},
    "deepseek-v4-flash": {"input_per_1k": 0.0003, "output_per_1k": 0.0012},
    "deepseek-8b-local": {"input_per_1k": 0.0, "output_per_1k": 0.0},
}
LOCAL_COST_PER_SESSION = 0.0009  # electricity estimate for local model


def random_time(day: date, hour: int | None = None) -> str:
    h = hour if hour is not None else random.randint(8, 23)
    m = random.randint(0, 59)
    s = random.randint(0, 59)
    return f"{day.isoformat()}T{h:02d}:{m:02d}:{s:02d}"


def seed():
    reset_db()
    db = Database("data/cost_control.db")

    rng = random.Random(42)  # deterministic randomness

    # ── Sessions + Cost Summaries + Tool Events ────────────────────────────
    session_templates = [
        # (model, project, tool_distribution, base_input, base_output, duration)
        ("deepseek-v4-pro", "backend-api", ["Read", "Write", "Edit", "Bash", "Grep", "Agent"],
         8000, 3000, 25),
        ("deepseek-v4-pro", "backend-api", ["Read", "Edit", "Bash", "Agent"],
         12000, 5000, 40),
        ("deepseek-v4-flash", "backend-api", ["Read", "Write", "Grep"],
         4000, 1500, 12),
        ("deepseek-v4-flash", "frontend-app", ["Write", "Edit", "Read", "Grep"],
         5000, 2000, 15),
        ("deepseek-v4-pro", "frontend-app", ["Write", "Edit", "Agent", "Bash", "Grep"],
         10000, 4000, 30),
        ("deepseek-8b-local", "data-pipeline", ["Read", "Bash"],
         2000, 800, 8),
        ("deepseek-v4-flash", "data-pipeline", ["Read", "Grep", "Bash"],
         3000, 1200, 10),
        ("deepseek-v4-pro", "data-pipeline", ["Read", "Edit", "Agent", "Grep", "Bash"],
         15000, 6000, 45),
    ]

    session_id = 1
    all_sessions = []

    for day_offset in range(14):
        day = SEED_START + timedelta(days=day_offset)
        if day.weekday() >= 5:
            # weekends: 1-2 sessions
            num = rng.randint(1, 2)
        else:
            # weekdays: 2-4 sessions
            num = rng.randint(2, 4)

        for _ in range(num):
            tmpl = rng.choice(session_templates)
            model, project, tools, base_in, base_out, dur = tmpl
            sid = f"seed-sess-{session_id:03d}"
            session_id += 1

            started = random_time(day, rng.randint(8, 22))
            ended_h = int(started[11:13]) + int(dur // 60) + rng.randint(0, 1)
            ended = f"{day.isoformat()}T{min(ended_h, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}"

            in_tok = max(500, int(base_in * rng.uniform(0.6, 1.4)))
            out_tok = max(200, int(base_out * rng.uniform(0.5, 1.5)))

            # Pricing
            price = MODEL_PRICING[model]
            api_cost = (in_tok / 1000 * price["input_per_1k"]
                        + out_tok / 1000 * price["output_per_1k"])
            local_cost = LOCAL_COST_PER_SESSION if model == "deepseek-8b-local" else 0.0
            total_cost = round(api_cost + local_cost, 8)
            tool_count = rng.randint(len(tools) - 2, len(tools) + 3)
            tool_count = max(2, tool_count)
            cache_hit = int(in_tok * rng.uniform(0, 0.3)) if model != "deepseek-8b-local" else 0

            # Insert session
            db.execute(
                """INSERT INTO sessions (id, project_name, started_at, ended_at, status, model_used, cwd)
                   VALUES (?, ?, ?, ?, 'completed', ?, ?)""",
                (sid, project, started, ended, model, f"/home/{project}")
            )

            # Insert tool events
            for _ in range(tool_count):
                tname = rng.choice(tools)
                db.insert_tool_event({
                    "session_id": sid,
                    "tool_name": tname,
                    "tool_input_size": rng.randint(50, 500),
                    "tool_result_size": rng.randint(20, 300),
                    "estimated_input_tokens": rng.randint(10, 100),
                    "estimated_result_tokens": rng.randint(5, 50),
                })

            # Insert cost summary
            db.upsert_cost_summary({
                "session_id": sid,
                "project_name": project,
                "model": model,
                "total_input_tokens": in_tok,
                "total_output_tokens": out_tok,
                "total_cache_hit_tokens": cache_hit,
                "total_cost_rmb": total_cost,
                "api_cost_rmb": api_cost,
                "local_cost_rmb": local_cost,
                "tool_calls_count": tool_count,
                "duration_minutes": round(dur * rng.uniform(0.7, 1.3), 1),
                "tokens_per_rmb": int((in_tok + out_tok) / total_cost) if total_cost > 0 else 0,
            })

            all_sessions.append({
                "sid": sid, "model": model, "project": project,
                "total_cost": total_cost, "api_cost": api_cost,
                "local_cost": local_cost, "in_tok": in_tok,
                "out_tok": out_tok, "day": day, "cache_hit": cache_hit,
            })

    # ── Daily Aggregates (14 days) ────────────────────────────────────────
    for day_offset in range(14):
        day = SEED_START + timedelta(days=day_offset)
        day_str = day.isoformat()
        day_sessions = [s for s in all_sessions if s["day"] == day]
        if day_sessions:
            total_in = sum(s["in_tok"] for s in day_sessions)
            total_out = sum(s["out_tok"] for s in day_sessions)
            total_cost = sum(s["total_cost"] for s in day_sessions)
            api = sum(s["api_cost"] for s in day_sessions)
            local = sum(s["local_cost"] for s in day_sessions)
            model_counts = {}
            for s in day_sessions:
                model_counts[s["model"]] = model_counts.get(s["model"], 0) + 1
            dominant = max(model_counts, key=model_counts.get)
            avg_tok = int((total_in + total_out) / len(day_sessions))
            savings = round(total_cost * rng.uniform(0.02, 0.08), 6)
        else:
            total_in = total_out = 0
            total_cost = api = local = 0.0
            dominant = "deepseek-v4-flash"
            avg_tok = 0
            savings = 0.0

        db.execute(
            """INSERT OR REPLACE INTO daily_aggregates
               (date, total_sessions, total_input_tokens, total_output_tokens,
                total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model,
                optimization_savings_rmb, avg_tokens_per_session)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (day_str, len(day_sessions), total_in, total_out,
             round(total_cost, 8), round(api, 8), round(local, 8),
             dominant, savings, avg_tok)
        )

    # ── Project Tracking ──────────────────────────────────────────────────
    for proj in PROJECTS:
        proj_sessions = [s for s in all_sessions if s["project"] == proj]
        if not proj_sessions:
            continue
        first = min(s["day"] for s in proj_sessions)
        last = max(s["day"] for s in proj_sessions)
        total_proj_cost = sum(s["total_cost"] for s in proj_sessions)
        saved = round(total_proj_cost * rng.uniform(0.1, 0.3), 6)
        db.upsert_project_tracking(proj, f"/home/{proj}")

    # ── Budgets (2 entries) ───────────────────────────────────────────────
    global_spend = round(sum(s["total_cost"] for s in all_sessions), 6)
    backend_spend = round(sum(s["total_cost"] for s in all_sessions if s["project"] == "backend-api"), 6)
    db.execute(
        """INSERT OR REPLACE INTO budgets
           (name, project_name, monthly_limit_rmb, warning_pct, critical_pct,
            current_spend_rmb, period_start, period_end, enabled,
            notification_channels)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        ("Global Budget", None, 100.0, 80.0, 100.0, global_spend,
         "2026-05-19", "2026-06-01", 1, '["console"]')
    )
    db.execute(
        """INSERT OR REPLACE INTO budgets
           (name, project_name, monthly_limit_rmb, warning_pct, critical_pct,
            current_spend_rmb, period_start, period_end, enabled,
            notification_channels)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        ("Backend API Budget", "backend-api", 50.0, 80.0, 100.0,
         backend_spend, "2026-05-19", "2026-06-01", 1, '["console"]')
    )

    # ── Optimization Log (5 entries) ──────────────────────────────────────
    opt_templates = [
        (1, "seed-sess-001", "Input tokens exceeded 8000 threshold", 5000, 0.003),
        (2, "seed-sess-004", "Pro model used for simple task (3 tools)", 2000, 0.005),
        (3, "seed-sess-005", "Low cache hit rate (0/4000 input tokens)", 4000, 0.002),
        (6, "seed-sess-001", "Repeated tool calls: Write used 5 times", 1500, 0.001),
        (3, "seed-sess-002", "Cache miss: 0/12000 input tokens cached", 12000, 0.006),
    ]
    for rule_id, sid, pattern, tokens, savings in opt_templates:
        try:
            db.insert_optimization_log({
                "rule_id": rule_id,
                "session_id": sid,
                "detected_pattern": pattern,
                "affected_tokens": tokens,
                "potential_savings_rmb": savings,
            })
        except Exception:
            pass  # session may not exist if we changed template

    # ── Alert Log (2 entries) ─────────────────────────────────────────────
    db.execute(
        """INSERT INTO alert_log (budget_id, budget_name, alert_level, alert_title,
           alert_message, channels_used, current_spend, monthly_limit, spend_pct)
           VALUES (1, 'Global Budget', 'warning', 'Spending at 85%',
           'Global monthly spend has reached 85% of the 100 RMB limit',
           '["console"]', ?, 100.0, 85.0)""",
        (global_spend * 0.85,)
    )

    # ── Model Router Log (3 entries) ──────────────────────────────────────
    router_entries = [
        ("seed-sess-003", "Write a function to parse JSON", 34, 0.12,
         "deepseek-v4-flash", "low complexity → flash sufficient"),
        ("seed-sess-005", "Design a distributed rate limiter with...", 450, 0.78,
         "deepseek-v4-pro", "high complexity → pro recommended"),
        ("seed-sess-001", "Refactor user service to use async...", 180, 0.45,
         "deepseek-v4-flash", "moderate complexity → flash"),
    ]
    for sid, snippet, plen, score, model, reason in router_entries:
        try:
            db.execute(
                """INSERT INTO model_router_log
                   (session_id, prompt_snippet, prompt_length, complexity_score,
                    selected_model, decision_reason)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (sid, snippet, plen, score, model, reason)
            )
        except Exception:
            pass

    print(f"Seeded: {len(all_sessions)} sessions across 14 days")
    print(f"  Projects: {len(PROJECTS)}")
    print(f"  Models: {len(MODELS)}")
    print(f"  Daily aggregates: 14")
    print(f"  Budgets: 2")
    print(f"  Alerts: 1")
    print(f"  Optimization rules: 8 (built-in)")
    print(f"  Optimization log entries: {len(opt_templates)}")
    print(f"  Router decisions: {len(router_entries)}")
    print("Done!")


if __name__ == "__main__":
    seed()
