"""Phase 9: Custom Rule Builder tests — ~35 tests."""

import contextlib
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """TestClient backed by a fresh temp database."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    from src.core.database import reset_db
    reset_db()
    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        from src.core.rate_limiter import get_rate_limiter
        get_rate_limiter().clear()
        yield tc
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    reset_db()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def db():
    """Direct Database instance for unit tests."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    from src.core.database import get_db, reset_db
    reset_db()
    db_inst = get_db()
    yield db_inst
    reset_db()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


# ── Database Rule CRUD ───────────────────────────────────────────────────────

class TestDatabaseRuleCRUD:
    def test_insert_rule(self, db):
        rid = db.insert_rule("my-rule", "custom_sql", "Test suggestion",
                             severity="high", condition_sql="SELECT session_id FROM sessions",
                             threshold=10.0)
        assert rid == 9  # after 8 seed rules
        row = db.fetch_one("SELECT * FROM optimization_rules WHERE id = ?", (rid,))
        assert row["rule_name"] == "my-rule"
        assert row["severity"] == "high"

    def test_insert_rule_defaults(self, db):
        rid = db.insert_rule("simple-rule", "custom_sql", "Simple")
        assert rid >= 9
        row = db.fetch_one("SELECT * FROM optimization_rules WHERE id = ?", (rid,))
        assert row["severity"] == "medium"
        assert bool(row["enabled"]) is True

    def test_update_rule(self, db):
        rid = db.insert_rule("updatable", "custom_sql", "Original",
                             severity="low")
        ok = db.update_rule(rid, suggestion="Updated suggestion", severity="high")
        assert ok is True
        row = db.fetch_one("SELECT * FROM optimization_rules WHERE id = ?", (rid,))
        assert row["suggestion"] == "Updated suggestion"
        assert row["severity"] == "high"

    def test_update_seed_rule_blocked(self, db):
        ok = db.update_rule(1, suggestion="hacked")
        assert ok is False

    def test_delete_rule(self, db):
        rid = db.insert_rule("deletable", "custom_sql", "To delete")
        ok = db.delete_rule(rid)
        assert ok is True
        row = db.fetch_one("SELECT * FROM optimization_rules WHERE id = ?", (rid,))
        assert row is None

    def test_delete_seed_rule_blocked(self, db):
        ok = db.delete_rule(1)
        assert ok is False

    def test_delete_nonexistent(self, db):
        ok = db.delete_rule(999)
        assert ok is False

    def test_update_nonexistent(self, db):
        ok = db.update_rule(999, suggestion="x")
        assert ok is False

    def test_seed_rules_exist(self, db):
        row = db.fetch_one("SELECT COUNT(*) as cnt FROM optimization_rules WHERE id <= 8")
        assert row["cnt"] == 8


# ── SQL Validation ───────────────────────────────────────────────────────────

class TestSQLValidation:
    def test_valid_select(self, db):
        from src.analysis.rule_engine import validate_rule_sql
        valid, error = validate_rule_sql(
            "SELECT session_id FROM cost_summaries WHERE total_cost_rmb > 1"
        )
        assert valid is True
        assert error == ""

    def test_rejects_empty(self, db):
        from src.analysis.rule_engine import validate_rule_sql
        valid, error = validate_rule_sql("")
        assert valid is False
        assert "empty" in error.lower()

    def test_rejects_insert(self, db):
        from src.analysis.rule_engine import validate_rule_sql
        valid, error = validate_rule_sql("INSERT INTO sessions VALUES (1)")
        assert valid is False
        assert "INSERT" in error

    def test_rejects_update(self, db):
        from src.analysis.rule_engine import validate_rule_sql
        valid, error = validate_rule_sql("UPDATE sessions SET status='x'")
        assert valid is False
        assert "UPDATE" in error

    def test_rejects_delete(self, db):
        from src.analysis.rule_engine import validate_rule_sql
        valid, error = validate_rule_sql("DELETE FROM sessions")
        assert valid is False

    def test_rejects_drop(self, db):
        from src.analysis.rule_engine import validate_rule_sql
        valid, error = validate_rule_sql("DROP TABLE sessions")
        assert valid is False

    def test_rejects_no_session_id(self, db):
        from src.analysis.rule_engine import validate_rule_sql
        valid, error = validate_rule_sql("SELECT * FROM sessions")
        assert valid is False
        assert "session_id" in error.lower()


# ── Test Rule (Dry Run) ──────────────────────────────────────────────────────

class TestRuleDryRun:
    def _seed_data(self, db):
        db.insert_session("s1", "deepseek-v4-pro", project_name="test")
        db.upsert_cost_summary({
            "session_id": "s1", "project_name": "test", "model": "deepseek-v4-pro",
            "total_input_tokens": 1000, "total_output_tokens": 500,
            "total_cache_hit_tokens": 0, "total_cost_rmb": 2.5,
            "api_cost_rmb": 2.5, "local_cost_rmb": 0.0,
            "tool_calls_count": 2, "duration_minutes": 5.0,
            "tokens_per_rmb": 600,
        })

    def test_test_rule_finds_violations(self, db):
        from src.analysis.rule_engine import test_rule
        self._seed_data(db)
        result = test_rule(db, {
            "condition_sql": "SELECT session_id, total_cost_rmb as input_tokens FROM cost_summaries WHERE total_cost_rmb > ?",
            "threshold": 1.0,
            "suggestion": "Cost too high",
            "rule_name": "test-rule",
            "severity": "high",
        })
        assert result["valid"] is True
        assert result["total_violations"] >= 1
        assert len(result["findings"]) >= 1

    def test_test_rule_no_violations(self, db):
        from src.analysis.rule_engine import test_rule
        self._seed_data(db)
        result = test_rule(db, {
            "condition_sql": "SELECT session_id, total_cost_rmb as input_tokens FROM cost_summaries WHERE total_cost_rmb > ?",
            "threshold": 100.0,
            "suggestion": "Cost too high",
            "rule_name": "test-rule",
            "severity": "low",
        })
        assert result["valid"] is True
        assert result["total_violations"] == 0

    def test_test_rule_invalid_sql(self, db):
        from src.analysis.rule_engine import test_rule
        result = test_rule(db, {
            "condition_sql": "DROP TABLE sessions",
            "threshold": 0,
            "suggestion": "bad",
            "rule_name": "bad-rule",
        })
        assert result["valid"] is False
        assert result["error"] is not None


# ── API Endpoints ────────────────────────────────────────────────────────────

class TestAPIRuleCRUD:
    def test_create_rule(self, client):
        resp = client.post("/api/v1/optimization/rules", json={
            "rule_name": "api-rule",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM cost_summaries WHERE total_cost_rmb > ?",
            "threshold": 5.0,
            "suggestion": "API created rule detected expensive session",
            "severity": "high",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "api-rule"
        assert data["type"] == "custom_sql"

    def test_create_rule_duplicate(self, client):
        client.post("/api/v1/optimization/rules", json={
            "rule_name": "dup-rule",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM sessions",
            "threshold": 1.0,
            "suggestion": "dup",
            "severity": "low",
        })
        resp = client.post("/api/v1/optimization/rules", json={
            "rule_name": "dup-rule",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM sessions",
            "threshold": 1.0,
            "suggestion": "dup again",
            "severity": "low",
        })
        assert resp.status_code == 409

    def test_create_rule_invalid_sql(self, client):
        resp = client.post("/api/v1/optimization/rules", json={
            "rule_name": "bad-rule",
            "rule_type": "custom_sql",
            "condition_sql": "DELETE FROM sessions",
            "threshold": 1.0,
            "suggestion": "bad",
            "severity": "low",
        })
        assert resp.status_code == 422

    def test_update_custom_rule(self, client):
        client.post("/api/v1/optimization/rules", json={
            "rule_name": "update-me",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM sessions",
            "threshold": 1.0,
            "suggestion": "original",
            "severity": "low",
        })
        resp = client.put("/api/v1/optimization/rules/9", json={
            "suggestion": "updated suggestion",
            "severity": "high",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["suggestion"] == "updated suggestion"
        assert data["severity"] == "high"

    def test_update_seed_rule_forbidden(self, client):
        resp = client.put("/api/v1/optimization/rules/1", json={
            "suggestion": "hacked",
        })
        assert resp.status_code == 403

    def test_delete_custom_rule(self, client):
        client.post("/api/v1/optimization/rules", json={
            "rule_name": "delete-me",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM sessions",
            "threshold": 1.0,
            "suggestion": "bye",
            "severity": "low",
        })
        resp = client.delete("/api/v1/optimization/rules/9")
        assert resp.status_code == 200

    def test_delete_seed_rule_forbidden(self, client):
        resp = client.delete("/api/v1/optimization/rules/1")
        assert resp.status_code == 403

    def test_delete_nonexistent(self, client):
        resp = client.delete("/api/v1/optimization/rules/999")
        assert resp.status_code == 404

    def test_rules_list_includes_custom(self, client):
        client.post("/api/v1/optimization/rules", json={
            "rule_name": "list-me",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM sessions",
            "threshold": 1.0,
            "suggestion": "list",
            "severity": "low",
        })
        resp = client.get("/api/v1/optimization/rules")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 9  # 8 seed + 1 custom

    def test_rule_test_endpoint(self, client):
        resp = client.post("/api/v1/optimization/rules/test", json={
            "rule_name": "test-rule",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM cost_summaries WHERE total_cost_rmb > ?",
            "threshold": 1.0,
            "suggestion": "test",
            "severity": "low",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is True
        assert "total_violations" in data

    def test_rule_test_endpoint_invalid_sql(self, client):
        resp = client.post("/api/v1/optimization/rules/test", json={
            "rule_name": "bad",
            "rule_type": "custom_sql",
            "condition_sql": "DROP TABLE x",
            "threshold": 1.0,
            "suggestion": "bad",
            "severity": "low",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is False

    def test_templates_endpoint(self, client):
        resp = client.get("/api/v1/optimization/rules/templates")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 4
        assert data[0]["name"] == "Expensive Session Detector"

    def test_update_rule_name_conflict(self, client):
        client.post("/api/v1/optimization/rules", json={
            "rule_name": "r1",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM sessions",
            "threshold": 1.0,
            "suggestion": "r1",
            "severity": "low",
        })
        client.post("/api/v1/optimization/rules", json={
            "rule_name": "r2",
            "rule_type": "custom_sql",
            "condition_sql": "SELECT session_id FROM sessions",
            "threshold": 1.0,
            "suggestion": "r2",
            "severity": "low",
        })
        # Try to rename rule 9 to 'r2' which is taken by rule 10
        resp = client.put("/api/v1/optimization/rules/9", json={"rule_name": "r2"})
        assert resp.status_code == 409
