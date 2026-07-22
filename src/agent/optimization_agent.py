"""优化代理 — 五阶段状态机，智能成本优化。

阶段：idle → analyzing → planning → awaiting_approval → executing → verifying → complete

代理编排瓶颈分析、计划生成和受控执行。
execution of optimization actions in auto or semi-auto mode.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from src.agent.bottleneck_analyzer import analyze_bottlenecks
from src.agent.optimization_planner import create_plan
from src.analysis.action_executor import execute_finding
from src.analysis.auto_apply import auto_apply_recommendations
from src.analysis.settings_loader import get_agent_config
from src.core.database import Database

VALID_MODES = frozenset({"auto", "semi_auto", "dry_run"})
VALID_STATUSES = frozenset({
    "idle", "analyzing", "planning", "awaiting_approval",
    "executing", "verifying", "complete",
})


class OptimizationAgentError(Exception):
    """Raised when an agent operation fails."""


class OptimizationAgent:
    """Stateful optimization agent that discovers and executes cost optimizations.

    Usage::

        agent = OptimizationAgent()
        report = agent.analyze(db, use_llm=False)
        plan = agent.generate_plan(db, report, mode="semi_auto")
        result = agent.execute_plan(db, plan, dry_run=False)
    """

    def __init__(self) -> None:
        self._status = "idle"
        self._current_plan_id: int | None = None
        self._last_error: str | None = None

    # ── Public API ────────────────────────────────────────────────────────

    @property
    def status(self) -> str:
        return self._status

    def analyze(self, db: Database, use_llm: bool = False,
                llm_provider: str = "ollama") -> dict[str, Any]:
        """Collect metrics, detect anomalies, and identify bottlenecks.

        Returns a BottleneckReport dict ready for plan generation.
        """
        self._status = "analyzing"
        self._last_error = None
        try:
            if llm_provider not in ("ollama", "deepseek"):
                raise OptimizationAgentError(
                    f"Invalid LLM provider '{llm_provider}'. Valid: ollama, deepseek"
                )
            report = analyze_bottlenecks(db, use_llm=use_llm, llm_provider=llm_provider)
            self._status = "idle"
            return report
        except Exception as exc:
            self._status = "idle"
            self._last_error = str(exc)
            raise OptimizationAgentError(str(exc)) from exc

    def generate_plan(self, db: Database, bottleneck_report: dict,
                      mode: str = "semi_auto") -> dict[str, Any]:
        """Create an optimization plan from a bottleneck report.

        Args:
            db: Database instance.
            bottleneck_report: Output from analyze().
            mode: "auto" or "semi_auto".

        Returns:
            Structured plan dict.
        """
        if mode not in ("auto", "semi_auto"):
            raise OptimizationAgentError(
                f"Invalid mode '{mode}'. Valid: auto, semi_auto"
            )

        self._status = "planning"
        self._last_error = None
        try:
            plan = create_plan(bottleneck_report, db, mode=mode)
            # Persist the plan
            plan_id = db.create_agent_plan({
                "status": "draft",
                "mode": mode,
                "bottlenecks_json": json.dumps(
                    bottleneck_report.get("bottlenecks", []), ensure_ascii=False, default=str
                ),
                "actions_json": json.dumps(
                    plan["actions"], ensure_ascii=False, default=str
                ),
                "total_estimated_savings_rmb": plan["total_estimated_savings_rmb"],
                "actions_total": plan["actions_total"],
                "llm_used": plan.get("llm_used", False),
                "llm_provider": plan.get("llm_provider"),
            })
            self._current_plan_id = plan_id
            plan["id"] = plan_id

            if mode == "auto":
                self._status = "executing"
            else:
                self._status = "awaiting_approval"
            return plan
        except Exception as exc:
            self._status = "idle"
            self._last_error = str(exc)
            raise OptimizationAgentError(str(exc)) from exc

    def execute_plan(self, db: Database, plan: dict,
                     action_ids: list[int] | None = None,
                     dry_run: bool = False) -> dict[str, Any]:
        """Execute a plan's actions.

        Args:
            db: Database instance.
            plan: The plan dict (must contain 'id' and 'actions').
            action_ids: Specific action indexes to execute (None = all).
            dry_run: If True, simulate execution without writing changes.

        Returns:
            Execution result with per-action outcomes.
        """
        self._status = "executing"
        self._last_error = None
        plan_id = plan.get("id", self._current_plan_id or 0)
        actions = plan.get("actions", [])
        mode = "dry_run" if dry_run else plan.get("mode", "semi_auto")

        if action_ids is not None:
            actions = [a for a in actions if a["action_index"] in action_ids]

        if not actions:
            self._status = "idle"
            return {"executed": 0, "results": [], "total_savings_rmb": 0, "dry_run": dry_run}

        results = []
        executed = 0
        total_savings = 0.0

        try:
            for action in actions:
                result_entry = self._execute_single_action(
                    db, plan_id, action, mode, dry_run,
                )
                results.append(result_entry)
                if result_entry["status"] == "completed":
                    executed += 1
                    total_savings += result_entry.get("savings_achieved_rmb", 0)

            # Update plan totals
            if not dry_run and plan_id > 0:
                current = db.get_agent_plan(plan_id)
                prev_executed = current["actions_executed"] if current else 0
                db.update_agent_plan_status(
                    plan_id, "complete",
                    actions_executed=prev_executed + executed,
                    total_actual_savings_rmb=round(
                        (current["total_actual_savings_rmb"] if current else 0) + total_savings, 6
                    ),
                    completed_at=datetime.now(UTC).isoformat(),
                )

            self._status = "complete"
            return {
                "executed": executed,
                "total_actions": len(actions),
                "results": results,
                "total_savings_rmb": round(total_savings, 6),
                "dry_run": dry_run,
                "plan_id": plan_id,
            }
        except Exception as exc:
            self._status = "idle"
            self._last_error = str(exc)
            raise OptimizationAgentError(str(exc)) from exc

    def verify_execution(self, db: Database, plan: dict) -> dict[str, Any]:
        """Verify the outcome of an executed plan by running verification queries."""
        self._status = "verifying"
        self._last_error = None
        actions = plan.get("actions", [])
        verifications = []

        try:
            for action in actions:
                query = action.get("verification_query", "")
                if query:
                    try:
                        params = action.get("verification_params", ())
                        rows = db.fetch_all(query, params)
                        verifications.append({
                            "action_index": action["action_index"],
                            "title": action["title"],
                            "query": query,
                            "result_summary": f"Returned {len(rows)} rows",
                            "status": "verified",
                        })
                    except Exception as e:
                        verifications.append({
                            "action_index": action["action_index"],
                            "title": action["title"],
                            "query": query,
                            "error": str(e),
                            "status": "failed",
                        })

            self._status = "complete"
            return {"verified": len([v for v in verifications if v["status"] == "verified"]),
                    "failed": len([v for v in verifications if v["status"] == "failed"]),
                    "verifications": verifications}
        except Exception as exc:
            self._status = "idle"
            self._last_error = str(exc)
            raise OptimizationAgentError(str(exc)) from exc

    def get_status(self) -> dict[str, Any]:
        """Return current agent status."""
        return {
            "status": self._status,
            "current_plan_id": self._current_plan_id,
            "last_error": self._last_error,
        }

    def reset(self) -> None:
        """Reset the agent to idle state."""
        self._status = "idle"
        self._current_plan_id = None
        self._last_error = None

    # ── Internal ──────────────────────────────────────────────────────────

    def _execute_single_action(self, db: Database, plan_id: int,
                                action: dict, mode: str,
                                dry_run: bool) -> dict:
        """使用 Action Executor 执行真实优化操作。"""
        result_data: dict[str, Any] = {
            "action_index": action["action_index"],
            "title": action["title"],
            "category": action["category"],
            "mode": mode,
        }

        if dry_run:
            result_data["status"] = "dry_run"
            result_data["savings_achieved_rmb"] = action.get("estimated_savings_rmb", 0)
            result_data["note"] = "Dry run — no changes applied"
            return result_data

        rule_name = action.get("title", "")
        try:
            log_entries = db.fetch_all(
                """SELECT ol.*, r.rule_type, r.severity
                   FROM optimization_log ol
                   JOIN optimization_rules r ON r.id = ol.rule_id
                   WHERE ol.was_applied = 0
                     AND r.rule_name = ?
                   ORDER BY ol.potential_savings_rmb DESC
                   LIMIT 1""",
                (rule_name,),
            )
            if log_entries:
                entry = dict(log_entries[0])
                entry["category"] = action.get("category", "")
                entry["rule_type"] = entry.get("rule_type", "")
                exec_result = execute_finding(db, entry, dry_run=dry_run)
                result_data["status"] = "completed"
                result_data["savings_achieved_rmb"] = exec_result.get("savings_rmb", 0)
                result_data["action_id"] = exec_result.get("action_id")
                result_data["preview"] = exec_result.get("preview", "")
            else:
                config = get_agent_config()
                threshold = config.get("auto_approve_threshold", 0.85)
                apply_result = auto_apply_recommendations(db, threshold=threshold)
                result_data["status"] = "completed"
                result_data["savings_achieved_rmb"] = round(
                    apply_result.get("total_savings_applied", 0), 6
                )
                result_data["note"] = "Auto-applied (no matching log entry for real execution)"
        except Exception as e:
            result_data["status"] = "failed"
            result_data["error"] = str(e)
            result_data["savings_achieved_rmb"] = 0.0
            result_data["note"] = f"Category '{action['category']}' requires manual execution"

        # Persist execution log
        if plan_id > 0:
            db.create_agent_execution({
                "plan_id": plan_id,
                "action_index": action["action_index"],
                "action_title": action["title"],
                "category": action["category"],
                "mode": mode,
                "result_json": json.dumps(result_data, ensure_ascii=False, default=str),
                "savings_achieved_rmb": result_data.get("savings_achieved_rmb", 0),
                "status": result_data["status"],
            })

        return result_data
