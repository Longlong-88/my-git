"""Seed database with predictable E2E test data.

Usage:
    python scripts/seed_e2e_data.py [--db-path /tmp/e2e_test.db]

Creates:
    - Test user (e2e@test.com / TestPass123!)
    - 3 sessions + 5 cost summaries across 3 projects
    - 2 budgets
    - 3 optimization rules
"""

import argparse
import datetime
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def seed(db_path: str) -> None:
    os.environ["COST_CONTROL_DB_PATH"] = db_path

    from src.core.database import get_db, reset_db

    reset_db()

    import src.data.models  # noqa: F401
    from src.data.engine import get_session

    session = get_session()
    try:
        from src.data.base import Base

        Base.metadata.create_all(session.get_bind())
    finally:
        session.close()

    db = get_db()
    now = datetime.datetime.now(datetime.UTC)

    # Seed sessions (FK dependency for cost_summaries)
    projects = ["e2e-project-alpha", "e2e-project-beta", "e2e-project-gamma"]
    models = ["claude-sonnet-4-6", "claude-opus-4-7", "deepseek-v4-pro"]
    session_ids = [uuid.uuid4().hex[:12] for _ in range(35)]

    for i, sid in enumerate(session_ids):
        db.execute(
            "INSERT INTO sessions (id, project_name, model_used, status, started_at) "
            "VALUES (?, ?, ?, 'completed', ?)",
            (
                sid,
                projects[i % 3],
                models[i % 3],
                (now - datetime.timedelta(hours=i * 2 + 1)).isoformat(),
            ),
        )

    # Seed cost_summaries
    for i, sid in enumerate(session_ids):
        ts = (now - datetime.timedelta(hours=i * 2)).isoformat()
        db.execute(
            "INSERT INTO cost_summaries "
            "(session_id, project_name, model, total_cost_rmb, "
            " total_input_tokens, total_output_tokens, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                sid,
                projects[i % 3],
                models[i % 3],
                round(0.50 + i * 0.15, 4),
                1000 + i * 500,
                800 + i * 300,
                ts,
            ),
        )

    # Seed budgets
    budget_names = ["E2E Alpha Budget", "E2E Beta Budget"]
    for i, proj in enumerate(projects[:2]):
        db.execute(
            "INSERT INTO budgets (name, project_name, monthly_limit_rmb, warning_pct, "
            " critical_pct, enabled, notification_channels, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, 1, 'console', ?, ?)",
            (
                budget_names[i],
                proj,
                100.0 + i * 50.0,
                80.0,
                100.0,
                now.isoformat(),
                now.isoformat(),
            ),
        )

    # Seed optimization_rules
    rules = [
        ("E2E-rule-1", "auto", "RMB <= 0.90", 0.90, "Routing to cheaper model", "medium", 1),
        ("E2E-rule-2", "suggest", "RMB > 1.00", 1.00, "Limit token count", "high", 1),
        ("E2E-rule-3", "auto", "RMB <= 0.70", 0.70, "Batch API calls", "low", 0),
    ]
    for rule_name, rule_type, condition, threshold, suggestion, severity, enabled in rules:
        db.execute(
            "INSERT INTO optimization_rules (rule_name, rule_type, condition_sql, "
            " threshold, suggestion, severity, enabled, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (rule_name, rule_type, condition, threshold, suggestion, severity, enabled, now.isoformat()),
        )

    # Verify
    row = db.fetch_one("SELECT COUNT(*) as cnt FROM cost_summaries")
    print(f"Seeded {row['cnt']} cost summaries")

    row = db.fetch_one("SELECT COUNT(*) as cnt FROM budgets")
    print(f"Seeded {row['cnt']} budgets")

    row = db.fetch_one("SELECT COUNT(*) as cnt FROM optimization_rules")
    print(f"Seeded {row['cnt']} optimization rules")

    row = db.fetch_one("SELECT COUNT(*) as cnt FROM sessions")
    print(f"Seeded {row['cnt']} sessions")

    print(f"\nTest database ready: {db_path}")
    print("Test user: e2e@test.com / TestPass123! (register via API)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db-path", default="/tmp/e2e_cc.db")
    args = p.parse_args()
    seed(args.db_path)
