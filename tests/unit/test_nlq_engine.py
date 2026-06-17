"""NLQ 引擎测试 — 模板匹配、SQL 验证和查询流程。"""

import pytest

from src.analysis.nlq_engine import (
    PREBUILT_TEMPLATES,
    NLQEngine,
    _match_template,
    _validate_sql,
)
from src.core.database import Database


class TestSQLValidation:
    def test_select_passes(self):
        assert _validate_sql("SELECT * FROM cost_summaries") is True

    def test_select_with_where_passes(self):
        assert _validate_sql("SELECT * FROM budgets WHERE enabled = 1") is True

    def test_insert_blocked(self):
        assert _validate_sql("INSERT INTO sessions VALUES (1)") is False

    def test_delete_blocked(self):
        assert _validate_sql("DELETE FROM sessions WHERE id = 1") is False

    def test_drop_blocked(self):
        assert _validate_sql("DROP TABLE sessions") is False

    def test_update_blocked(self):
        assert _validate_sql("UPDATE sessions SET status = 'done'") is False

    def test_exec_blocked(self):
        assert _validate_sql("EXEC sp_dangerous") is False

    def test_empty_string_blocked(self):
        assert _validate_sql("") is False

    def test_leading_whitespace_select(self):
        assert _validate_sql("   SELECT 1") is True


class TestTemplateMatching:
    def test_cost_keyword_chinese(self):
        result = _match_template("哪些项目花费最多？")
        assert result is not None
        assert "project_name" in result["sql"]

    def test_trend_keyword_chinese(self):
        result = _match_template("最近成本趋势怎么样")
        assert result is not None
        assert result["chart"]["chart_type"] == "line"

    def test_model_keyword_chinese(self):
        result = _match_template("各模型的分布如何")
        assert result is not None
        assert result["chart"]["chart_type"] == "pie"

    def test_anomaly_keyword_chinese(self):
        result = _match_template("有哪些异常高的会话")
        assert result is not None
        assert "AVG(total_cost_rmb)" in result["sql"]

    def test_budget_keyword_chinese(self):
        result = _match_template("当前预算使用情况")
        assert result is not None
        assert "budgets" in result["sql"]

    def test_total_cost_keyword(self):
        result = _match_template("总共花了多少钱")
        assert result is not None
        assert result["chart"] is None  # no chart for this template

    def test_no_match_returns_none(self):
        result = _match_template("xyzzy foobar blarg")
        assert result is None

    def test_template_count(self):
        assert len(PREBUILT_TEMPLATES) >= 6


class TestNLQEngine:
    def test_ask_with_template(self, db: Database):
        db.execute(
            "INSERT INTO sessions (id, model_used, project_name, status, started_at) "
            "VALUES ('s1', 'deepseek-v4', 'proj-a', 'active', '2026-01-01T00:00:00')"
        )
        db.execute(
            "INSERT INTO cost_summaries (session_id, project_name, model, total_cost_rmb) "
            "VALUES ('s1', 'proj-a', 'deepseek-v4', 0.5)"
        )
        engine = NLQEngine(db)
        result = engine.ask("哪些项目花费最多？")
        assert result["source"] == "template"
        assert len(result["data"]) >= 0
        assert result["sql_query"] is not None

    def test_ask_fallback_on_unknown(self, db: Database):
        engine = NLQEngine(db)
        result = engine.ask("xyzzy unknown question 12345")
        assert result["source"] == "fallback"
        assert "抱歉" in result["answer"]

    def test_ask_returns_structure(self, db: Database):
        engine = NLQEngine(db)
        result = engine.ask("哪些项目花费最多？")
        for key in ("answer", "data", "sql_query", "chart_config", "source"):
            assert key in result


@pytest.fixture
def db():
    import os
    import tempfile

    from src.core.database import reset_db

    old = os.environ.get("COST_CONTROL_DB_PATH")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        os.environ["COST_CONTROL_DB_PATH"] = path
        reset_db()
        from src.core.database import get_db as _get
        database = _get()
        yield database
    finally:
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        os.unlink(path)
