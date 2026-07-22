"""Model Router 扩展测试 — 覆盖未测试的分支和边界。

补充 test_model_router.py 中未覆盖的场景:
  - log_routing_decision 写入数据库
  - get_routing_stats 空数据返回
  - get_routing_stats 有数据时的分组统计
  - recommend_model 保守模式详细行为
  - score_complexity 各种边界输入
  - routing 与实际成本计算结合
"""

from __future__ import annotations

import os
import tempfile

import pytest

from src.analysis.model_router import (
    get_routing_stats,
    log_routing_decision,
    recommend_model,
    score_complexity,
)


@pytest.fixture
def db():
    """临时数据库 fixture。"""
    from src.core.database import reset_db

    old = os.environ.get("COST_CONTROL_DB_PATH")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        os.environ["COST_CONTROL_DB_PATH"] = path
        reset_db()
        from src.core.database import get_db as _get
        yield _get()
    finally:
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        os.unlink(path)


class TestScoreComplexityExtended:
    """score_complexity 扩展测试 — 边界输入。"""

    def test_score_complexity_none_prompt(self) -> None:
        """None 提示词应返回 0 复杂度。"""
        result = score_complexity(None, 0)  # type: ignore[arg-type]
        assert result["complexity_score"] == 0.0
        assert result["estimated_tokens"] == 0

    def test_score_complexity_max_tools(self) -> None:
        """最大工具调用数（50）应获高分。"""
        result = score_complexity("test", 50)
        assert result["tool_factor"] >= 0.9, f"tool_factor 应 >= 0.9: {result}"

    def test_score_complexity_exact_midpoint(self) -> None:
        """刚好 50K tokens（一半 context）的复杂度。"""
        text = "x" * 200000  # ~50K tokens (chars/4)
        result = score_complexity(text, 0)
        assert 0.25 <= result["complexity_score"] <= 0.35, (
            f"50K tokens 复杂度应在 0.3 左右: {result['complexity_score']}"
        )

    def test_score_complexity_returns_all_fields(self) -> None:
        """返回结果应包含所有必需字段。"""
        result = score_complexity("test prompt", 3)
        required_fields = [
            "complexity_score", "length_factor", "tool_factor",
            "estimated_tokens", "tool_count",
        ]
        for field in required_fields:
            assert field in result, f"缺少字段: {field}"


class TestRecommendModelExtended:
    """recommend_model 扩展测试。"""

    def test_recommend_at_local_threshold_boundary(self) -> None:
        """刚好在 local_threshold 边界上的行为。"""
        result = recommend_model(0.30)  # 等于默认 local_threshold
        # <= 0.30 应推荐 local
        assert result["model"] == "deepseek-8b-local", (
            f"0.30 应推荐 local: {result['model']}"
        )

    def test_recommend_just_above_local_threshold(self) -> None:
        """刚好超过 local_threshold 应推荐 flash。"""
        result = recommend_model(0.31)
        assert result["model"] == "deepseek-v4-flash"

    def test_recommend_at_flash_threshold_boundary(self) -> None:
        """刚好在 flash_threshold 边界上的行为。"""
        result = recommend_model(0.70)  # 等于默认 flash_threshold
        assert result["model"] in ("deepseek-v4-pro", "deepseek-v4-flash"), (
            f"0.70 边界行为: {result['model']}"
        )

    def test_conservative_mode_shifts_up(self) -> None:
        """保守模式应将阈值上移 0.1，优先推荐便宜模型。"""
        # 默认 0.30 + 0.10 = 0.40
        result = recommend_model(0.35, thresholds={"conservative_mode": True})
        assert result["model"] == "deepseek-8b-local", (
            f"保守模式 0.35 应推荐 local: {result['model']}"
        )
        assert "conservative" in result["reason"].lower(), (
            f"reason 应包含 conservative: {result['reason']}"
        )

    def test_custom_thresholds_flash_boundary(self) -> None:
        """自定义 local_threshold=0.5, flash_threshold=0.8。"""
        result = recommend_model(0.6, thresholds={
            "local_threshold": 0.5,
            "flash_threshold": 0.8,
            "conservative_mode": False,
        })
        assert result["model"] == "deepseek-v4-flash"


class TestRoutingStats:
    """get_routing_stats 测试。"""

    def test_routing_stats_empty_db(self, db) -> None:
        """空数据库应返回零记录统计。"""
        stats = get_routing_stats(db)
        assert stats["total_routing_decisions"] == 0
        assert stats["by_model"] == []
        assert stats["potential_savings_rmb"] == 0.0

    def test_routing_stats_with_data(self, db) -> None:
        """有路由记录时应正确分组统计。"""
        # 插入几条路由记录
        for i in range(3):
            log_routing_decision(
                db,
                session_id=f"stats-sess-{i}",
                prompt_text=f"Test prompt {i} " * 10,
                selected_model="deepseek-v4-flash",
            )

        stats = get_routing_stats(db)
        assert stats["total_routing_decisions"] == 3
        assert len(stats["by_model"]) >= 1
        # 应有一个 deepseek-v4-flash 的条目
        flash_stats = [s for s in stats["by_model"] if s["model"] == "deepseek-v4-flash"]
        assert len(flash_stats) == 1
        assert flash_stats[0]["count"] == 3

    def test_routing_stats_multiple_models(self, db) -> None:
        """多个模型的路由统计应正确分组。"""
        log_routing_decision(db, "multi-1", "prompt " * 10, "deepseek-v4-pro")
        log_routing_decision(db, "multi-2", "prompt " * 5, "deepseek-v4-flash")
        log_routing_decision(db, "multi-3", "prompt " * 2, "deepseek-8b-local")

        stats = get_routing_stats(db)
        assert stats["total_routing_decisions"] == 3
        models_seen = {s["model"] for s in stats["by_model"]}
        assert len(models_seen) >= 2, f"应有多模型统计: {models_seen}"


class TestLogRoutingDecision:
    """log_routing_decision 测试。"""

    def test_log_writes_to_database(self, db) -> None:
        """log_routing_decision 应写入 model_router_log 表。"""
        # 需要先创建 session
        db.execute(
            "INSERT INTO sessions (id, model_used, status, started_at) "
            "VALUES ('log-sess-001', 'deepseek-v4-pro', 'active', '2026-01-01T00:00:00')"
        )
        log_routing_decision(
            db,
            session_id="log-sess-001",
            prompt_text="This is a test prompt for routing",
            selected_model="deepseek-v4-flash",
        )

        rows = db.fetch_all(
            "SELECT * FROM model_router_log WHERE session_id = ?",
            ("log-sess-001",),
        )
        assert len(rows) == 1, f"应有一条路由日志: {len(rows)}"
        assert rows[0]["selected_model"] == "deepseek-v4-flash"

    def test_log_prompt_truncated_to_200_chars(self, db) -> None:
        """prompt_snippet 应被截断为 200 字符。"""
        long_prompt = "A" * 500
        log_routing_decision(
            db,
            session_id="trunc-sess",
            prompt_text=long_prompt,
            selected_model="deepseek-v4-flash",
        )

        row = db.fetch_one(
            "SELECT prompt_snippet FROM model_router_log WHERE session_id = ?",
            ("trunc-sess",),
        )
        assert row is not None
        assert len(row["prompt_snippet"]) <= 200, (
            f"prompt_snippet 应 <= 200: {len(row['prompt_snippet'])}"
        )
