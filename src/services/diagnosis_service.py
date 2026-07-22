"""主动诊断服务 — 异常检测 + 模型优化建议 + 预算预警 + 趋势分析。

在用户打开聊天页面时自动运行，生成可操作的诊断卡片。
每个发现包含可点击的追问提示，引导用户深入探索。
"""

from __future__ import annotations

from datetime import date
from typing import Any

from src.analysis.anomaly_detector import detect_anomalies
from src.analysis.trend_analyzer import analyze_cost_trend
from src.core.database import Database
from src.core.pricing_config import load_pricing

# 同供应商内的降级路径（高价位 → 低价位）
MODEL_DOWNGRADE_PATHS: dict[str, str] = {
    "claude-opus-4-8": "claude-sonnet-4-6",
    "claude-opus-4-5": "claude-sonnet-4-6",
    "claude-sonnet-4-6": "claude-haiku-4-5",
    "claude-fable-5": "claude-haiku-4-5",
    "gpt-5": "gpt-5-mini",
    "gpt-4o": "gpt-4o-mini",
    "o4-mini": "gpt-5-mini",
    "deepseek-v4-pro": "deepseek-v4-flash",
    "deepseek-r1": "deepseek-v3",
    "gemini-2.5-pro": "gemini-2.5-flash",
    "qwen-max-latest": "qwen-plus-latest",
    "qwen-plus-latest": "qwen-turbo-latest",
    "ernie-4.0": "ernie-4.0-turbo",
    "glm-4-plus": "glm-4-flash",
    "moonshot-v1-128k": "moonshot-v1",
}


class DiagnosisService:
    """主动诊断引擎 — 在聊天页加载时运行全量分析，生成可操作的发现卡片。"""

    def __init__(self, db: Database) -> None:
        self._db = db
        self._pricing = load_pricing()

    def run(self) -> dict[str, Any]:
        findings: list[dict[str, Any]] = []

        findings.extend(self._detect_anomalies())
        findings.extend(self._analyze_model_optimization())
        findings.extend(self._check_budget_health())
        findings.extend(self._analyze_trend())

        # 按严重程度排序: critical → warning → info
        severity_order = {"critical": 0, "warning": 1, "info": 2}
        findings.sort(key=lambda f: (severity_order.get(f.get("severity", "info"), 99),))

        summary = self._build_summary(findings)

        return {
            "findings": findings,
            "summary": summary,
            "generated_at": date.today().isoformat(),
        }

    # ── 异常检测 ──────────────────────────────────────────────────────────

    def _detect_anomalies(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        try:
            anomalies = detect_anomalies(self._db, method="ensemble", window_days=30)
        except Exception:
            return results

        cost_anomalies = anomalies.get("cost_anomalies", [])
        if not cost_anomalies:
            return results

        # 取 Top 3 最严重异常
        top = sorted(cost_anomalies, key=lambda a: a.get("score", 0), reverse=True)[:3]
        for a in top:
            sid = a.get("session_id", "?")
            cost = a.get("value", 0)
            baseline = a.get("mean", 0)
            if baseline > 0 and cost > baseline:
                pct = int((cost / baseline - 1) * 100)
            else:
                pct = 0
            severity = a.get("severity", "minor")
            sev_label = {"severe": "critical", "moderate": "warning", "minor": "info"}.get(severity, "info")

            results.append({
                "type": "anomaly",
                "severity": sev_label,
                "title": f"检测到异常费用峰值 (+{pct}%)",
                "description": (
                    f"会话 {sid[:16]}... 费用 ¥{cost:.4f}，远超历史均值 ¥{baseline:.4f}"
                    f"（{a.get('score', 0):.1f}σ 偏离）。"
                ),
                "estimated_savings_rmb": round(cost - baseline, 4),
                "follow_up_question": f"分析会话 {sid[:12]} 的费用异常原因",
                "details": {
                    "session_id": sid,
                    "cost": round(cost, 6),
                    "baseline": round(baseline, 6),
                    "z_score": a.get("score", 0),
                    "methods": a.get("methods_agreed", []),
                },
            })

        return results

    # ── 模型优化建议 ──────────────────────────────────────────────────────

    def _analyze_model_optimization(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []

        # 查询每个项目×模型的使用统计（最近 30 天）
        rows = self._db.fetch_all("""
            SELECT cs.project_name, cs.model,
                   COUNT(*) as session_count,
                   SUM(cs.total_input_tokens) as total_input,
                   SUM(cs.total_output_tokens) as total_output,
                   ROUND(SUM(cs.total_cost_rmb), 6) as total_cost
            FROM cost_summaries cs
            WHERE cs.created_at >= DATE('now', '-30 days')
            GROUP BY cs.project_name, cs.model
            ORDER BY total_cost DESC
        """)

        if not rows:
            return results

        for row in rows:
            model = row["model"] or ""
            project = row["project_name"] or "未知项目"
            downgrade_to = MODEL_DOWNGRADE_PATHS.get(model)
            if not downgrade_to:
                continue

            # 计算降级后的预估费用
            current_cost = row["total_cost"]
            input_tokens = row["total_input"]
            output_tokens = row["total_output"]
            session_count = row["session_count"]

            cheaper_price = self._pricing.get("models", {}).get(downgrade_to, {})
            if not cheaper_price:
                continue

            cheaper_input = cheaper_price.get("input_price_per_1k", 0)
            cheaper_output = cheaper_price.get("output_price_per_1k", 0)
            estimated_cheaper_cost = (input_tokens / 1000 * cheaper_input
                                      + output_tokens / 1000 * cheaper_output)

            savings = current_cost - estimated_cheaper_cost
            if savings <= 0.01:
                continue

            pct_savings = int(savings / current_cost * 100) if current_cost > 0 else 0

            results.append({
                "type": "model_optimization",
                "severity": "warning" if savings > 50 else "info",
                "title": f"建议将 {project} 的 {model} 降级为 {downgrade_to}",
                "description": (
                    f"{project} 在过去 30 天使用 {model} 进行了 {session_count} 次会话，"
                    f"累计花费 ¥{current_cost:.2f}。如果切换到 {downgrade_to}，"
                    f"预计可节省 ¥{savings:.2f}/月（-{pct_savings}%）。"
                ),
                "estimated_savings_rmb": round(savings, 2),
                "follow_up_question": f"{project} 使用 {model} 的具体分布情况",
                "details": {
                    "project_name": project,
                    "current_model": model,
                    "suggested_model": downgrade_to,
                    "current_cost": round(current_cost, 4),
                    "estimated_cost_after": round(estimated_cheaper_cost, 4),
                    "savings_pct": pct_savings,
                    "session_count": session_count,
                },
            })

        # 只返回 Top 3 节省最多的建议
        results.sort(key=lambda r: r["estimated_savings_rmb"], reverse=True)
        return results[:3]

    # ── 预算健康检查 ──────────────────────────────────────────────────────

    def _check_budget_health(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []

        rows = self._db.fetch_all("""
            SELECT name, project_name, monthly_limit_rmb, current_spend_rmb,
                   ROUND(current_spend_rmb * 100.0 / NULLIF(monthly_limit_rmb, 0), 1) as spend_pct,
                   warning_pct, critical_pct, enabled
            FROM budgets
            WHERE enabled = 1 AND monthly_limit_rmb > 0
            ORDER BY spend_pct DESC
        """)

        today = date.today()
        days_in_month = 30  # approx
        day_of_month = today.day

        for row in rows:
            spend_pct = row["spend_pct"] or 0
            name = row["name"]
            limit = row["monthly_limit_rmb"]
            spent = row["current_spend_rmb"]
            warning_pct = row["warning_pct"] or 80

            expected_pct = day_of_month / days_in_month * 100

            if spend_pct >= (row["critical_pct"] or 100):
                severity = "critical"
                desc = f"已超过临界阈值 ({row['critical_pct']}%)，当前 {spend_pct:.1f}%"
            elif spend_pct >= warning_pct:
                severity = "warning"
                desc = f"已超过预警阈值 ({warning_pct}%)，当前 {spend_pct:.1f}%"
            elif spend_pct > expected_pct * 1.3:
                severity = "warning"
                desc = f"支出速度偏快（{spend_pct:.1f}%），预期进度 {expected_pct:.0f}%"
            else:
                continue

            remaining = limit - spent
            daily_budget = remaining / max(days_in_month - day_of_month, 1)

            results.append({
                "type": "budget",
                "severity": severity,
                "title": f"预算 '{name}' 需要关注",
                "description": (
                    f"{desc}。剩余 ¥{remaining:.2f}，"
                    f"建议每日花费不超过 ¥{daily_budget:.2f}。"
                ),
                "estimated_savings_rmb": 0,
                "follow_up_question": f"查看 {name} 的详细预算消耗情况",
                "details": {
                    "budget_name": name,
                    "project_name": row["project_name"],
                    "spend_pct": spend_pct,
                    "monthly_limit": limit,
                    "current_spend": spent,
                    "remaining": round(remaining, 2),
                    "daily_budget": round(daily_budget, 2),
                },
            })

        return results

    # ── 趋势分析 ──────────────────────────────────────────────────────────

    def _analyze_trend(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        try:
            trend = analyze_cost_trend(self._db, days=30)
        except Exception:
            return results

        if trend.get("insufficient_data"):
            return results

        direction = trend.get("direction", "stable")
        slope = trend.get("daily_slope_rmb", 0)

        if direction == "increasing" and slope > 0.002:
            monthly_increase = slope * 30
            results.append({
                "type": "trend",
                "severity": "warning" if slope > 0.01 else "info",
                "title": "成本呈上升趋势",
                "description": (
                    f"过去 30 天日均增长 ¥{slope:.4f}，"
                    f"按此趋势每月将增加 ¥{monthly_increase:.2f}。"
                    f"波动率: {trend.get('volatility', 0):.1%}。"
                ),
                "estimated_savings_rmb": round(monthly_increase * 0.5, 2),
                "follow_up_question": "分析成本上升的主要原因",
                "details": {
                    "daily_slope_rmb": round(slope, 6),
                    "monthly_projection": round(monthly_increase, 2),
                    "volatility": round(trend.get("volatility", 0), 4),
                    "direction": direction,
                },
            })

        return results

    # ── 汇总 ──────────────────────────────────────────────────────────────

    def _build_summary(self, findings: list[dict[str, Any]]) -> dict[str, Any]:
        critical = sum(1 for f in findings if f["severity"] == "critical")
        warning = sum(1 for f in findings if f["severity"] == "warning")
        info = sum(1 for f in findings if f["severity"] == "info")
        total_savings = sum(f.get("estimated_savings_rmb", 0) for f in findings)

        if critical > 0:
            text = f"检测到 {critical} 个严重问题，建议立即处理。"
        elif warning > 0:
            text = f"检测到 {warning} 个需关注的问题，{info} 个优化建议。"
        elif info > 0:
            text = f"系统运行正常，有 {info} 个优化建议可参考。"
        else:
            text = "系统运行正常，未检测到异常。继续保持！"

        return {
            "text": text,
            "counts": {"critical": critical, "warning": warning, "info": info},
            "total_potential_savings_rmb": round(total_savings, 2),
        }
