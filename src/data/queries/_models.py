"""模型和项目分布查询。"""

import pandas as pd

from src.core.database import Database


def get_model_distribution(db: Database) -> pd.DataFrame:
    """Session count by model for the pie chart."""
    rows = db.fetch_all("""
        SELECT model, COUNT(*) as count, SUM(total_cost_rmb) as total_cost
        FROM cost_summaries
        GROUP BY model
        ORDER BY count DESC
    """)
    if not rows:
        return pd.DataFrame(columns=["model", "count", "total_cost"])
    return pd.DataFrame([{
        "model": r["model"],
        "count": r["count"],
        "total_cost": r["total_cost"],
    } for r in rows])


def get_project_summaries(db: Database) -> pd.DataFrame:
    """Per-project cost and session summary."""
    rows = db.fetch_all("""
        SELECT project_name, project_path, first_session, last_session,
               total_sessions, total_cost_rmb, estimated_cost_saved_rmb
        FROM project_tracking
        ORDER BY total_cost_rmb DESC
    """)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "project": r["project_name"],
        "path": r["project_path"],
        "first_session": r["first_session"],
        "last_session": r["last_session"],
        "sessions": r["total_sessions"],
        "total_cost": r["total_cost_rmb"],
        "cost_saved": r["estimated_cost_saved_rmb"],
    } for r in rows])
