"""会话费用、Token 和工具使用的统计异常检测。

使用 Z-score、IQR 和移动平均方法。需要至少 5 个数据点。
"""

from statistics import mean, median, stdev
from typing import Any

from src.analysis.settings_loader import get_advanced_analytics_config, get_optimization_config
from src.core.database import Database


def _zscore(values: list[float]) -> list[float]:
    """Compute z-scores for a list of values. Returns [0.0]*N if variance is zero."""
    if len(values) < 2:
        return [0.0] * len(values)
    mu = mean(values)
    sigma = stdev(values)
    if sigma == 0:
        return [0.0] * len(values)
    return [(v - mu) / sigma for v in values]


def _iqr(values: list[float]) -> tuple[float, float, float]:
    """Compute Q1, Q3, IQR for a list of values."""
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    q1 = median(sorted_vals[:n // 2])
    if n % 2 == 0:
        q3 = median(sorted_vals[n // 2:])
    else:
        q3 = median(sorted_vals[n // 2 + 1:])
    iqr = q3 - q1
    return q1, q3, iqr


def score_anomaly_severity(value: float, mean_val: float, std_val: float) -> str:
    """Score anomaly severity based on deviation magnitude.

    - minor: 2.5σ < z <= 3.5σ
    - moderate: 3.5σ < z <= 5.0σ
    - severe: z > 5.0σ
    """
    if std_val == 0:
        return "minor"
    z = abs(value - mean_val) / std_val
    if z > 5.0:
        return "severe"
    elif z > 3.5:
        return "moderate"
    return "minor"


def _score_iqr_severity(value: float, q1: float, q3: float, iqr: float) -> str:
    """Score severity using IQR multiplier thresholds."""
    if iqr == 0:
        return "minor"
    if value > q3 + 4.0 * iqr:
        return "severe"
    elif value > q3 + 2.5 * iqr:
        return "moderate"
    return "minor"


# ── Original z-score detectors (unchanged signatures) ────────────────────────

def detect_cost_anomalies(db: Database, threshold: float | None = None,
                          window_days: int | None = None) -> list[dict]:
    """Find sessions with anomalously high cost (z-score > threshold)."""
    opt_config = get_optimization_config()
    threshold = threshold or opt_config["anomaly_zscore_threshold"]
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, total_cost_rmb, total_input_tokens, total_output_tokens
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < 5:
        return []

    costs = [r["total_cost_rmb"] for r in rows]
    zs = _zscore(costs)
    mu = mean(costs)
    sigma = stdev(costs) if len(costs) > 1 else 0

    anomalies = []
    for i, z in enumerate(zs):
        if z > threshold:
            anomalies.append({
                "session_id": rows[i]["session_id"],
                "metric": "cost",
                "value": rows[i]["total_cost_rmb"],
                "score": round(z, 3),
                "mean": round(mu, 6),
                "threshold_z": threshold,
                "tokens": rows[i]["total_input_tokens"] + rows[i]["total_output_tokens"],
                "method": "zscore",
                "severity": score_anomaly_severity(rows[i]["total_cost_rmb"], mu, sigma),
            })
    return anomalies


def detect_token_anomalies(db: Database, threshold: float | None = None,
                           window_days: int | None = None) -> list[dict]:
    """Find sessions with anomalously high token usage."""
    opt_config = get_optimization_config()
    threshold = threshold or opt_config["anomaly_zscore_threshold"]
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, total_input_tokens, total_output_tokens, total_cost_rmb
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < 5:
        return []

    totals = [r["total_input_tokens"] + r["total_output_tokens"] for r in rows]
    zs = _zscore(totals)
    mu = mean(totals)
    sigma = stdev(totals) if len(totals) > 1 else 0

    anomalies = []
    for i, z in enumerate(zs):
        if z > threshold:
            anomalies.append({
                "session_id": rows[i]["session_id"],
                "metric": "tokens",
                "value": totals[i],
                "score": round(z, 3),
                "mean": round(mu, 0),
                "threshold_z": threshold,
                "cost_rmb": rows[i]["total_cost_rmb"],
                "method": "zscore",
                "severity": score_anomaly_severity(totals[i], mu, sigma),
            })
    return anomalies


def detect_tool_anomalies(db: Database, threshold: float | None = None,
                          window_days: int | None = None) -> list[dict]:
    """Find sessions with anomalously many tool calls."""
    opt_config = get_optimization_config()
    threshold = threshold or opt_config["anomaly_zscore_threshold"]
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, tool_calls_count, total_input_tokens, total_output_tokens,
               total_cost_rmb
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < 5:
        return []

    counts = [r["tool_calls_count"] for r in rows]
    zs = _zscore(counts)
    mu = mean(counts)
    sigma = stdev(counts) if len(counts) > 1 else 0

    anomalies = []
    for i, z in enumerate(zs):
        if z > threshold:
            anomalies.append({
                "session_id": rows[i]["session_id"],
                "metric": "tool_calls",
                "value": counts[i],
                "score": round(z, 3),
                "mean": round(mu, 1),
                "threshold_z": threshold,
                "cost_rmb": rows[i]["total_cost_rmb"],
                "method": "zscore",
                "severity": score_anomaly_severity(counts[i], mu, sigma),
            })
    return anomalies


def detect_all_anomalies(db: Database, threshold: float | None = None,
                         window_days: int | None = None) -> dict:
    """Run all anomaly detectors (zscore). Returns aggregated results with summary."""
    cost_anomalies = detect_cost_anomalies(db, threshold, window_days)
    token_anomalies = detect_token_anomalies(db, threshold, window_days)
    tool_anomalies = detect_tool_anomalies(db, threshold, window_days)

    return {
        "cost_anomalies": cost_anomalies,
        "token_anomalies": token_anomalies,
        "tool_anomalies": tool_anomalies,
        "total_anomalies": len(cost_anomalies) + len(token_anomalies) + len(tool_anomalies),
        "unique_sessions": len({
            a["session_id"] for a in cost_anomalies + token_anomalies + tool_anomalies
        }),
    }


# ── IQR-based detectors ──────────────────────────────────────────────────────

def detect_cost_anomalies_iqr(db: Database, multiplier: float = 1.5,
                               window_days: int | None = None) -> list[dict]:
    """IQR-based cost anomaly detection."""
    opt_config = get_optimization_config()
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, total_cost_rmb, total_input_tokens, total_output_tokens
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < 5:
        return []

    costs = [r["total_cost_rmb"] for r in rows]
    q1, q3, iqr_val = _iqr(costs)
    upper_bound = q3 + multiplier * iqr_val

    anomalies = []
    for i, row in enumerate(rows):
        if costs[i] > upper_bound:
            anomalies.append({
                "session_id": row["session_id"],
                "metric": "cost",
                "value": costs[i],
                "score": round((costs[i] - q3) / iqr_val, 3) if iqr_val > 0 else 0.0,
                "mean": round(mean(costs), 6),
                "method": "iqr",
                "severity": _score_iqr_severity(costs[i], q1, q3, iqr_val),
                "iqr": round(iqr_val, 6),
                "q1": round(q1, 6),
                "q3": round(q3, 6),
                "cost_rmb": row["total_cost_rmb"],
                "tokens": row["total_input_tokens"] + row["total_output_tokens"],
            })
    return anomalies


def detect_token_anomalies_iqr(db: Database, multiplier: float = 1.5,
                                window_days: int | None = None) -> list[dict]:
    """IQR-based token anomaly detection."""
    opt_config = get_optimization_config()
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, total_input_tokens, total_output_tokens, total_cost_rmb
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < 5:
        return []

    totals = [r["total_input_tokens"] + r["total_output_tokens"] for r in rows]
    q1, q3, iqr_val = _iqr(totals)
    upper_bound = q3 + multiplier * iqr_val

    anomalies = []
    for i, row in enumerate(rows):
        if totals[i] > upper_bound:
            anomalies.append({
                "session_id": row["session_id"],
                "metric": "tokens",
                "value": totals[i],
                "score": round((totals[i] - q3) / iqr_val, 3) if iqr_val > 0 else 0.0,
                "mean": round(mean(totals), 0),
                "method": "iqr",
                "severity": _score_iqr_severity(totals[i], q1, q3, iqr_val),
                "iqr": round(iqr_val, 0),
                "q1": round(q1, 0),
                "q3": round(q3, 0),
                "cost_rmb": row["total_cost_rmb"],
            })
    return anomalies


def detect_tool_anomalies_iqr(db: Database, multiplier: float = 1.5,
                               window_days: int | None = None) -> list[dict]:
    """IQR-based tool call anomaly detection."""
    opt_config = get_optimization_config()
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, tool_calls_count, total_cost_rmb
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < 5:
        return []

    counts = [r["tool_calls_count"] for r in rows]
    q1, q3, iqr_val = _iqr(counts)
    upper_bound = q3 + multiplier * iqr_val

    anomalies = []
    for i, row in enumerate(rows):
        if counts[i] > upper_bound:
            anomalies.append({
                "session_id": row["session_id"],
                "metric": "tool_calls",
                "value": counts[i],
                "score": round((counts[i] - q3) / iqr_val, 3) if iqr_val > 0 else 0.0,
                "mean": round(mean(counts), 1),
                "method": "iqr",
                "severity": _score_iqr_severity(counts[i], q1, q3, iqr_val),
                "iqr": round(iqr_val, 1),
                "q1": round(q1, 1),
                "q3": round(q3, 1),
                "cost_rmb": row["total_cost_rmb"],
            })
    return anomalies


# ── Moving average deviation detectors ───────────────────────────────────────

def detect_cost_anomalies_moving_avg(db: Database, window: int = 7,
                                      deviation_factor: float = 2.0,
                                      window_days: int | None = None) -> list[dict]:
    """Flag sessions where cost deviates significantly from N-day moving average."""
    opt_config = get_optimization_config()
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, total_cost_rmb, total_input_tokens, total_output_tokens,
               created_at
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < window + 2:
        return []

    costs = [r["total_cost_rmb"] for r in rows]
    anomalies = []

    for i in range(len(costs) - window):
        ma = mean(costs[i + 1:i + 1 + window])
        deviations = [abs(costs[j] - mean(costs[j + 1:j + 1 + window]))
                      for j in range(len(costs) - window)]
        avg_dev = mean(deviations) if deviations else 0
        if avg_dev == 0:
            continue
        if abs(costs[i] - ma) > deviation_factor * avg_dev:
            anomalies.append({
                "session_id": rows[i]["session_id"],
                "metric": "cost",
                "value": costs[i],
                "score": round(abs(costs[i] - ma) / avg_dev, 3),
                "mean": round(ma, 6),
                "method": "moving_avg",
                "severity": "severe" if abs(costs[i] - ma) > 3 * avg_dev else
                           ("moderate" if abs(costs[i] - ma) > 2 * avg_dev else "minor"),
                "moving_avg": round(ma, 6),
                "cost_rmb": rows[i]["total_cost_rmb"],
                "tokens": rows[i]["total_input_tokens"] + rows[i]["total_output_tokens"],
            })
    return anomalies


def detect_token_anomalies_moving_avg(db: Database, window: int = 7,
                                       deviation_factor: float = 2.0,
                                       window_days: int | None = None) -> list[dict]:
    """Flag sessions where token usage deviates significantly from N-day moving average."""
    opt_config = get_optimization_config()
    window_days = window_days or opt_config["learning_window_days"]

    rows = db.fetch_all("""
        SELECT session_id, total_input_tokens, total_output_tokens, total_cost_rmb,
               created_at
        FROM cost_summaries
        ORDER BY created_at DESC
        LIMIT ?
    """, (window_days * 10,))

    if len(rows) < window + 2:
        return []

    totals = [r["total_input_tokens"] + r["total_output_tokens"] for r in rows]
    anomalies = []

    for i in range(len(totals) - window):
        ma = mean(totals[i + 1:i + 1 + window])
        deviations = [abs(totals[j] - mean(totals[j + 1:j + 1 + window]))
                      for j in range(len(totals) - window)]
        avg_dev = mean(deviations) if deviations else 0
        if avg_dev == 0:
            continue
        if abs(totals[i] - ma) > deviation_factor * avg_dev:
            anomalies.append({
                "session_id": rows[i]["session_id"],
                "metric": "tokens",
                "value": totals[i],
                "score": round(abs(totals[i] - ma) / avg_dev, 3),
                "mean": round(ma, 0),
                "method": "moving_avg",
                "severity": "severe" if abs(totals[i] - ma) > 3 * avg_dev else
                           ("moderate" if abs(totals[i] - ma) > 2 * avg_dev else "minor"),
                "moving_avg": round(ma, 0),
                "cost_rmb": rows[i]["total_cost_rmb"],
            })
    return anomalies


# ── Ensemble anomaly detection ───────────────────────────────────────────────

def detect_anomalies_ensemble(db: Database, threshold: float | None = None,
                               window_days: int | None = None,
                               min_methods: int = 2) -> dict:
    """Combine z-score + IQR signals. Session flagged if >= min_methods agree."""
    aa_config = get_advanced_analytics_config()
    min_methods = min_methods or aa_config["anomaly_detection"]["ensemble_min_methods"]

    zscore_results = detect_all_anomalies(db, threshold, window_days)
    iqr_cost = detect_cost_anomalies_iqr(db, window_days=window_days)
    iqr_token = detect_token_anomalies_iqr(db, window_days=window_days)
    iqr_tool = detect_tool_anomalies_iqr(db, window_days=window_days)

    session_methods: dict[str, Any] = {}
    session_details: dict[str, Any] = {}

    for a in zscore_results["cost_anomalies"]:
        _record_ensemble(a["session_id"], "cost", a, session_methods, session_details)
    for a in zscore_results["token_anomalies"]:
        _record_ensemble(a["session_id"], "tokens", a, session_methods, session_details)
    for a in zscore_results["tool_anomalies"]:
        _record_ensemble(a["session_id"], "tool_calls", a, session_methods, session_details)

    for a in iqr_cost:
        _record_ensemble(a["session_id"], "cost", a, session_methods, session_details)
    for a in iqr_token:
        _record_ensemble(a["session_id"], "tokens", a, session_methods, session_details)
    for a in iqr_tool:
        _record_ensemble(a["session_id"], "tool_calls", a, session_methods, session_details)

    confirmed = []
    for sid, methods in session_methods.items():
        if len(methods) >= min_methods:
            details = session_details[sid]
            methods_used = sorted(methods)
            sevs = {"minor": 0, "moderate": 1, "severe": 2}
            worst_sev = max(details.get("severities", ["minor"]), key=lambda s: sevs.get(s, 0))
            confirmed.append({
                "session_id": sid,
                "metric": details.get("metric", "cost"),
                "value": details.get("value", 0),
                "score": len(methods_used),
                "mean": details.get("mean", 0),
                "method": "ensemble",
                "severity": worst_sev,
                "methods_agreed": methods_used,
                "cost_rmb": details.get("cost_rmb"),
                "tokens": details.get("tokens"),
            })

    by_severity = {"minor": 0, "moderate": 0, "severe": 0}
    for a in confirmed:
        by_severity[a["severity"]] += 1

    return {
        "cost_anomalies": [a for a in confirmed if a["metric"] == "cost"],
        "token_anomalies": [a for a in confirmed if a["metric"] == "tokens"],
        "tool_anomalies": [a for a in confirmed if a["metric"] == "tool_calls"],
        "total_anomalies": len(confirmed),
        "unique_sessions": len({a["session_id"] for a in confirmed}),
        "by_severity": by_severity,
    }


def _record_ensemble(session_id, metric, anomaly, session_methods, session_details):
    """Record one method's vote for ensemble detection."""
    if session_id not in session_methods:
        session_methods[session_id] = set()
        session_details[session_id] = {
            "metric": metric, "value": anomaly["value"], "mean": anomaly["mean"],
            "cost_rmb": anomaly.get("cost_rmb"), "tokens": anomaly.get("tokens"),
            "severities": [],
        }
    session_methods[session_id].add(anomaly["method"])
    session_details[session_id]["severities"].append(anomaly["severity"])


# ── Unified dispatch ─────────────────────────────────────────────────────────

def detect_anomalies(db: Database, method: str = "zscore",
                     threshold: float | None = None,
                     window_days: int | None = None) -> dict:
    """Unified anomaly detection dispatcher.

    method in {zscore, iqr, moving_avg, ensemble}.
    """
    if method == "iqr":
        cost = detect_cost_anomalies_iqr(db, window_days=window_days)
        token = detect_token_anomalies_iqr(db, window_days=window_days)
        tool = detect_tool_anomalies_iqr(db, window_days=window_days)
        return {
            "cost_anomalies": cost, "token_anomalies": token,
            "tool_anomalies": tool,
            "total_anomalies": len(cost) + len(token) + len(tool),
            "unique_sessions": len({a["session_id"] for a in cost + token + tool}),
        }
    elif method == "moving_avg":
        cost = detect_cost_anomalies_moving_avg(db, window_days=window_days)
        token = detect_token_anomalies_moving_avg(db, window_days=window_days)
        return {
            "cost_anomalies": cost, "token_anomalies": token,
            "tool_anomalies": [],
            "total_anomalies": len(cost) + len(token),
            "unique_sessions": len({a["session_id"] for a in cost + token}),
        }
    elif method == "ensemble":
        return detect_anomalies_ensemble(db, threshold, window_days)
    else:  # zscore (default, backward compatible)
        return detect_all_anomalies(db, threshold, window_days)
