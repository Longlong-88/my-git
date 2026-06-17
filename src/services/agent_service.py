"""Agent 服务 — 优化代理的业务逻辑层。

封装 OptimizationAgent 状态机，提供验证、持久化
和 API 友好的响应格式化。
"""

from __future__ import annotations

from typing import Any

from src.agent.optimization_agent import OptimizationAgent
from src.analysis.settings_loader import VALID_LLM_PROVIDERS
from src.core.database import Database
from src.utils import parse_json

VALID_MODES = frozenset({"auto", "semi_auto"})
VALID_SEVERITIES = frozenset({"high", "medium", "low"})


class AgentServiceError(Exception):
    """Raised when an agent operation receives invalid parameters."""


class AgentService:
    """Business logic for Optimisation Agent — analysis, planning, execution."""

    def __init__(self, db: Database) -> None:
        self._db = db
        self._agent = OptimizationAgent()

    def start_analysis(self, use_llm: bool = False,
                       llm_provider: str = "ollama") -> dict[str, Any]:
        """Run bottleneck analysis and return the report."""
        if use_llm and llm_provider not in VALID_LLM_PROVIDERS:
            raise AgentServiceError(
                f"无效的 LLM 提供商 '{llm_provider}'。有效值：{sorted(VALID_LLM_PROVIDERS)}"
            )
        return self._agent.analyze(self._db, use_llm=use_llm, llm_provider=llm_provider)

    def create_plan(self, report: dict, mode: str = "semi_auto") -> dict[str, Any]:
        """Generate and persist an optimization plan from a bottleneck report."""
        if mode not in VALID_MODES:
            raise AgentServiceError(
                f"无效的模式 '{mode}'。有效值：{sorted(VALID_MODES)}"
            )
        return self._agent.generate_plan(self._db, report, mode=mode)

    def get_plan(self, plan_id: int) -> dict[str, Any]:
        """Fetch a plan by ID, deserializing JSON fields."""
        row = self._db.get_agent_plan(plan_id)
        if not row:
            raise AgentServiceError(f"代理计划 {plan_id} 未找到")
        return self._deserialize_plan(row)

    def list_plans(self, limit: int = 20, offset: int = 0,
                   status: str | None = None) -> dict[str, Any]:
        """List plans with pagination."""
        rows = self._db.list_agent_plans(limit=limit, offset=offset, status=status)
        total = self._db.count_agent_plans(status=status)
        items = []
        for r in rows:
            r_dict = dict(r)
            items.append({
                "id": r_dict["id"],
                "title": f"Plan #{r_dict['id']} — {r_dict['status']}",
                "status": r_dict["status"],
                "mode": r_dict["mode"],
                "actions_total": r_dict["actions_total"],
                "actions_executed": r_dict["actions_executed"],
                "total_estimated_savings_rmb": r_dict["total_estimated_savings_rmb"],
                "total_actual_savings_rmb": r_dict["total_actual_savings_rmb"],
                "llm_used": bool(r_dict["llm_used"]),
                "created_at": str(r_dict["created_at"]) if r_dict.get("created_at") else None,
            })
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def execute_plan(self, plan_id: int, action_ids: list[int] | None = None,
                     dry_run: bool = False) -> dict[str, Any]:
        """Execute a plan (or specific actions within it)."""
        plan = self.get_plan(plan_id)
        if plan["status"] not in ("draft", "awaiting_approval"):
            raise AgentServiceError(
                f"计划 {plan_id} 处于状态 '{plan['status']}'，无法执行"
            )
        return self._agent.execute_plan(
            self._db, plan, action_ids=action_ids, dry_run=dry_run,
        )

    def get_execution_history(self, plan_id: int | None = None,
                               limit: int = 50, offset: int = 0) -> dict[str, Any]:
        """Get execution history, optionally filtered by plan."""
        rows = self._db.list_agent_executions(plan_id=plan_id, limit=limit, offset=offset)
        items = []
        for r in rows:
            r_dict = dict(r)
            items.append({
                "id": r_dict["id"],
                "plan_id": r_dict["plan_id"],
                "action_index": r_dict["action_index"],
                "action_title": r_dict["action_title"],
                "category": r_dict["category"],
                "mode": r_dict["mode"],
                "status": r_dict["status"],
                "savings_achieved_rmb": r_dict["savings_achieved_rmb"],
                "created_at": str(r_dict["created_at"]) if r_dict.get("created_at") else None,
            })
        return {"items": items, "total": len(items), "limit": limit, "offset": offset}

    def get_status(self) -> dict[str, Any]:
        return self._agent.get_status()

    def get_stats(self) -> dict[str, Any]:
        return self._db.get_agent_execution_stats()

    def _deserialize_plan(self, row) -> dict[str, Any]:
        r = dict(row)
        bottlenecks = parse_json(r.get("bottlenecks_json"), [])
        actions = parse_json(r.get("actions_json"), [])
        return {
            "id": r["id"],
            "status": r["status"],
            "mode": r["mode"],
            "bottlenecks": bottlenecks,
            "actions": actions,
            "total_estimated_savings_rmb": r["total_estimated_savings_rmb"],
            "total_actual_savings_rmb": r["total_actual_savings_rmb"],
            "actions_total": r["actions_total"],
            "actions_executed": r["actions_executed"],
            "llm_used": bool(r["llm_used"]),
            "llm_provider": r.get("llm_provider"),
            "metrics_summary": None,
            "created_at": str(r["created_at"]) if r.get("created_at") else None,
            "completed_at": str(r["completed_at"]) if r.get("completed_at") else None,
        }
