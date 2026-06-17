"""根因分析引擎 — 识别费用异常的原因。

分四个阶段运行：
  1. 数据收集：收集异常会话周围的上下文数据
  2. 基于规则的匹配：检查已知的成本激增模式
  3. LLM Deep Analysis (optional): send evidence to LLM for insights
  4. Report Generation: synthesize findings into structured report
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from src.analysis.settings_loader import get_rca_config
from src.core.database import Database

logger = logging.getLogger("cost_control.rca")


# ═══════════════════════════════════════════════════════════════════════════════
# Stage 1: Data Collection
# ═══════════════════════════════════════════════════════════════════════════════


def collect_evidence(
    db: Database, session_ids: list[str], lookback_days: int = 14,
) -> dict[str, Any]:
    """Collect all contextual data for the given sessions."""
    placeholders = ",".join("?" for _ in session_ids)

    sessions = _collect_session_details(db, session_ids, placeholders)
    daily_aggregates = _collect_daily_aggregates(db, lookback_days)
    budget_alerts = _collect_budget_alerts(db, lookback_days)
    tool_stats = _collect_tool_stats(db, session_ids, placeholders)
    model_comparisons = _collect_model_comparisons(db, sessions, lookback_days)
    peer_sessions = _collect_peer_sessions(db, sessions, lookback_days, placeholders)

    return {
        "sessions": sessions,
        "peer_sessions": peer_sessions,
        "daily_aggregates": daily_aggregates,
        "budget_alerts": budget_alerts,
        "tool_stats": tool_stats,
        "model_comparisons": model_comparisons,
    }


def _collect_session_details(
    db: Database, session_ids: list[str], placeholders: str,
) -> list[dict]:
    rows = db.fetch_all(
        f"""SELECT s.id as session_id, s.project_name,
                   COALESCE(cs.model, s.model_used) as model,
                   cs.total_cost_rmb,
                   cs.total_input_tokens + cs.total_output_tokens as total_tokens,
                   cs.tool_calls_count,
                   cs.created_at
            FROM sessions s
            LEFT JOIN cost_summaries cs ON cs.session_id = s.id
            WHERE s.id IN ({placeholders})
            ORDER BY cs.created_at DESC""",
        tuple(session_ids),
    )
    return [dict(r) for r in rows]


def _collect_daily_aggregates(db: Database, lookback_days: int) -> list[dict]:
    rows = db.fetch_all(
        """SELECT date, total_cost_rmb, total_sessions as session_count,
                  total_input_tokens + total_output_tokens as total_tokens
           FROM daily_aggregates
           WHERE date >= DATE('now', '-' || ? || ' days')
           ORDER BY date""",
        (str(lookback_days),),
    )
    return [dict(r) for r in rows]


def _collect_budget_alerts(db: Database, lookback_days: int) -> list[dict]:
    rows = db.fetch_all(
        """SELECT * FROM alert_log
           WHERE triggered_at >= DATETIME('now', '-' || ? || ' days')
           ORDER BY triggered_at DESC LIMIT 20""",
        (str(lookback_days),),
    )
    return [dict(r) for r in rows]


def _collect_tool_stats(
    db: Database, session_ids: list[str], placeholders: str,
) -> dict[str, int]:
    rows = db.fetch_all(
        f"""SELECT tool_name, COUNT(*) as call_count
            FROM tool_events
            WHERE session_id IN ({placeholders})
            GROUP BY tool_name
            ORDER BY call_count DESC""",
        tuple(session_ids),
    )
    return {r["tool_name"]: r["call_count"] for r in rows}


def _collect_model_comparisons(
    db: Database, sessions: list[dict], lookback_days: int,
) -> list[dict]:
    """Compare model used in anomalous sessions vs historical baseline (excluding self)."""
    results = []
    models_seen: set[str] = set()
    session_ids = [s.get("session_id", "") for s in sessions]
    exclude_placeholders = ",".join("?" for _ in session_ids)

    for s in sessions:
        model = s.get("model", "")
        if not model or model in models_seen:
            continue
        models_seen.add(model)
        project = s.get("project_name", "")

        # Historical average cost for this model in this project (excluding anomalous sessions)
        if project and exclude_placeholders:
            params = [project, model, str(lookback_days)] + session_ids
            baseline = db.fetch_one(
                f"""SELECT AVG(cs.total_cost_rmb) as avg_cost, COUNT(*) as cnt
                    FROM cost_summaries cs
                    JOIN sessions s2 ON s2.id = cs.session_id
                    WHERE s2.project_name = ? AND cs.model = ?
                    AND cs.created_at >= DATE('now', '-' || ? || ' days')
                    AND cs.session_id NOT IN ({exclude_placeholders})""",
                tuple(params),
            )
        elif project:
            baseline = db.fetch_one(
                """SELECT AVG(cs.total_cost_rmb) as avg_cost, COUNT(*) as cnt
                   FROM cost_summaries cs
                   JOIN sessions s2 ON s2.id = cs.session_id
                   WHERE s2.project_name = ? AND cs.model = ?
                   AND cs.created_at >= DATE('now', '-' || ? || ' days')""",
                (project, model, str(lookback_days)),
            )
        else:
            baseline = None

        results.append({
            "model": model,
            "project": project,
            "anomaly_avg_cost": s.get("total_cost_rmb", 0),
            "anomaly_tokens": s.get("total_tokens", 0),
            "baseline_avg_cost": baseline["avg_cost"] if baseline else None,
            "baseline_count": baseline["cnt"] if baseline else 0,
        })
    return results


def _collect_peer_sessions(
    db: Database, sessions: list[dict], lookback_days: int, exclude_placeholders: str,
) -> list[dict]:
    """Recent sessions from the same projects (excluding the anomalous ones)."""
    projects = list({s.get("project_name", "") for s in sessions if s.get("project_name")})
    if not projects:
        return []
    proj_placeholders = ",".join("?" for _ in projects)

    session_ids = [s.get("session_id", "") for s in sessions]
    params = list(projects) + session_ids + [str(lookback_days)]

    rows = db.fetch_all(
        f"""SELECT s.id as session_id, s.project_name, cs.model,
                   cs.total_cost_rmb,
                   cs.total_input_tokens + cs.total_output_tokens as total_tokens,
                   cs.tool_calls_count
            FROM sessions s
            JOIN cost_summaries cs ON cs.session_id = s.id
            WHERE s.project_name IN ({proj_placeholders})
              AND s.id NOT IN ({exclude_placeholders})
              AND cs.created_at >= DATE('now', '-' || ? || ' days')
            ORDER BY cs.created_at DESC LIMIT 50""",
        tuple(params),
    )
    return [dict(r) for r in rows]


# ═══════════════════════════════════════════════════════════════════════════════
# Stage 2: Rule-Based Pattern Matching
# ═══════════════════════════════════════════════════════════════════════════════


def check_model_switch_spike(db: Database, evidence: dict) -> dict:
    """Detect if cost spike correlates with switching to a more expensive model."""
    sessions = evidence.get("sessions", [])
    peer_sessions = evidence.get("peer_sessions", [])
    comparisons = evidence.get("model_comparisons", [])

    if not sessions:
        return {"pattern_name": "model_switch_spike", "matched": False, "confidence": 0, "description": ""}

    for comp in comparisons:
        anomaly_cost = comp.get("anomaly_avg_cost", 0)
        baseline_cost = comp.get("baseline_avg_cost") or 0
        if baseline_cost > 0 and anomaly_cost > baseline_cost * 1.5:
            multiplier = anomaly_cost / baseline_cost
            confidence = min(0.5 + (multiplier - 1.5) * 0.2, 0.9)
            return {
                "pattern_name": "model_switch_spike",
                "matched": True,
                "confidence": round(confidence, 2),
                "description": (
                    f"Model {comp['model']} cost {anomaly_cost:.2f} RMB per session "
                    f"vs baseline {baseline_cost:.2f} ({multiplier:.1f}x increase)"
                ),
                "details": {
                    "model": comp["model"],
                    "anomaly_avg_cost": anomaly_cost,
                    "baseline_avg_cost": baseline_cost,
                    "multiplier": round(multiplier, 1),
                },
            }

    # Check if peer sessions use significantly cheaper models
    if peer_sessions:
        anomalous_models = {s.get("model", "") for s in sessions}
        peer_model_costs: dict[str, list] = {}
        for ps in peer_sessions:
            m = ps.get("model", "")
            if m not in anomalous_models:
                peer_model_costs.setdefault(m, []).append(ps.get("total_cost_rmb", 0))

        for pm, costs in peer_model_costs.items():
            if len(costs) >= 1:
                peer_avg = sum(costs) / len(costs)
                anomaly_avg = sum(s.get("total_cost_rmb", 0) for s in sessions) / len(sessions)
                if anomaly_avg > peer_avg * 1.5:
                    return {
                        "pattern_name": "model_switch_spike",
                        "matched": True,
                        "confidence": 0.55,
                        "description": (
                            f"Anomalous model avg {anomaly_avg:.2f} RMB vs "
                            f"peer model '{pm}' avg {peer_avg:.2f} RMB"
                        ),
                        "details": {"cheaper_alternative": pm, "peer_avg_cost": peer_avg},
                    }

    return {"pattern_name": "model_switch_spike", "matched": False, "confidence": 0, "description": ""}


def check_tool_call_anomaly(db: Database, evidence: dict) -> dict:
    """Detect unusual tool call frequency or type."""
    sessions = evidence.get("sessions", [])
    peer_sessions = evidence.get("peer_sessions", [])
    tool_stats = evidence.get("tool_stats", {})

    if not tool_stats:
        return {"pattern_name": "tool_call_anomaly", "matched": False, "confidence": 0, "description": ""}

    total_calls = sum(tool_stats.values())

    # Compute baseline tool calls per session from peer sessions
    if peer_sessions:
        peer_avg_calls = sum(ps.get("tool_calls_count", 0) for ps in peer_sessions) / len(peer_sessions)
    else:
        peer_avg_calls = 10  # default assumption

    anomaly_session_calls = sum(s.get("tool_calls_count", 0) for s in sessions) / len(sessions)

    if peer_avg_calls > 0 and anomaly_session_calls > peer_avg_calls * 3:
        multiplier = anomaly_session_calls / peer_avg_calls
        confidence = min(0.5 + (multiplier - 3) * 0.1, 0.85)
        return {
            "pattern_name": "tool_call_anomaly",
            "matched": True,
            "confidence": round(confidence, 2),
            "description": (
                f"Anomalous sessions avg {anomaly_session_calls:.0f} tool calls "
                f"vs peer baseline {peer_avg_calls:.0f} ({multiplier:.1f}x)"
            ),
            "details": {
                "anomaly_avg_calls": anomaly_session_calls,
                "peer_avg_calls": peer_avg_calls,
                "tool_breakdown": tool_stats,
            },
        }

    # Check for single tool type dominance (>70% of calls)
    if total_calls > 5:
        dominant_tool = max(tool_stats, key=tool_stats.get)
        dominant_pct = tool_stats[dominant_tool] / total_calls
        if dominant_pct > 0.7:
            return {
                "pattern_name": "tool_call_anomaly",
                "matched": True,
                "confidence": 0.4 + dominant_pct * 0.3,
                "description": (
                    f"Tool '{dominant_tool}' accounts for {dominant_pct:.0%} "
                    f"of all tool calls ({tool_stats[dominant_tool]}/{total_calls})"
                ),
                "details": {"dominant_tool": dominant_tool, "percentage": round(dominant_pct, 2)},
            }

    return {"pattern_name": "tool_call_anomaly", "matched": False, "confidence": 0, "description": ""}


def check_token_burst(db: Database, evidence: dict) -> dict:
    """Detect single-session token usage burst relative to project baseline."""
    sessions = evidence.get("sessions", [])
    peer_sessions = evidence.get("peer_sessions", [])

    if not sessions:
        return {"pattern_name": "token_burst", "matched": False, "confidence": 0, "description": ""}

    for s in sessions:
        tokens = s.get("total_tokens", 0) or 0
        if tokens <= 0:
            continue

        # Compute peer baseline
        if peer_sessions:
            peer_tokens = [ps.get("total_tokens", 0) or 0 for ps in peer_sessions]
            peer_avg = sum(peer_tokens) / len(peer_tokens) if peer_tokens else tokens
        else:
            peer_avg = tokens

        if peer_avg > 0 and tokens > peer_avg * 3:
            multiplier = tokens / peer_avg
            confidence = min(0.5 + (multiplier - 3) * 0.1, 0.9)
            return {
                "pattern_name": "token_burst",
                "matched": True,
                "confidence": round(confidence, 2),
                "description": (
                    f"Session {s.get('session_id', '?')} used {tokens:,} tokens "
                    f"vs peer baseline {peer_avg:,.0f} ({multiplier:.1f}x)"
                ),
                "details": {
                    "session_id": s.get("session_id"),
                    "tokens": tokens,
                    "peer_avg_tokens": round(peer_avg, 0),
                    "multiplier": round(multiplier, 1),
                },
            }

    return {"pattern_name": "token_burst", "matched": False, "confidence": 0, "description": ""}


def check_budget_threshold_correlation(db: Database, evidence: dict) -> dict:
    """Check if anomalous sessions coincide with budget threshold alerts."""
    budget_alerts = evidence.get("budget_alerts", [])

    if not budget_alerts:
        return {"pattern_name": "budget_threshold_correlation", "matched": False, "confidence": 0, "description": ""}

    # Check for critical alerts
    critical_alerts = [a for a in budget_alerts if a.get("alert_level") == "critical"]
    warning_alerts = [a for a in budget_alerts if a.get("alert_level") == "warning"]

    if critical_alerts:
        confidence = 0.6 + len(critical_alerts) * 0.1
        return {
            "pattern_name": "budget_threshold_correlation",
            "matched": True,
            "confidence": min(confidence, 0.9),
            "description": (
                f"{len(critical_alerts)} critical budget alert(s) found "
                f"near anomalous sessions"
            ),
            "details": {
                "critical_count": len(critical_alerts),
                "warning_count": len(warning_alerts),
                "alerts": [
                    {
                        "budget_name": a.get("budget_name"),
                        "level": a.get("alert_level"),
                        "spend_pct": a.get("spend_pct"),
                    }
                    for a in critical_alerts
                ],
            },
        }

    if warning_alerts:
        confidence = 0.4 + len(warning_alerts) * 0.1
        return {
            "pattern_name": "budget_threshold_correlation",
            "matched": True,
            "confidence": min(confidence, 0.7),
            "description": (
                f"{len(warning_alerts)} warning alert(s) found near anomalous sessions"
            ),
            "details": {"critical_count": 0, "warning_count": len(warning_alerts)},
        }

    return {"pattern_name": "budget_threshold_correlation", "matched": False, "confidence": 0, "description": ""}


def check_repeated_prompts(db: Database, evidence: dict) -> dict:
    """Detect repeated similar prompts (optimization opportunity)."""
    sessions = evidence.get("sessions", [])
    session_ids = [s.get("session_id", "") for s in sessions if s.get("session_id")]
    if not session_ids:
        return {"pattern_name": "repeated_prompts", "matched": False, "confidence": 0, "description": ""}

    placeholders = ",".join("?" for _ in session_ids)

    # Check for repeated identical tool sequences
    rows = db.fetch_all(
        f"""SELECT session_id, tool_name, COUNT(*) as repeat_count
            FROM tool_events
            WHERE session_id IN ({placeholders})
            GROUP BY session_id, tool_name
            HAVING repeat_count >= 3
            ORDER BY repeat_count DESC""",
        tuple(session_ids),
    )
    if rows:
        top = rows[0]
        return {
            "pattern_name": "repeated_prompts",
            "matched": True,
            "confidence": 0.45,
            "description": (
                f"Repeated tool '{top['tool_name']}' called {top['repeat_count']} times "
                f"in session {top['session_id']} — possible optimization opportunity"
            ),
            "details": {
                "repeats": [
                    {"session_id": r["session_id"], "tool": r["tool_name"], "count": r["repeat_count"]}
                    for r in rows[:5]
                ],
            },
        }

    # Check for sessions with very similar token counts (suggesting repeated tasks)
    tu_rows = db.fetch_all(
        f"""SELECT session_id, input_tokens, COUNT(*) as cnt
            FROM token_usage
            WHERE session_id IN ({placeholders})
            GROUP BY session_id
            ORDER BY cnt DESC""",
        tuple(session_ids),
    )
    if tu_rows and tu_rows[0]["cnt"] >= 5:
        return {
            "pattern_name": "repeated_prompts",
            "matched": True,
            "confidence": 0.4,
            "description": (
                f"Session {tu_rows[0]['session_id']} has {tu_rows[0]['cnt']} "
                "token usage records — possibly repetitive tasks"
            ),
            "details": {"token_usage_records": tu_rows[0]["cnt"]},
        }

    return {"pattern_name": "repeated_prompts", "matched": False, "confidence": 0, "description": ""}


def check_provider_cost_change(db: Database, evidence: dict) -> dict:
    """Detect if cost increases are due to provider-specific pricing changes."""
    daily_aggregates = evidence.get("daily_aggregates", [])

    if not daily_aggregates or len(daily_aggregates) < 3:
        return {"pattern_name": "provider_cost_change", "matched": False, "confidence": 0, "description": ""}

    # Compare tokens per RMB ratio across time periods
    recent = daily_aggregates[-3:]
    earlier = daily_aggregates[: len(daily_aggregates) // 2]

    def _tokens_per_rmb(entries):
        total_cost = sum(e.get("total_cost_rmb", 0) for e in entries)
        total_tokens = sum(e.get("total_tokens", 0) for e in entries)
        return total_tokens / total_cost if total_cost > 0 else 0

    recent_ratio = _tokens_per_rmb(recent)
    earlier_ratio = _tokens_per_rmb(earlier)

    if earlier_ratio > 0 and recent_ratio < earlier_ratio * 0.7:
        drop_pct = (1 - recent_ratio / earlier_ratio) * 100
        return {
            "pattern_name": "provider_cost_change",
            "matched": True,
            "confidence": 0.5,
            "description": (
                f"Cost per token increased: tokens/RMB dropped "
                f"from {earlier_ratio:.0f} to {recent_ratio:.0f} ({drop_pct:.0f}% decline)"
            ),
            "details": {
                "earlier_tokens_per_rmb": round(earlier_ratio, 0),
                "recent_tokens_per_rmb": round(recent_ratio, 0),
                "decline_pct": round(drop_pct, 0),
            },
        }

    return {"pattern_name": "provider_cost_change", "matched": False, "confidence": 0, "description": ""}


PATTERN_CHECKERS: dict[str, Callable[..., Any]] = {
    "model_switch_spike": check_model_switch_spike,
    "tool_call_anomaly": check_tool_call_anomaly,
    "token_burst": check_token_burst,
    "budget_threshold_correlation": check_budget_threshold_correlation,
    "repeated_prompts": check_repeated_prompts,
    "provider_cost_change": check_provider_cost_change,
}


def check_all_patterns(
    db: Database, evidence: dict, session_ids: list[str],
) -> list[dict]:
    """Run all pattern checkers and return matched patterns sorted by confidence desc."""
    results = []
    for name, checker in PATTERN_CHECKERS.items():
        try:
            result = checker(db, evidence)
            if result.get("matched"):
                results.append(result)
        except Exception:
            logger.exception("Pattern checker %s failed", name)
    results.sort(key=lambda x: x.get("confidence", 0), reverse=True)
    return results


# ═══════════════════════════════════════════════════════════════════════════════
# Stage 3: Scoring & Report Generation
# ═══════════════════════════════════════════════════════════════════════════════


def score_confidence(pattern_matches: list[dict]) -> float:
    """Compute overall confidence based on number and strength of matched patterns."""
    if not pattern_matches:
        return 0.3
    confidences = [p.get("confidence", 0) for p in pattern_matches]
    avg = sum(confidences) / len(confidences)
    # Bonus for multiple matching patterns
    bonus = min((len(confidences) - 1) * 0.05, 0.15)
    confidence: float = round(min(avg + bonus, 0.95), 2)
    return confidence


def determine_severity(pattern_matches: list[dict], evidence: dict) -> str:
    """Determine overall severity from pattern matches and cost impact."""
    sessions = evidence.get("sessions", [])
    total_cost = sum(s.get("total_cost_rmb", 0) or 0 for s in sessions)

    # Cost-based severity
    if total_cost > 50:
        cost_severity = "severe"
    elif total_cost > 20:
        cost_severity = "moderate"
    else:
        cost_severity = "minor"

    # Pattern-based severity — take the highest
    pattern_confidence = max((p.get("confidence", 0) for p in pattern_matches), default=0)
    if pattern_confidence > 0.7:
        pattern_severity = "severe"
    elif pattern_confidence > 0.45:
        pattern_severity = "moderate"
    else:
        pattern_severity = "minor"

    severity_order = {"minor": 0, "moderate": 1, "severe": 2}
    if severity_order[cost_severity] > severity_order[pattern_severity]:
        return cost_severity
    return pattern_severity


def determine_primary_cause(pattern_matches: list[dict]) -> str:
    """Pick the highest-confidence pattern as primary cause."""
    if not pattern_matches:
        return "unknown"
    cause: str = pattern_matches[0]["pattern_name"]
    return cause


def _format_pattern_name(name: str) -> str:
    """Convert pattern key to human-readable label."""
    labels = {
        "model_switch_spike": "模型切换导致费用飙升",
        "tool_call_anomaly": "工具调用频率异常",
        "token_burst": "Token 用量突增",
        "budget_threshold_correlation": "预算阈值告警关联",
        "repeated_prompts": "重复提示词模式",
        "provider_cost_change": "供应商单价变动",
    }
    return labels.get(name, name)


def generate_recommendations(
    pattern_matches: list[dict], evidence: dict, primary_cause: str,
) -> list[dict]:
    """Generate actionable recommendations based on matched patterns."""
    recommendations: list[dict] = []

    for pm in pattern_matches:
        name = pm.get("pattern_name", "")
        if name == "model_switch_spike":
            details = pm.get("details", {})
            cheaper = details.get("cheaper_alternative", "")
            if cheaper:
                recommendations.append({
                    "priority": "high",
                    "category": "model_selection",
                    "title": f"考虑使用更经济的模型 '{cheaper}'",
                    "description": (
                        f"当前模型花费显著高于同项目的 '{cheaper}' 模型。"
                        f"评估是否可以使用更经济的模型完成相同任务。"
                    ),
                    "estimated_savings_rmb": round(
                        sum(s.get("total_cost_rmb", 0) or 0 for s in evidence.get("sessions", [])) * 0.3, 2,
                    ),
                })
        elif name == "tool_call_anomaly":
            recommendations.append({
                "priority": "medium",
                "category": "tool_usage",
                "title": "优化工具调用频率",
                "description": (
                    "工具调用次数显著高于基线。检查是否存在不必要的 "
                    "重复操作，考虑批量化或缓存中间结果。"
                ),
                "estimated_savings_rmb": round(
                    sum(s.get("total_cost_rmb", 0) or 0 for s in evidence.get("sessions", [])) * 0.15, 2,
                ),
            })
        elif name == "token_burst":
            recommendations.append({
                "priority": "high",
                "category": "prompt_optimization",
                "title": "优化提示词以减少 Token 用量",
                "description": (
                    "单次会话 Token 用量远超基线。检查是否可以拆分任务、"
                    "精简上下文或使用 prompt optimizer 优化。"
                ),
                "estimated_savings_rmb": round(
                    sum(s.get("total_cost_rmb", 0) or 0 for s in evidence.get("sessions", [])) * 0.25, 2,
                ),
            })
        elif name == "budget_threshold_correlation":
            recommendations.append({
                "priority": "high",
                "category": "budget_management",
                "title": "审查预算配置并设置更严格的告警阈值",
                "description": (
                    "异常会话与预算告警同时发生。建议审查预算上限、"
                    "降低告警阈值以实现更早预警。"
                ),
                "estimated_savings_rmb": 0,
            })
        elif name == "repeated_prompts":
            recommendations.append({
                "priority": "medium",
                "category": "workflow_optimization",
                "title": "自动化或缓存重复任务",
                "description": (
                    "检测到重复的工具调用模式。考虑将重复操作编写为脚本，"
                    "或使用缓存减少重复的 AI 调用。"
                ),
                "estimated_savings_rmb": round(
                    sum(s.get("total_cost_rmb", 0) or 0 for s in evidence.get("sessions", [])) * 0.2, 2,
                ),
            })
        elif name == "provider_cost_change":
            recommendations.append({
                "priority": "low",
                "category": "provider_selection",
                "title": "评估替代供应商或定价方案",
                "description": (
                    "检测到单位 Token 成本上升。考虑评估其他供应商、"
                    "协商批量折扣或调整默认模型。"
                ),
                "estimated_savings_rmb": 0,
            })

    return recommendations


def build_report(
    db: Database, session_ids: list[str], evidence: dict,
    pattern_matches: list[dict], llm_findings: dict | None = None,
) -> dict[str, Any]:
    """Assemble the full RCA report from all stages."""
    severity = determine_severity(pattern_matches, evidence)
    primary_cause = determine_primary_cause(pattern_matches)
    confidence = score_confidence(pattern_matches)

    recommendations = generate_recommendations(pattern_matches, evidence, primary_cause)

    # Merge LLM findings if available
    root_cause_description = ""
    contributing_factors: list[str] = []
    if llm_findings and not llm_findings.get("error"):
        root_cause_description = llm_findings.get("explanation", "")
        # Boost recommendations from LLM
        llm_recs = llm_findings.get("recommendations", [])
        for lr in llm_recs:
            if isinstance(lr, dict):
                recommendations.append({
                    "priority": "medium",
                    "category": "llm_suggestion",
                    "title": lr.get("title", "LLM suggestion"),
                    "description": lr.get("description", ""),
                    "estimated_savings_rmb": float(lr.get("estimated_savings_rmb", 0)),
                })
        contributing_factors = llm_findings.get("contributing_factors", [])

    # Build human-readable description from patterns if LLM didn't provide one
    if not root_cause_description and pattern_matches:
        parts = [f"主因: {_format_pattern_name(primary_cause)}。"]
        for pm in pattern_matches:
            parts.append(f"- {pm.get('description', '')}")
        root_cause_description = "\n".join(parts)
    elif not root_cause_description:
        root_cause_description = "未检测到明确的根因模式，建议人工审查。"
        contributing_factors = ["证据不足，无法自动判定根因"]

    if not contributing_factors:
        contributing_factors = [
            f"{_format_pattern_name(pm.get('pattern_name', ''))}: {pm.get('description', '')}"
            for pm in pattern_matches[:3]
        ]

    total_cost = sum(s.get("total_cost_rmb", 0) or 0 for s in evidence.get("sessions", []))

    return {
        "session_ids": session_ids,
        "severity": severity,
        "confidence_score": confidence,
        "primary_cause": primary_cause,
        "root_cause_description": root_cause_description,
        "contributing_factors": contributing_factors,
        "pattern_matches": pattern_matches,
        "recommendations": recommendations,
        "total_cost_impact_rmb": round(total_cost, 4),
        "evidence": evidence,
        "llm_findings": llm_findings,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Main Entry Point
# ═══════════════════════════════════════════════════════════════════════════════


def perform_root_cause_analysis(
    db: Database,
    session_ids: list[str],
    anomaly_data: list[dict] | None = None,
    use_llm: bool = False,
    llm_provider: str = "ollama",
    llm_config: dict | None = None,
) -> dict[str, Any]:
    """Run the full root cause analysis pipeline.

    Args:
        db: Database instance.
        session_ids: Sessions to investigate.
        anomaly_data: Optional pre-computed anomaly dicts.
        use_llm: Whether to call LLM for deeper analysis.
        llm_provider: "ollama" or "deepseek".
        llm_config: Provider config overrides.

    Returns:
        Dict with the full RCA result, ready for storage and API response.
    """
    rca_config = get_rca_config()
    lookback_days = rca_config.get("lookback_days", 14)

    # Stage 1: Data collection
    evidence = collect_evidence(db, session_ids, lookback_days=lookback_days)

    # Stage 2: Rule-based pattern matching
    pattern_matches = check_all_patterns(db, evidence, session_ids)

    # Stage 3: Optional LLM analysis
    llm_findings = None
    if use_llm:
        llm_cfg = llm_config or rca_config.get("llm", {})
        if llm_cfg.get("enabled", True):
            try:
                from src.llm.rca_analyzer import analyze_root_cause_with_llm
                llm_findings = analyze_root_cause_with_llm(
                    evidence, pattern_matches, provider=llm_provider,
                    config=llm_config,
                )
            except Exception:
                logger.exception("LLM analysis failed, continuing with rule-based only")

    # Stage 4: Report
    report = build_report(
        db, session_ids, evidence, pattern_matches,
        llm_findings=llm_findings,
    )

    # Boost confidence if LLM confirmed rule-based findings
    confidence_boost = rca_config.get("llm", {}).get("confidence_boost", 0.15)
    if llm_findings and not llm_findings.get("error") and llm_findings.get("is_anomaly"):
        report["confidence_score"] = round(
            min(report["confidence_score"] + confidence_boost, 0.98), 2,
        )
        if llm_findings.get("severity"):
            report["severity"] = llm_findings["severity"]
        if llm_findings.get("primary_cause"):
            report["primary_cause"] = llm_findings["primary_cause"]

    report["llm_used"] = bool(llm_findings and not llm_findings.get("error"))
    report["llm_provider"] = llm_provider if report["llm_used"] else None

    return report
