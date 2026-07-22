"""会话费用、Token 和工具使用的统计异常检测。

使用 Z-score、IQR 和移动平均方法。需要至少 5 个数据点。
"""

from datetime import datetime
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


# ── Daily Trend Anomaly Detection (NEW) ───────────────────────────────────────


def _get_day_of_week(date_str: str) -> int:
    """从日期字符串获取星期几（0=周一，6=周日）。"""
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        try:
            dt = datetime.strptime(date_str.split("T")[0], "%Y-%m-%d")
        except (ValueError, TypeError):
            return 0
    return dt.weekday()


def _is_weekend(date_str: str) -> bool:
    """判断日期是否为周末（周六或周日）。"""
    return _get_day_of_week(date_str) >= 5


def _analyze_daily_contributors(db: Database, date_str: str) -> list[dict]:
    """分析指定日期哪些项目/模型贡献了主要费用。"""
    rows = db.fetch_all(
        """
        SELECT cs.project_name, cs.model,
               SUM(cs.total_cost_rmb) as total_cost,
               COUNT(*) as session_count
        FROM cost_summaries cs
        WHERE DATE(cs.created_at) = DATE(?)
        GROUP BY cs.project_name, cs.model
        ORDER BY total_cost DESC
        LIMIT 10
        """,
        (date_str,),
    )

    contributors = []
    total_day_cost = sum(float(r["total_cost"]) for r in rows) if rows else 0

    for row in rows:
        cost = float(row["total_cost"])
        percentage = (cost / total_day_cost * 100) if total_day_cost > 0 else 0
        contributors.append({
            "project": row["project_name"] or "unknown",
            "model": row["model"] or "unknown",
            "cost": round(cost, 4),
            "session_count": row["session_count"],
            "percentage": round(percentage, 1),
        })

    return contributors


def detect_daily_cost_anomalies(
    db: Database,
    iqr_multiplier: float = 2.0,
    spike_threshold: float = 2.5,
    drop_threshold: float = 0.3,
    window_days: int = 30,
) -> dict:
    """检测每日费用趋势异常。

    能力：
    - 分别学习工作日/周末基线模式
    - 检测突增（某天费用远高于近期平均）
    - 检测骤降（某天费用骤降到接近零）
    - 使用 IQR 方法识别离群点
    - 返回根因贡献者（项目/模型/会话数）
    """
    rows = db.fetch_all(
        """
        SELECT date, total_cost_rmb, total_sessions, dominant_model
        FROM daily_aggregates
        ORDER BY date ASC
        LIMIT ?
        """,
        (window_days,),
    )

    if len(rows) < 7:
        return {
            "daily_anomalies": [],
            "total_anomalies": 0,
            "by_severity": {"minor": 0, "moderate": 0, "severe": 0},
            "insufficient_data": True,
        }

    # 分离工作日和周末，学习不同基线
    weekday_costs = []
    weekend_costs = []
    all_data = []

    for row in rows:
        date_str = row["date"]
        cost = float(row["total_cost_rmb"])
        is_weekend = _is_weekend(date_str)
        data_point = {
            "date": date_str,
            "cost": cost,
            "sessions": row["total_sessions"],
            "dominant_model": row["dominant_model"],
            "is_weekend": is_weekend,
        }
        all_data.append(data_point)
        if is_weekend:
            weekend_costs.append(cost)
        else:
            weekday_costs.append(cost)

    # 计算基线
    baseline_weekday = mean(weekday_costs) if weekday_costs else 0
    baseline_weekend = mean(weekend_costs) if weekend_costs else 0
    baseline_overall = mean([r["cost"] for r in all_data])

    # 全局 IQR 边界
    all_costs = [r["cost"] for r in all_data]
    q1, q3, iqr = _iqr(all_costs)
    upper_bound = q3 + iqr_multiplier * iqr
    lower_bound = max(0, q1 - iqr_multiplier * iqr)

    anomalies = []

    # 从第 7 天开始检测，前面用于建立基线
    for i in range(7, len(all_data)):
        current = all_data[i]
        current_cost = current["cost"]
        prev_window = all_data[max(0, i - 14) : i]
        prev_costs = [d["cost"] for d in prev_window]
        avg_prev = mean(prev_costs) if prev_costs else baseline_overall

        # 使用对应类型（工作日/周末）的基线
        if current["is_weekend"]:
            baseline = baseline_weekend if baseline_weekend > 0 else baseline_overall
        else:
            baseline = baseline_weekday if baseline_weekday > 0 else baseline_overall

        anomaly_type = None
        severity = "minor"
        score = 0.0

        # 突增检测
        if avg_prev > 0 and current_cost > spike_threshold * avg_prev:
            anomaly_type = "spike"
            score = current_cost / avg_prev
            if score > 4.0:
                severity = "severe"
            elif score > 3.0:
                severity = "moderate"

        # 骤降检测（仅在近期平均显著大于 0 时触发，避免零噪音）
        elif avg_prev > 0.1 and current_cost < drop_threshold * avg_prev:
            anomaly_type = "drop"
            score = avg_prev / max(current_cost, 0.01)
            if score > 5.0:
                severity = "severe"
            elif score > 3.0:
                severity = "moderate"

        # IQR 离群点检测
        elif current_cost > upper_bound or (current_cost < lower_bound and current_cost > 0):
            anomaly_type = "iqr_outlier"
            if current_cost > upper_bound:
                score = (current_cost - q3) / iqr if iqr > 0 else 2.0
            else:
                score = (q1 - current_cost) / iqr if iqr > 0 else 2.0

            if score > 4.0:
                severity = "severe"
            elif score > 2.5:
                severity = "moderate"

        if anomaly_type:
            contributors = _analyze_daily_contributors(db, current["date"])
            anomalies.append({
                "date": current["date"],
                "type": anomaly_type,
                "value": current_cost,
                "baseline": baseline,
                "prev_7day_avg": avg_prev,
                "score": round(score, 2),
                "severity": severity,
                "sessions": current["sessions"],
                "dominant_model": current["dominant_model"],
                "is_weekend": current["is_weekend"],
                "contributors": contributors,
                "method": "daily_trend",
            })

    by_severity = {"minor": 0, "moderate": 0, "severe": 0}
    for a in anomalies:
        by_severity[a["severity"]] += 1

    return {
        "daily_anomalies": anomalies,
        "total_anomalies": len(anomalies),
        "by_severity": by_severity,
        "baseline": {
            "weekday": round(baseline_weekday, 4),
            "weekend": round(baseline_weekend, 4),
            "overall": round(baseline_overall, 4),
        },
        "iqr_bounds": {
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "lower": round(lower_bound, 4),
            "upper": round(upper_bound, 4),
        },
        "insufficient_data": False,
    }


def detect_daily_spike_anomaly(db: Database, lookback_days: int = 14) -> dict:
    """专门检测用户观察到的模式：某天费用突增，次日骤降到接近零。"""
    rows = db.fetch_all(
        """
        SELECT date, total_cost_rmb, total_sessions
        FROM daily_aggregates
        ORDER BY date DESC
        LIMIT ?
        """,
        (lookback_days + 2,),
    )

    if len(rows) < 3:
        return {"detected": False}

    rows_reversed = list(reversed(rows))

    for i in range(len(rows_reversed) - 2):
        day1 = rows_reversed[i]
        day2 = rows_reversed[i + 1]
        day3 = rows_reversed[i + 2]

        cost1 = float(day1["total_cost_rmb"])
        cost2 = float(day2["total_cost_rmb"])
        cost3 = float(day3["total_cost_rmb"])

        if cost2 > 0:
            spike_ratio = cost2 / max(cost1, 0.01)
            drop_ratio = cost3 / max(cost2, 0.01)

            if spike_ratio > 2.0 and drop_ratio < 0.5 and cost2 > 0.5:
                contributors = _analyze_daily_contributors(db, day2["date"])
                return {
                    "detected": True,
                    "spike_date": day2["date"],
                    "drop_date": day3["date"],
                    "spike_cost": round(cost2, 4),
                    "drop_cost": round(cost3, 4),
                    "spike_ratio": round(spike_ratio, 2),
                    "drop_ratio": round(drop_ratio, 2),
                    "severity": "severe" if spike_ratio > 4.0 else "moderate",
                    "contributors": contributors,
                    "sessions_on_spike_day": day2["total_sessions"],
                }

    return {"detected": False}


def detect_anomalies_with_daily(
    db: Database,
    threshold: float | None = None,
    window_days: int | None = None,
) -> dict:
    """组合检测器：同时返回会话级和日级异常，推荐 Dashboard 使用。"""
    opt_config = get_optimization_config()
    effective_window = window_days if window_days is not None else opt_config["learning_window_days"]

    session_anomalies = detect_anomalies_ensemble(db, threshold, window_days)
    daily_anomalies = detect_daily_cost_anomalies(db, window_days=effective_window)
    spike_pattern = detect_daily_spike_anomaly(db)

    return {
        "session_anomalies": session_anomalies,
        "daily_anomalies": daily_anomalies,
        "spike_pattern": spike_pattern,
        "total_anomalies": (
            session_anomalies.get("total_anomalies", 0)
            + daily_anomalies.get("total_anomalies", 0)
        ),
        "has_severe_anomalies": (
            session_anomalies.get("by_severity", {}).get("severe", 0) > 0
            or daily_anomalies.get("by_severity", {}).get("severe", 0) > 0
            or (
                spike_pattern.get("detected", False)
                and spike_pattern.get("severity") == "severe"
            )
        ),
    }


# ── Unified dispatch ─────────────────────────────────────────────────────────

def detect_anomalies(db: Database, method: str = "zscore",
                     threshold: float | None = None,
                     window_days: int | None = None) -> dict:
    """Unified anomaly detection dispatcher.

    method in {zscore, iqr, moving_avg, ensemble, daily, combined}.
    """
    opt_config = get_optimization_config()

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
    elif method == "daily":
        effective_window = window_days if window_days is not None else opt_config["learning_window_days"]
        daily_result = detect_daily_cost_anomalies(db, window_days=effective_window)
        return {
            "cost_anomalies": [],
            "token_anomalies": [],
            "tool_anomalies": [],
            "daily_anomalies": daily_result.get("daily_anomalies", []),
            "total_anomalies": daily_result.get("total_anomalies", 0),
            "unique_sessions": 0,
            "by_severity": daily_result.get(
                "by_severity", {"minor": 0, "moderate": 0, "severe": 0}
            ),
            "baseline": daily_result.get("baseline"),
            "insufficient_data": daily_result.get("insufficient_data", False),
        }
    elif method == "combined":
        return detect_anomalies_with_daily(db, threshold, window_days)
    else:  # zscore (default, backward compatible)
        return detect_all_anomalies(db, threshold, window_days)
