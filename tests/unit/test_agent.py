"""单元测试: Optimization Agent — 状态机、瓶颈分析、计划生成、执行、验证。"""

from __future__ import annotations

import contextlib
import os
import tempfile

import pytest

from src.core.database import Database, reset_db


@pytest.fixture
def db():
    """临时 SQLite 数据库 (空)。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    database = Database(db_path)
    yield database
    reset_db()
    with contextlib.suppress(OSError):
        os.unlink(db_path)


def _seed_data(database: Database) -> None:
    """播种测试数据: 3 个会话 + 费用摘要 + 工具事件 + 日聚合 + 预算告警。"""
    sessions = [
        ("sess-001", "proj-x", "deepseek-v4-pro", 0.250, 12000, 500, 30),
        ("sess-002", "proj-x", "deepseek-v4-flash", 0.015, 2000, 100, 5),
        ("sess-003", "proj-y", "deepseek-v4-pro", 0.500, 25000, 1000, 60),
    ]
    for sid, proj, model, cost, _tokens, inp, out in sessions:
        database.insert_session(sid, model_used=model, project_name=proj)
        database.upsert_cost_summary({
            "session_id": sid, "project_name": proj, "model": model,
            "total_input_tokens": inp, "total_output_tokens": out,
            "total_cache_hit_tokens": 0, "total_cost_rmb": cost,
            "api_cost_rmb": cost, "local_cost_rmb": 0.0,
            "tool_calls_count": out, "duration_minutes": 5.0,
            "tokens_per_rmb": int((inp + out) / cost) if cost > 0 else 0,
        })
        database.execute(
            "INSERT INTO tool_events(session_id, tool_name, tool_input_size, "
            "tool_result_size, estimated_input_tokens, estimated_result_tokens) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (sid, "read_file", 100, 500, 50, 200),
        )
        database.execute(
            "INSERT INTO tool_events(session_id, tool_name, tool_input_size, "
            "tool_result_size, estimated_input_tokens, estimated_result_tokens) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (sid, "write_file", 200, 300, 80, 150),
        )

    for day in range(7):
        database.execute(
            "INSERT INTO daily_aggregates(date, total_cost_rmb, total_sessions, total_input_tokens, total_output_tokens) "
            "VALUES (DATE('now', '-' || ? || ' days'), ?, ?, ?, ?)",
            (str(day), 0.5 + day * 0.05, 3, 5000 + day * 200, 0),
        )

    database.upsert_budget("test-budget", monthly_limit=500.0)
    database.insert_alert_log({
        "budget_name": "test-budget", "budget_id": 1,
        "alert_level": "warning", "alert_title": "Test Warning",
        "alert_message": "Budget nearing limit", "channels_used": "console",
        "current_spend": 50.0, "monthly_limit": 500.0, "spend_pct": 10.0,
    })


@pytest.fixture
def populated_db(db):
    """已播种测试数据的数据库。"""
    _seed_data(db)
    return db


# ═══════════════════════════════════════════════════════════════════════════
# Agent 状态机
# ═══════════════════════════════════════════════════════════════════════════

class TestAgentStateMachine:
    """验证 OptimizationAgent 5 阶段状态机转换。"""

    def test_initial_state_is_idle(self):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        assert agent.status == "idle"

    def test_analyze_transitions_to_analyzing_and_back(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        agent.analyze(populated_db, use_llm=False)
        assert agent.status == "idle"

    def test_generate_plan_semi_auto_goes_to_awaiting_approval(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        agent.generate_plan(populated_db, report, mode="semi_auto")
        assert agent.status == "awaiting_approval"

    def test_generate_plan_auto_goes_to_executing(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        agent.generate_plan(populated_db, report, mode="auto")
        assert agent.status == "executing"

    def test_execute_plan_transitions_to_complete(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        agent.execute_plan(populated_db, plan, dry_run=True)
        assert agent.status == "complete"

    def test_verify_execution_transitions(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        agent.execute_plan(populated_db, plan, dry_run=True)
        agent.verify_execution(populated_db, plan)
        assert agent.status == "complete"

    def test_get_status_returns_dict(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        status = agent.get_status()
        assert "status" in status
        assert "current_plan_id" in status
        assert "last_error" in status

    def test_reset_clears_state(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        agent.analyze(populated_db, use_llm=False)
        agent.reset()
        assert agent.status == "idle"
        assert agent.get_status()["current_plan_id"] is None

    def test_invalid_mode_raises_error(self, populated_db):
        from src.agent import OptimizationAgent, OptimizationAgentError
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        with pytest.raises(OptimizationAgentError, match="Invalid mode"):
            agent.generate_plan(populated_db, report, mode="invalid")

    def test_invalid_llm_provider_raises_error(self, populated_db):
        from src.agent import OptimizationAgent, OptimizationAgentError
        agent = OptimizationAgent()
        with pytest.raises(OptimizationAgentError, match="Invalid LLM provider"):
            agent.analyze(populated_db, use_llm=True, llm_provider="invalid")


# ═══════════════════════════════════════════════════════════════════════════
# 瓶颈分析
# ═══════════════════════════════════════════════════════════════════════════

class TestBottleneckAnalysis:
    """验证瓶颈分析功能。"""

    def test_analyze_returns_report_structure(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        assert "bottlenecks" in report
        assert "metrics_summary" in report
        assert "llm_used" in report
        assert report["llm_used"] is False

    def test_analyze_returns_metrics_summary(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        ms = report["metrics_summary"]
        assert ms["table_row_counts"]
        assert "sessions" in ms["table_row_counts"]
        assert ms["model_count"] > 0
        assert ms["tool_types"] > 0

    def test_analyze_bottlenecks_are_sorted_by_severity(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        bottlenecks = report["bottlenecks"]
        severities = [b["severity"] for b in bottlenecks]
        order = {"high": 0, "medium": 1, "low": 2}
        for i in range(len(severities) - 1):
            assert order.get(severities[i], 99) <= order.get(severities[i + 1], 99)

    def test_analyze_empty_database(self, db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(db, use_llm=False)
        assert "bottlenecks" in report
        assert "metrics_summary" in report
        assert report["llm_used"] is False

    def test_analyze_bottlenecks_have_required_fields(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        for b in report["bottlenecks"]:
            assert "category" in b
            assert "severity" in b
            assert "title" in b
            assert "suggestion" in b

    def test_analyze_bottleneck_categories_are_valid(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        valid = {"database", "cache", "code_structure", "model_selection",
                 "token_efficiency", "cost_spike", "tool_optimization",
                 "usage_pattern", "prompt_optimization", "other"}
        for b in report["bottlenecks"]:
            assert b["category"] in valid


# ═══════════════════════════════════════════════════════════════════════════
# 计划生成
# ═══════════════════════════════════════════════════════════════════════════

class TestPlanGeneration:
    """验证优化计划生成。"""

    def test_create_plan_semi_auto_includes_all_actions(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        assert plan["mode"] == "semi_auto"
        assert "actions" in plan
        assert plan["actions_total"] == len(plan["actions"])

    def test_create_plan_auto_only_includes_auto_applicable(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="auto")
        for action in plan["actions"]:
            assert action["auto_applicable"] is True

    def test_plan_actions_have_required_fields(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        for action in plan["actions"]:
            for field in ["action_index", "category", "priority", "title",
                           "estimated_savings_rmb", "risk", "auto_applicable"]:
                assert field in action

    def test_plan_is_persisted(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        assert plan["id"] > 0
        fetched = populated_db.get_agent_plan(plan["id"])
        assert fetched is not None

    def test_plan_actions_sorted_by_priority_then_savings(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        actions = plan["actions"]
        order = {"high": 0, "medium": 1, "low": 2}
        for i in range(len(actions) - 1):
            pri_i = order.get(actions[i]["priority"], 99)
            pri_j = order.get(actions[i + 1]["priority"], 99)
            assert pri_i <= pri_j


# ═══════════════════════════════════════════════════════════════════════════
# 计划执行
# ═══════════════════════════════════════════════════════════════════════════

class TestPlanExecution:
    """验证计划执行。"""

    def test_dry_run_returns_no_changes(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        result = agent.execute_plan(populated_db, plan, dry_run=True)
        assert result["dry_run"] is True
        for r in result["results"]:
            assert r["status"] == "dry_run"

    def test_execute_specific_actions(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        if plan["actions"]:
            result = agent.execute_plan(
                populated_db, plan, action_ids=[plan["actions"][0]["action_index"]],
                dry_run=True,
            )
            assert result["total_actions"] == 1

    def test_execute_empty_actions(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        # Create a plan with no actions
        plan["actions"] = []
        result = agent.execute_plan(populated_db, plan, dry_run=True)
        assert result["executed"] == 0


# ═══════════════════════════════════════════════════════════════════════════
# 执行验证
# ═══════════════════════════════════════════════════════════════════════════

class TestExecutionVerification:
    """验证执行后验证功能。"""

    def test_verify_execution_returns_structure(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        report = agent.analyze(populated_db, use_llm=False)
        plan = agent.generate_plan(populated_db, report, mode="semi_auto")
        agent.execute_plan(populated_db, plan, dry_run=True)
        result = agent.verify_execution(populated_db, plan)
        assert "verified" in result
        assert "failed" in result
        assert "verifications" in result

    def test_verify_with_empty_plan(self, populated_db):
        from src.agent import OptimizationAgent
        agent = OptimizationAgent()
        plan = {"actions": []}
        result = agent.verify_execution(populated_db, plan)
        assert result["verified"] == 0
        assert result["failed"] == 0


# ═══════════════════════════════════════════════════════════════════════════
# Agent Plan CRUD
# ═══════════════════════════════════════════════════════════════════════════

class TestAgentPlanCRUD:
    """验证 Agent Plan 数据库操作。"""

    def test_create_and_get_plan(self, db):
        plan_id = db.create_agent_plan({
            "status": "draft", "mode": "semi_auto",
            "bottlenecks_json": '[]', "actions_json": '[]',
        })
        assert plan_id > 0
        row = db.get_agent_plan(plan_id)
        assert row is not None
        assert dict(row)["status"] == "draft"

    def test_list_plans(self, db):
        db.create_agent_plan({"status": "draft"})
        db.create_agent_plan({"status": "complete"})
        rows = db.list_agent_plans()
        assert len(rows) >= 2

    def test_list_plans_filter_by_status(self, db):
        db.create_agent_plan({"status": "draft"})
        db.create_agent_plan({"status": "complete"})
        rows = db.list_agent_plans(status="draft")
        for r in rows:
            assert dict(r)["status"] == "draft"

    def test_update_plan_status(self, db):
        plan_id = db.create_agent_plan({"status": "draft"})
        ok = db.update_agent_plan_status(plan_id, "complete", actions_executed=5)
        assert ok is True
        row = db.get_agent_plan(plan_id)
        assert dict(row)["status"] == "complete"
        assert dict(row)["actions_executed"] == 5

    def test_count_plans(self, db):
        initial = db.count_agent_plans()
        db.create_agent_plan({"status": "draft"})
        assert db.count_agent_plans() == initial + 1

    def test_agent_execution_create_and_list(self, db):
        eid = db.create_agent_execution({
            "plan_id": 1, "action_index": 0,
            "action_title": "Test Action", "category": "model_selection",
            "mode": "auto", "status": "completed",
        })
        assert eid > 0
        rows = db.list_agent_executions(plan_id=1)
        assert len(rows) >= 1

    def test_agent_execution_stats(self, db):
        db.create_agent_execution({
            "plan_id": 1, "action_index": 0,
            "action_title": "Test", "category": "cache",
            "status": "completed", "savings_achieved_rmb": 0.05,
        })
        stats = db.get_agent_execution_stats()
        assert stats["total_executions"] >= 1
        assert stats["completed_count"] >= 1
