"""优化规则评估器。

评估 8 条种子优化规则对实时数据库数据的影响，
并在超过阈值时生成优化日志条目。
"""

from datetime import datetime, time
from typing import Any

from src.core.cost_calculator import compare_model_cost
from src.core.database import Database


def evaluate_rule(db: Database, rule: dict) -> list[dict]:
    """Evaluate one rule and return a list of finding dicts (empty if no violations).

    Finding dict: {rule_id, rule_name, session_id, detected_pattern,
                   affected_tokens, potential_savings_rmb}
    """
    rule_name = rule["rule_name"]
    rule_type = rule["rule_type"]
    threshold = rule["threshold"]
    condition_sql = rule.get("condition_sql")

    if condition_sql:
        return _evaluate_sql_rule(db, rule, condition_sql, threshold)
    else:
        return _evaluate_python_rule(db, rule, rule_name, rule_type, threshold)


def _evaluate_sql_rule(db: Database, rule: dict[str, Any], condition_sql: str, threshold: float) -> list[dict[str, Any]]:
    """Execute a condition_sql and return findings for sessions that exceed threshold."""
    findings: list[dict] = []
    # Use parameterized query: if SQL contains ?, substitute with threshold via params
    # to prevent SQL injection when user-defined thresholds are involved
    params: tuple = ()
    if "?" in condition_sql:
        params = (threshold,)
    try:
        rows = db.fetch_all(condition_sql, params)
    except Exception:
        return findings

    for row in rows:
        session_id = row["session_id"]
        affected = (
            row["input_tokens"] if "input_tokens" in row else
            row["total_output_tokens"] if "total_output_tokens" in row else 0  # noqa: SIM401
        )
        findings.append({
            "rule_id": rule["id"],
            "rule_name": rule["rule_name"],
            "session_id": session_id,
            "detected_pattern": _describe_sql_violation(rule, row, threshold),
            "affected_tokens": affected,
            "potential_savings_rmb": _estimate_savings(rule, affected, threshold),
        })
    return findings


def _evaluate_python_rule(db: Database, rule: dict[str, Any], rule_name: str, rule_type: str, threshold: float) -> list[dict[str, Any]]:
    """Evaluate rules that require Python logic (no condition_sql)."""
    if rule_name == "R2_ProModelForSimpleTasks":
        return _eval_pro_for_simple_tasks(db, rule)
    elif rule_name == "R3_CacheMissPattern":
        return _eval_cache_miss(db, rule)
    elif rule_name == "R5_ReadOnlySessionWaste":
        return _eval_read_only_waste(db, rule)
    elif rule_name == "R6_RepetitionDetection":
        return _eval_repetition(db, rule)
    elif rule_name == "R8_OffPeakUsage":
        return _eval_off_peak(db, rule)
    return []


def _eval_pro_for_simple_tasks(db: Database, rule: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect Pro sessions with low complexity (few tools, short)."""
    rows = db.fetch_all("""
        SELECT cs.session_id, cs.total_input_tokens, cs.total_output_tokens,
               cs.tool_calls_count, cs.total_cost_rmb
        FROM cost_summaries cs
        WHERE cs.model = 'deepseek-v4-pro'
          AND cs.tool_calls_count <= 3
    """)
    findings: list[dict[str, Any]] = []
    for row in rows:
        affected = row["total_input_tokens"] + row["total_output_tokens"]
        comparisons = compare_model_cost(row["total_input_tokens"], row["total_output_tokens"])
        flash_cost = next(
            (c["cost_rmb"] for c in comparisons if c["model"] == "deepseek-v4-flash"), 0
        )
        savings = max(0, row["total_cost_rmb"] - flash_cost)
        findings.append({
            "rule_id": rule["id"],
            "rule_name": rule["rule_name"],
            "session_id": row["session_id"],
            "detected_pattern": f"Pro used for {row['tool_calls_count']} tool calls — likely simple task (阈值: ≤3 tools)",
            "affected_tokens": affected,
            "potential_savings_rmb": round(savings, 6),
        })
    return findings


def _eval_cache_miss(db: Database, rule: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect sessions with low cache hit ratio."""
    rows = db.fetch_all("""
        SELECT cs.session_id, cs.total_input_tokens, cs.total_output_tokens,
               cs.total_cache_hit_tokens, cs.total_cost_rmb
        FROM cost_summaries cs
        WHERE cs.total_input_tokens > 0
          AND cs.total_cache_hit_tokens * 1.0 / cs.total_input_tokens < ?
    """, (rule["threshold"],))
    findings: list[dict[str, Any]] = []
    for row in rows:
        affected = row["total_input_tokens"]
        ratio = row["total_cache_hit_tokens"] / max(row["total_input_tokens"], 1)
        savings_est = row["total_cost_rmb"] * 0.15
        findings.append({
            "rule_id": rule["id"],
            "rule_name": rule["rule_name"],
            "session_id": row["session_id"],
            "detected_pattern": f"Cache hit ratio only {ratio:.2%} (threshold: {rule['threshold']:.0%})",
            "affected_tokens": affected,
            "potential_savings_rmb": round(savings_est, 6),
        })
    return findings


def _eval_read_only_waste(db: Database, rule: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect API model sessions with zero tool calls."""
    rows = db.fetch_all("""
        SELECT cs.session_id, cs.model, cs.total_input_tokens, cs.total_output_tokens,
               cs.tool_calls_count, cs.total_cost_rmb
        FROM cost_summaries cs
        WHERE cs.tool_calls_count = 0
          AND cs.model != 'deepseek-8b-local'
    """)
    findings: list[dict[str, Any]] = []
    for row in rows:
        affected = row["total_input_tokens"] + row["total_output_tokens"]
        comparisons = compare_model_cost(row["total_input_tokens"], row["total_output_tokens"])
        local_cost = next(
            (c["cost_rmb"] for c in comparisons if c["model"] == "deepseek-8b-local"), 0
        )
        savings = max(0, row["total_cost_rmb"] - local_cost)
        findings.append({
            "rule_id": rule["id"],
            "rule_name": rule["rule_name"],
            "session_id": row["session_id"],
            "detected_pattern": f"Read-only session using {row['model']} — could use local model",
            "affected_tokens": affected,
            "potential_savings_rmb": round(savings, 6),
        })
    return findings


def _eval_repetition(db: Database, rule: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect sessions with repeated tool call patterns (same tool > N times)."""
    threshold_count = int(rule["threshold"])
    rows = db.fetch_all("""
        SELECT session_id, tool_name, COUNT(*) as cnt
        FROM tool_events
        GROUP BY session_id, tool_name
        HAVING cnt > ?
    """, (threshold_count,))
    findings: list[dict[str, Any]] = []
    seen = set()
    for row in rows:
        session_id = row["session_id"]
        if session_id in seen:
            continue
        seen.add(session_id)
        cs = db.fetch_one(
            "SELECT total_input_tokens, total_output_tokens, total_cost_rmb "
            "FROM cost_summaries WHERE session_id = ?", (session_id,)
        )
        affected = (cs["total_input_tokens"] + cs["total_output_tokens"]) if cs else 0
        savings_est = (cs["total_cost_rmb"] * 0.1) if cs else 0
        findings.append({
            "rule_id": rule["id"],
            "rule_name": rule["rule_name"],
            "session_id": session_id,
            "detected_pattern": f"'{row['tool_name']}' called {row['cnt']} times — repeated pattern",
            "affected_tokens": affected,
            "potential_savings_rmb": round(savings_est, 6),
        })
    return findings


def _eval_off_peak(db: Database, rule: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect sessions started outside business hours (before 9am or after 6pm on weekdays)."""
    rows = db.fetch_all("""
        SELECT id, model_used, started_at FROM sessions
        WHERE started_at IS NOT NULL
    """)
    findings: list[dict[str, Any]] = []
    for row in rows:
        try:
            dt = datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            continue
        if dt.weekday() >= 5:
            continue
        if time(9, 0) <= dt.time() <= time(18, 0):
            continue
        findings.append({
            "rule_id": rule["id"],
            "rule_name": rule["rule_name"],
            "session_id": row["id"],
            "detected_pattern": f"Session started at {dt.strftime('%H:%M')} outside business hours (9:00-18:00)",
            "affected_tokens": 0,
            "potential_savings_rmb": 0.0,
        })
    return findings


def _describe_sql_violation(rule, row, threshold):
    """Generate a human-readable description for SQL-based rule violations."""
    rule_name = rule.get("rule_name", "")
    row_keys = row.keys()
    tokens = row["input_tokens"] if "input_tokens" in row_keys else 0
    count = row["tool_calls_count"] if "tool_calls_count" in row_keys else 0
    if "OverlongPrompts" in rule_name:
        return f"Input tokens ({tokens}) exceeded {int(threshold)} threshold"
    elif "LargeContext" in rule_name:
        return f"Context size ({tokens}) exceeded {int(threshold)} tokens — run /compact"
    elif "ToolOveruse" in rule_name:
        return f"Tool calls ({count}) exceeded {int(threshold)} threshold"
    # Custom rules: use the suggestion text as the pattern description
    suggestion = rule.get("suggestion", "")
    if suggestion:
        return suggestion
    return f"Threshold exceeded ({int(threshold)})"


def _estimate_savings(rule, affected_tokens, threshold=0.0):
    """Estimate potential savings for SQL-detected violations."""
    rule_name = rule.get("rule_name", "")
    if "OverlongPrompts" in rule_name or "LargeContext" in rule_name:
        return round(affected_tokens * 0.5 * 0.002 / 1000, 6)
    elif "ToolOveruse" in rule_name:
        return round(affected_tokens * 0.1 * 0.002 / 1000, 6)
    # Generic: 20% of affected tokens at API rate
    return round(affected_tokens * 0.2 * 0.002 / 1000, 6)


def validate_rule_sql(condition_sql: str) -> tuple[bool, str]:
    """Validate a condition_sql for safety and correctness.

    Returns (is_valid, error_message).
    """
    import re

    if not condition_sql or not condition_sql.strip():
        return False, "SQL condition cannot be empty"

    stripped = condition_sql.strip().upper()
    dangerous = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
                 "TRUNCATE", "ATTACH", "DETACH", "PRAGMA", "REPLACE",
                 "GRANT", "REVOKE", "VACUUM", "REINDEX"]
    for keyword in dangerous:
        if re.search(r'\b' + keyword + r'\b', stripped):
            return False, f"SQL must be SELECT-only; {keyword} is not allowed"

    if "session_id" not in condition_sql.lower():
        return False, "Query must select a 'session_id' column"

    return True, ""


def test_rule(db: Database, rule_data: dict, limit: int = 10) -> dict:
    """Dry-run a rule against the database and return sample findings.

    Does NOT save the rule or log any findings.
    """
    sql = rule_data.get("condition_sql", "")
    valid, error = validate_rule_sql(sql)
    if not valid:
        return {"valid": False, "error": error, "findings": [], "total_violations": 0}

    rule_data.setdefault("id", 0)
    rule_data.setdefault("rule_name", rule_data.get("rule_name", "_test_"))

    findings = _evaluate_sql_rule(
        db, rule_data, sql, rule_data.get("threshold", 0)
    )
    return {
        "valid": True,
        "error": None,
        "findings": findings[:limit],
        "total_violations": len(findings),
    }


def evaluate_all_rules(db: Database) -> list[dict]:
    """Evaluate all enabled optimization rules and return findings."""
    rules = db.fetch_all(
        "SELECT * FROM optimization_rules WHERE enabled = 1 ORDER BY severity DESC"
    )
    all_findings = []
    for rule in rules:
        findings = evaluate_rule(db, dict(rule))
        all_findings.extend(findings)
    return all_findings


def run_analysis_cycle(db: Database) -> dict:
    """Run a full analysis cycle: evaluate all rules, log findings, update timestamps.

    Returns a summary dict with counts by severity.
    """
    findings = evaluate_all_rules(db)

    logged = 0
    for finding in findings:
        db.insert_optimization_log({
            "rule_id": finding["rule_id"],
            "session_id": finding["session_id"],
            "detected_pattern": finding["detected_pattern"],
            "affected_tokens": finding["affected_tokens"],
            "potential_savings_rmb": finding["potential_savings_rmb"],
        })
        logged += 1

    for finding in findings:
        db.execute(
            "UPDATE optimization_rules SET last_triggered = CURRENT_TIMESTAMP WHERE id = ?",
            (finding["rule_id"],)
        )

    high = sum(1 for f in findings if _rule_severity(db, f["rule_id"]) == "high")
    medium = sum(1 for f in findings if _rule_severity(db, f["rule_id"]) == "medium")
    low = sum(1 for f in findings if _rule_severity(db, f["rule_id"]) == "low")
    total_savings = sum(f["potential_savings_rmb"] for f in findings)

    return {
        "total_findings": logged,
        "by_severity": {"high": high, "medium": medium, "low": low},
        "total_potential_savings_rmb": round(total_savings, 6),
        "rules_evaluated": len({f["rule_id"] for f in findings}),
    }


def _rule_severity(db, rule_id):
    row = db.fetch_one("SELECT severity FROM optimization_rules WHERE id = ?", (rule_id,))
    return row["severity"] if row else "medium"


# Canonical mapping from seed rule names to optimization categories.
RULE_CATEGORY_MAP: dict[str, str] = {
    "R1_OverlongPrompts": "token_efficiency",
    "R2_ProModelForSimpleTasks": "model_selection",
    "R3_CacheMissPattern": "cache",
    "R4_ToolOveruse": "code_structure",
    "R5_ReadOnlySessionWaste": "model_selection",
    "R6_RepetitionDetection": "code_structure",
    "R7_LargeContextRetention": "token_efficiency",
    "R8_OffPeakUsage": "usage_pattern",
}


def rule_to_category(rule_name: str) -> str:
    """Return the optimization category for a seed rule name."""
    return RULE_CATEGORY_MAP.get(rule_name, "other")
