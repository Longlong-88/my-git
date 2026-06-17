"""总览 KPI 查询：聚合指标和缓存命中率。"""


from src.core.database import Database


def get_overview_metrics(db: Database) -> dict:
    """Aggregate KPIs for the overview page."""
    row = db.fetch_one("""
        SELECT
            COALESCE(SUM(total_cost_rmb), 0) AS total_cost,
            COUNT(*) AS total_sessions,
            COALESCE(SUM(total_input_tokens + total_output_tokens), 0) AS total_tokens
        FROM cost_summaries
    """)
    avg_efficiency = 0.0
    if row and row["total_cost"] > 0:
        avg_efficiency = row["total_tokens"] / row["total_cost"]
    return {
        "total_cost_rmb": round(row["total_cost"], 4) if row else 0,
        "total_sessions": row["total_sessions"] if row else 0,
        "total_tokens": row["total_tokens"] if row else 0,
        "avg_tokens_per_rmb": round(avg_efficiency, 0),
    }


def get_cache_hit_rate(db: Database) -> float:
    """Overall cache hit rate across all sessions."""
    row = db.fetch_one("""
        SELECT
            COALESCE(SUM(total_cache_hit_tokens), 0) as cache_hit,
            COALESCE(SUM(total_input_tokens + total_output_tokens), 0) as total
        FROM cost_summaries
    """)
    if not row or row["total"] == 0:
        return 0.0
    hit: float = row["cache_hit"]
    total: float = row["total"]
    return round(hit / (total + hit), 4)
