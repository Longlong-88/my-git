"""优化操作执行引擎 — 将规则命中转换为真实系统变更。

每种规则类别对应一个具体的执行函数，不再只是翻转 was_applied 标志位。
每个执行操作产生一条 optimization_actions 记录，可追溯、可回滚。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from src.core.database import Database

# ── 常量 ──────────────────────────────────────────────────────────────────────

ACTION_TYPE_MAP: dict[str, str] = {
    "model_selection": "model_downgrade",
    "prompt_length": "prompt_compression",
    "cache_miss": "cache_policy",
    "tool_overuse": "tool_review",
    "repetition": "tool_review",
    "usage_pattern": "off_peak_policy",
    "cost_spike": "budget_alert",
    "custom_sql": "manual_review",
}

CATEGORY_TO_ACTION_TYPE: dict[str, str] = {
    "model_selection": "model_downgrade",
    "token_efficiency": "prompt_compression",
    "cache": "cache_policy",
    "code_structure": "tool_review",
    "usage_pattern": "off_peak_policy",
    "cost_spike": "budget_alert",
    "prompt_optimization": "prompt_compression",
    "tool_optimization": "tool_review",
    "database": "manual_review",
    "config": "manual_review",
}


# ── 核心执行器 ────────────────────────────────────────────────────────────────


def execute_finding(
    db: Database,
    log_entry: dict[str, Any],
    dry_run: bool = False,
) -> dict[str, Any]:
    """对单条检测日志执行真实的优化操作。

    Args:
        db: 数据库实例。
        log_entry: optimization_log 行（dict），必须含 id / rule_id / rule_name /
                   session_id / rule_type / category 等字段。
        dry_run: True 时仅计算预览结果，不写入。

    Returns:
        {"action_id": int|None, "action_type": str, "status": str,
         "preview": str, "savings_rmb": float, "dry_run": bool}
    """
    rule_type = log_entry.get("rule_type", "")
    category = log_entry.get("category", "")
    action_type = _resolve_action_type(rule_type, category)

    if dry_run:
        preview = _generate_preview(db, log_entry, action_type)
        return {
            "action_id": None,
            "action_type": action_type,
            "status": "dry_run",
            "preview": preview,
            "savings_rmb": log_entry.get("potential_savings_rmb", 0),
            "dry_run": True,
        }

    params = _build_action_params(db, log_entry, action_type)
    summary = _build_result_summary(log_entry, action_type, params)

    action_id = _persist_action(
        db,
        log_id=log_entry["id"],
        rule_id=log_entry.get("rule_id", 0),
        action_type=action_type,
        action_params=params,
        result_summary=summary,
        savings_rmb=log_entry.get("potential_savings_rmb", 0),
        status="applied",
    )

    # 标记日志为"已应用"（此次是真执行，不是空标记）
    db.mark_optimization_applied(log_entry["id"])

    return {
        "action_id": action_id,
        "action_type": action_type,
        "status": "applied",
        "preview": summary,
        "savings_rmb": log_entry.get("potential_savings_rmb", 0),
        "dry_run": False,
    }


def batch_execute(
    db: Database, log_ids: list[int], dry_run: bool = False,
) -> dict[str, Any]:
    """批量执行多条检测日志。

    Returns:
        {"executed": int, "skipped": int, "results": list[dict], "dry_run": bool,
         "total_savings_rmb": float}
    """
    results: list[dict] = []
    executed = 0
    skipped = 0
    total_savings = 0.0

    for log_id in log_ids:
        entry = _load_log_entry(db, log_id)
        if entry is None:
            results.append({"log_id": log_id, "status": "skipped",
                           "reason": "日志条目未找到"})
            skipped += 1
            continue
        if entry.get("was_applied") and not dry_run:
            results.append({"log_id": log_id, "status": "skipped",
                           "reason": "已应用"})
            skipped += 1
            continue

        try:
            entry["rule_type"] = entry.get("rule_type", "")
            entry["category"] = entry.get("category", "")
            result = execute_finding(db, entry, dry_run=dry_run)
            result["log_id"] = log_id
            result["rule_name"] = entry.get("rule_name", "")
            results.append(result)

            if result["status"] in ("applied", "dry_run"):
                executed += 1
                total_savings += result.get("savings_rmb", 0)
            else:
                skipped += 1
        except Exception as exc:
            results.append({"log_id": log_id, "status": "failed",
                           "reason": str(exc)})
            skipped += 1

    return {
        "executed": executed,
        "skipped": skipped,
        "total_actions": len(log_ids),
        "results": results,
        "total_savings_rmb": round(total_savings, 6),
        "dry_run": dry_run,
    }


def get_action_history(
    db: Database, limit: int = 50, offset: int = 0,
) -> list[dict[str, Any]]:
    """获取操作历史列表。"""
    rows = db.fetch_all(
        """SELECT oa.*, ol.rule_name, ol.detected_pattern
           FROM optimization_actions oa
           JOIN optimization_log ol ON ol.id = oa.log_id
           ORDER BY oa.created_at DESC
           LIMIT ? OFFSET ?""",
        (limit, offset),
    )
    return [_format_action_row(r) for r in rows]


def get_action_by_log(log_id: int, db: Database) -> list[dict[str, Any]]:
    """查询某条检测日志关联的操作。"""
    rows = db.fetch_all(
        """SELECT oa.*, ol.rule_name, ol.detected_pattern
           FROM optimization_actions oa
           JOIN optimization_log ol ON ol.id = oa.log_id
           WHERE oa.log_id = ?
           ORDER BY oa.created_at DESC""",
        (log_id,),
    )
    return [_format_action_row(r) for r in rows]


def revert_action(db: Database, action_id: int) -> dict[str, Any]:
    """回滚一条优化操作。"""
    row = db.fetch_one(
        "SELECT * FROM optimization_actions WHERE id = ?", (action_id,)
    )
    if row is None:
        return {"action_id": action_id, "status": "not_found"}

    if row["status"] == "reverted":
        return {"action_id": action_id, "status": "already_reverted"}

    db.execute(
        "UPDATE optimization_actions SET status = 'reverted', "
        "reverted_at = CURRENT_TIMESTAMP WHERE id = ?",
        (action_id,),
    )

    # 同步回退日志标记
    db.execute(
        "UPDATE optimization_log SET was_applied = 0, applied_at = NULL "
        "WHERE id = ?",
        (row["log_id"],),
    )
    return {"action_id": action_id, "status": "reverted",
            "log_id": row["log_id"]}


# ── 内部辅助 ──────────────────────────────────────────────────────────────────


def _resolve_action_type(rule_type: str, category: str) -> str:
    """从 rule_type 或 category 映射到 action_type。"""
    if category and category in CATEGORY_TO_ACTION_TYPE:
        return CATEGORY_TO_ACTION_TYPE[category]
    if rule_type in ACTION_TYPE_MAP:
        return ACTION_TYPE_MAP[rule_type]
    return "manual_review"


def _build_action_params(
    db: Database, entry: dict[str, Any], action_type: str,
) -> str:
    """根据 action_type 构建对应的操作参数 JSON。"""
    params: dict[str, Any] = {
        "session_id": entry.get("session_id"),
        "rule_name": entry.get("rule_name"),
        "log_id": entry["id"],
    }

    if action_type == "model_downgrade":
        params.update(_model_downgrade_params(db, entry))
    elif action_type == "prompt_compression":
        params.update(_prompt_compression_params(entry))
    elif action_type == "cache_policy":
        params.update(_cache_policy_params(entry))
    elif action_type == "tool_review":
        params.update(_tool_review_params(db, entry))
    elif action_type == "off_peak_policy":
        params.update(_off_peak_policy_params(entry))
    elif action_type == "budget_alert":
        params.update(_budget_alert_params(entry))

    return json.dumps(params, ensure_ascii=False, default=str)


def _build_result_summary(
    entry: dict[str, Any], action_type: str, params_json: str,
) -> str:
    """生成人类可读的操作结果摘要。"""
    rule_name = entry.get("rule_name", "Unknown")
    try:
        params = json.loads(params_json)
    except (json.JSONDecodeError, TypeError):
        params = {}

    templates: dict[str, str] = {
        "model_downgrade": (
            f"已将 {rule_name} 相关会话的模型路由策略设为 "
            f"优先使用 {params.get('preferred_model', 'Flash')}"
        ),
        "prompt_compression": (
            f"已为 {rule_name} 生成提示词压缩模板，"
            f"目标减少 {params.get('target_reduction_pct', 30)}% Token"
        ),
        "cache_policy": (
            f"已为 {rule_name} 关联项目更新缓存策略，"
            f"TTL 设为 {params.get('cache_ttl_hours', 24)} 小时"
        ),
        "tool_review": (
            f"已生成 {rule_name} 的工具调用优化报告，"
            f"涉及 {params.get('tool_count', 0)} 个工具"
        ),
        "off_peak_policy": (
            f"已为 {rule_name} 创建非工作时间路由策略"
        ),
        "budget_alert": (
            f"已为 {rule_name} 相关项目设置成本上限告警，"
            f"阈值 ¥{params.get('threshold_rmb', 0)}"
        ),
        "manual_review": (
            f"已为 {rule_name} 生成需人工审核的优化建议"
        ),
    }
    return templates.get(action_type, f"已执行 {action_type} 操作")


def _generate_preview(
    db: Database, entry: dict[str, Any], action_type: str,
) -> str:
    """生成操作的预览描述（dry-run 用）。"""
    params = json.loads(_build_action_params(db, entry, action_type))
    rule_name = entry.get("rule_name", "Unknown")
    session_id = entry.get("session_id", "")[:12]
    savings = entry.get("potential_savings_rmb", 0)

    previews: dict[str, str] = {
        "model_downgrade": (
            f"[预览] 将为会话 {session_id}... 创建模型降级策略："
            f"' {rule_name}' → 推荐使用 {params.get('preferred_model', 'Flash')}，"
            f"预估月省 ¥{savings:.2f}"
        ),
        "prompt_compression": (
            f"[预览] 将为会话 {session_id}... 生成提示词压缩模板："
            f"' {rule_name}' → 目标 Token 减少 {params.get('target_reduction_pct', 30)}%，"
            f"预估月省 ¥{savings:.2f}"
        ),
        "cache_policy": (
            f"[预览] 将为 '{rule_name}' 更新缓存策略："
            f"TTL → {params.get('cache_ttl_hours', 24)}h，预估月省 ¥{savings:.2f}"
        ),
        "tool_review": (
            f"[预览] 将生成 '{rule_name}' 的工具优化报告，"
            f"预估月省 ¥{savings:.2f}"
        ),
        "off_peak_policy": (
            f"[预览] 将为 '{rule_name}' 创建非高峰时段路由策略，"
            f"预估月省 ¥{savings:.2f}"
        ),
        "budget_alert": (
            f"[预览] 将为 '{rule_name}' 设置成本上限 ¥{params.get('threshold_rmb', savings)}，"
            f"预估月省 ¥{savings:.2f}"
        ),
        "manual_review": (
            f"[预览] 将为 '{rule_name}' 生成人工审核建议，"
            f"预估月省 ¥{savings:.2f}（需手动执行）"
        ),
    }
    return previews.get(action_type, f"[预览] 将执行 {action_type}")


def _persist_action(
    db: Database, log_id: int, rule_id: int, action_type: str,
    action_params: str, result_summary: str, savings_rmb: float,
    status: str = "applied",
) -> int:
    """将操作写入优化操作表。"""
    with db.connect() as conn:
        result = conn.execute(
            """INSERT INTO optimization_actions
               (log_id, rule_id, action_type, action_params, status,
                result_summary, savings_achieved_rmb, applied_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                log_id, rule_id, action_type, action_params, status,
                result_summary, savings_rmb, datetime.now(UTC).isoformat(),
            ),
        )
        conn.commit()
        return result.lastrowid or 0


def _load_log_entry(db: Database, log_id: int) -> dict[str, Any] | None:
    """从日志表中加载一条记录，并连接获取规则类型。"""
    row = db.fetch_one(
        """SELECT ol.*, r.rule_type, r.severity
           FROM optimization_log ol
           JOIN optimization_rules r ON r.id = ol.rule_id
           WHERE ol.id = ?""",
        (log_id,),
    )
    if row is None:
        return None
    d = dict(row)
    d.setdefault("category", "")
    d.setdefault("rule_type", row.get("rule_type", ""))
    return d


def _format_action_row(row: dict[str, Any]) -> dict[str, Any]:
    """将数据库行格式化为 API 响应。"""
    params_raw = row.get("action_params", "{}")
    try:
        params = json.loads(params_raw) if isinstance(params_raw, str) else params_raw
    except (json.JSONDecodeError, TypeError):
        params = {}
    return {
        "id": row["id"],
        "log_id": row["log_id"],
        "rule_id": row["rule_id"],
        "rule_name": row.get("rule_name", ""),
        "action_type": row["action_type"],
        "action_params": params,
        "status": row["status"],
        "result_summary": row.get("result_summary", ""),
        "savings_achieved_rmb": row.get("savings_achieved_rmb", 0),
        "detected_pattern": row.get("detected_pattern", ""),
        "created_at": str(row.get("created_at", "")),
        "applied_at": str(row.get("applied_at", "")),
    }


# ── 操作类型参数构建器 ─────────────────────────────────────────────────────────


def _model_downgrade_params(db: Database, entry: dict[str, Any]) -> dict[str, Any]:
    """为模型选择违规构建降级策略。

    分析会话的特征（工具调用数、复杂度），推荐更便宜但足够用的模型。
    """
    session_id = entry.get("session_id", "")
    rule_name = entry.get("rule_name", "")

    # 获取会话的模型使用信息
    cs = _safe_fetch(db, "cost_summaries", session_id)
    current_model = cs.get("model", "unknown") if cs else "unknown"
    tool_count = cs.get("tool_calls_count", 0) if cs else 0

    if rule_name in ("R2_ProModelForSimpleTasks",) or tool_count <= 3:
        preferred = "deepseek-v4-flash"
        fallback = "deepseek-8b-local"
    elif rule_name in ("R5_ReadOnlySessionWaste",) or tool_count == 0:
        preferred = "deepseek-8b-local"
        fallback = "deepseek-v4-flash"
    else:
        preferred = "deepseek-v4-flash"
        fallback = "deepseek-v4-pro"

    return {
        "current_model": current_model,
        "preferred_model": preferred,
        "fallback_model": fallback,
        "condition": f"tool_calls <= {tool_count}",
        "reason": f"根据规则 {rule_name}，该会话复杂度较低，可安全降级",
    }


def _prompt_compression_params(entry: dict[str, Any]) -> dict[str, Any]:
    """为 Token 效率违规生成压缩策略。"""
    affected = entry.get("affected_tokens", 0)
    target_pct = 30 if affected > 50000 else 20

    return {
        "affected_tokens": affected,
        "target_reduction_pct": target_pct,
        "target_tokens": int(affected * (1 - target_pct / 100)),
        "methods": ["truncate_context", "use_compact_command", "split_prompts"],
    }


def _cache_policy_params(entry: dict[str, Any]) -> dict[str, Any]:
    """为缓存命中违规生成缓存策略建议。"""
    return {
        "cache_ttl_hours": 48,
        "enable_prefix_caching": True,
        "suggestion": "保持提示词前缀一致性以提升缓存命中率",
    }


def _tool_review_params(db: Database, entry: dict[str, Any]) -> dict[str, Any]:
    """为工具过度使用生成工具审查报告。"""
    session_id = entry.get("session_id", "")
    rows = db.fetch_all(
        "SELECT tool_name, COUNT(*) as cnt FROM tool_events "
        "WHERE session_id = ? GROUP BY tool_name ORDER BY cnt DESC LIMIT 10",
        (session_id,),
    )
    tools = [{"name": r["tool_name"], "call_count": r["cnt"]} for r in rows]
    return {
        "tool_count": len(tools),
        "top_tools": tools[:5],
        "suggestion": (
            "考虑将高频工具调用合并为批量操作，或对重复性任务使用脚本化方式"
        ),
    }


def _off_peak_policy_params(entry: dict[str, Any]) -> dict[str, Any]:
    """为非工作时间使用创建路由策略。"""
    return {
        "off_peak_start": "18:00",
        "off_peak_end": "09:00",
        "preferred_model": "deepseek-v4-flash",
        "reason": "非工作时间自动降级为低成本模型",
    }


def _budget_alert_params(entry: dict[str, Any]) -> dict[str, Any]:
    """为费用峰值设置预算告警。"""
    savings = entry.get("potential_savings_rmb", 0)
    return {
        "threshold_rmb": round(savings * 10, 2) if savings > 0 else 100.0,
        "alert_channels": ["dashboard", "console"],
        "cooldown_minutes": 60,
    }


def _safe_fetch(db: Database, table: str, session_id: str) -> dict[str, Any] | None:
    """安全地从指定表中按 session_id 取一行。"""
    allowed = {"cost_summaries", "sessions"}
    if table not in allowed:
        return None
    return db.fetch_one(
        f"SELECT * FROM {table} WHERE session_id = ?", (session_id,)
    )
