"""P8 监控端点集成测试 — 深度健康检查、SLO、慢查询、审计日志。"""

from __future__ import annotations


class TestDeepHealth:
    def test_deep_health_returns_ok(self, client):
        resp = client.get("/api/v1/monitoring/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("ok", "degraded")
        assert "uptime_seconds" in data
        assert len(data["dependencies"]) >= 2  # db + redis
        assert data["disk_free_mb"] is None or data["disk_free_mb"] > 0

    def test_deep_health_db_dependency(self, client):
        resp = client.get("/api/v1/monitoring/health")
        data = resp.json()
        db_dep = next(d for d in data["dependencies"] if d["name"] == "database")
        assert db_dep["healthy"] is True
        assert db_dep["latency_ms"] is not None
        assert db_dep["latency_ms"] > 0


class TestSLO:
    def test_slo_returns_structure(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/slo?window_days=7", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["overall"] in ("compliant", "violation")
        assert len(data["slos"]) == 3
        indicators = [s["indicator"] for s in data["slos"]]
        assert "availability" in indicators
        assert "latency_p95" in indicators
        assert "freshness" in indicators

    def test_slo_each_indicator_has_met_field(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/slo", headers=auth_headers)
        for slo in resp.json()["slos"]:
            assert "met" in slo
            assert isinstance(slo["met"], bool)
            assert "current" in slo
            assert "target" in slo

    def test_slo_window_validation(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/slo?window_days=0", headers=auth_headers)
        assert resp.status_code == 422


class TestSlowSessions:
    def test_slow_sessions_empty_db(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/slow-sessions", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 0
        assert isinstance(data["data"], list)

    def test_slow_sessions_invalid_threshold(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/slow-sessions?min_duration_minutes=0.1", headers=auth_headers)
        assert resp.status_code == 422

    def test_latency_stats_empty_db(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/latency-stats", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data["data"], list)
        assert data["days"] == 7


class TestAuditLogs:
    def test_list_audit_logs_empty(self, client, auth_headers):
        resp = client.get("/api/v1/audit-logs", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert isinstance(data["data"], list)

    def test_audit_actions_empty(self, client, auth_headers):
        resp = client.get("/api/v1/audit-logs/actions", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["actions"] == []

    def test_audit_stats_empty(self, client, auth_headers):
        resp = client.get("/api/v1/audit-logs/stats", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["days"] == 7

    def test_audit_logs_pagination(self, client, auth_headers):
        resp = client.get("/api/v1/audit-logs?limit=10&offset=0", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["limit"] == 10
        assert data["offset"] == 0

    def test_audit_logs_filter_by_action(self, client, auth_headers):
        resp = client.get("/api/v1/audit-logs?action=login", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    def test_audit_logs_filter_by_user(self, client, auth_headers):
        resp = client.get("/api/v1/audit-logs?user_id=1&username=admin", headers=auth_headers)
        assert resp.status_code == 200

    def test_audit_logs_invalid_limit(self, client, auth_headers):
        resp = client.get("/api/v1/audit-logs?limit=9999", headers=auth_headers)
        assert resp.status_code == 422


class TestVersionEndpoint:
    def test_version_returns_info(self, client):
        resp = client.get("/api/v1/version")
        assert resp.status_code == 200
        data = resp.json()
        assert data["api_version"] == "1.0.0"
        assert "supported_versions" in data
        assert "1" in data["supported_versions"]
        assert data["supported_versions"]["1"]["status"] == "stable"


class TestMonitoringStatus:
    def test_status_returns_ok(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/status", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        # MonitoringStatusResponse 将 health 字段序列化为 "database"
        assert data["database"]["status"] in ("ok", "degraded")
        assert "prometheus" in data
        assert "sentry" in data
        assert "grafana" in data

    def test_status_has_health_fields(self, client, auth_headers):
        resp = client.get("/api/v1/monitoring/status", headers=auth_headers)
        database = resp.json()["database"]
        assert "version" in database
        assert "db_connected" in database
        assert "uptime_hours" in database
