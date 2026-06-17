"""模型路由日志查询。"""

import pandas as pd

from src.core.database import Database


def get_router_log(db: Database, limit: int = 50) -> pd.DataFrame:
    """Individual routing decision log entries."""
    rows = db.fetch_all("""
        SELECT id, session_id, prompt_snippet, prompt_length, complexity_score,
               selected_model, decision_reason, would_have_cost_rmb_if_v4,
               actual_estimated_cost_rmb, routed_at
        FROM model_router_log
        ORDER BY routed_at DESC
        LIMIT ?
    """, (limit,))
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "id": r["id"],
        "session_id": r["session_id"],
        "prompt_snippet": r["prompt_snippet"],
        "prompt_length": r["prompt_length"],
        "complexity_score": r["complexity_score"],
        "selected_model": r["selected_model"],
        "decision_reason": r["decision_reason"],
        "pro_cost": r["would_have_cost_rmb_if_v4"],
        "actual_cost": r["actual_estimated_cost_rmb"],
        "routed_at": r["routed_at"],
    } for r in rows])
