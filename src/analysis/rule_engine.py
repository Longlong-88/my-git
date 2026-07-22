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
            "pattern_key": _sql_pattern_key(rule),
            "pattern_params": _sql_pattern_params(rule, dict(row), threshold),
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
            "detected_pattern": f"Pro 模型用于 {row['tool_calls_count']} 次工具调用 — 可能为简单任务（阈值: ≤3 次工具调用）",
            "pattern_key": "pro_model_simple_task",
            "pattern_params": {"tool_calls_count": row["tool_calls_count"], "threshold": 3},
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
            "detected_pattern": f"缓存命中率仅 {ratio:.2%}（阈值: {rule['threshold']:.0%}）",
            "pattern_key": "cache_miss_low",
            "pattern_params": {"ratio": round(ratio, 4), "ratio_pct": f"{ratio:.2%}", "threshold_pct": f"{rule['threshold']:.0%}"},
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
            "detected_pattern": f"只读会话使用了 {row['model']} — 可切换为本地模型",
            "pattern_key": "read_only_session_waste",
            "pattern_params": {"model": row["model"]},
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
            "detected_pattern": f"'{row['tool_name']}' 被调用了 {row['cnt']} 次 — 存在重复模式",
            "pattern_key": "repetition_detected",
            "pattern_params": {"tool_name": row["tool_name"], "count": row["cnt"]},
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
            "detected_pattern": f"会话开始于 {dt.strftime('%H:%M')}，不在业务时段内（9:00-18:00）",
            "pattern_key": "off_peak_session",
            "pattern_params": {"time_str": dt.strftime("%H:%M")},
            "affected_tokens": 0,
            "potential_savings_rmb": 0.0,
        })
    return findings


def _describe_sql_violation(rule, row, threshold):
    """为基于 SQL 的规则违规生成人类可读的描述。"""
    rule_name = rule.get("rule_name", "")
    row_keys = row.keys()
    tokens = row["input_tokens"] if "input_tokens" in row_keys else 0
    count = row["tool_calls_count"] if "tool_calls_count" in row_keys else 0
    if "OverlongPrompts" in rule_name:
        return f"输入 Token 数（{tokens}）超过 {int(threshold)} 阈值"
    elif "LargeContext" in rule_name:
        return f"上下文大小（{tokens}）超过 {int(threshold)} tokens — 请运行 /compact"
    elif "ToolOveruse" in rule_name:
        return f"工具调用次数（{count}）超过 {int(threshold)} 阈值"
    # 自定义规则：使用建议文本作为模式描述
    suggestion = rule.get("suggestion", "")
    if suggestion:
        return suggestion
    return f"超过阈值（{int(threshold)}）"


def _estimate_savings(rule, affected_tokens, threshold=0.0):
    """Estimate potential savings for SQL-detected violations.

    使用保守的 API 均价 ¥1.0/1K tokens（含折扣后的 deepseek-v4 系列均价）。
    savings = affected_tokens * savings_ratio * price_per_1k / 1000
    """
    AVG_PRICE_PER_1K = 1.0  # RMB，deepseek-v4 系列折扣后均价
    rule_name = rule.get("rule_name", "")
    if "OverlongPrompts" in rule_name or "LargeContext" in rule_name:
        savings_ratio = 0.5
    elif "ToolOveruse" in rule_name:
        savings_ratio = 0.1
    else:
        savings_ratio = 0.2
    return round(affected_tokens * savings_ratio * AVG_PRICE_PER_1K / 1000, 6)


def _sql_pattern_key(rule: dict) -> str:
    """Return the i18n pattern key for a SQL-based rule violation."""
    rule_name = rule.get("rule_name", "")
    if "OverlongPrompts" in rule_name:
        return "overlong_prompts"
    elif "LargeContext" in rule_name:
        return "large_context"
    elif "ToolOveruse" in rule_name:
        return "tool_overuse"
    return "threshold_exceeded"


def _sql_pattern_params(rule: dict, row: dict, threshold: float) -> dict:
    """Return the i18n pattern params for a SQL-based rule violation."""
    row_keys = row.keys()
    tokens = row["input_tokens"] if "input_tokens" in row_keys else 0
    count = row["tool_calls_count"] if "tool_calls_count" in row_keys else 0
    return {"tokens": tokens, "count": count, "threshold": int(threshold)}


def validate_rule_sql(condition_sql: str) -> tuple[bool, str]:
    """Validate a condition_sql for safety — 白名单模式。

    仅允许 SELECT 语句查询预定义的安全表，禁止子查询、写操作和敏感表访问。

    Returns:
        (is_valid, error_message)
    """
    import re

    if not condition_sql or not condition_sql.strip():
        return False, "SQL condition cannot be empty"

    stripped = condition_sql.strip()

    # 必须以 SELECT 开头
    if not re.match(r'^\s*SELECT\b', stripped, re.IGNORECASE):
        return False, "SQL must be a SELECT statement"

    upper = stripped.upper()

    # 禁止写操作关键字 (黑名单兜底)
    forbidden = [
        "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
        "TRUNCATE", "ATTACH", "DETACH", "PRAGMA", "REPLACE",
        "GRANT", "REVOKE", "VACUUM", "REINDEX",
    ]
    for kw in forbidden:
        if re.search(r'\b' + kw + r'\b', upper):
            return False, f"关键字 {kw} 不被允许, 仅允许 SELECT 查询"

    # 禁止子查询 — 防止通过子查询访问敏感表
    if re.search(r'\bSELECT\b.*\bSELECT\b', upper, re.DOTALL):
        return False, "子查询不被允许, 仅允许单层 SELECT"

    # 禁止分号 — 防止语句堆叠
    if ";" in stripped.rstrip(";"):
        return False, "分号不被允许"

    # 白名单 — 仅允许查询以下安全表
    allowed_tables = {"cost_summaries", "sessions", "daily_aggregates"}
    table_pattern = r'(?:FROM|JOIN)\s+(\w+)'
    found_tables = re.findall(table_pattern, upper)
    if not found_tables:
        return False, "查询必须包含 FROM 子句"
    for table in found_tables:
        if table not in {t.upper() for t in allowed_tables}:
            return False, f"表 '{table}' 不在允许列表中, 仅允许: {', '.join(allowed_tables)}"

    # 必须查询 session_id 列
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
            "pattern_key": finding.get("pattern_key", ""),
            "pattern_params": finding.get("pattern_params", {}),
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
