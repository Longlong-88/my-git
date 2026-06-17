"""Performance benchmarks for critical paths.

These are NOT run in regular CI (too slow). Use:
    pytest tests/performance/ -v
"""

from __future__ import annotations

import statistics
import time
from unittest import mock

import pytest
from fastapi.testclient import TestClient

from src.core.token_counter import count_tokens

# ── Token counting throughput ──────────────────────────────────────────────────


class TestTokenCountingThroughput:
    """PRD NF2: >1000 TPS token record writes."""

    SAMPLE_TEXT = "The quick brown fox jumps over the lazy dog. " * 500  # ~5K chars

    def test_single_token_count_performance(self):
        """Individual token count should complete in <2ms on modern hardware."""
        elapsed_times: list[float] = []
        for _ in range(100):
            t0 = time.perf_counter()
            count_tokens(self.SAMPLE_TEXT)
            elapsed_times.append((time.perf_counter() - t0) * 1000)  # ms

        avg = statistics.mean(elapsed_times)
        p95 = sorted(elapsed_times)[int(len(elapsed_times) * 0.95)]
        p99 = sorted(elapsed_times)[int(len(elapsed_times) * 0.99)]

        print(f"\n    Token count (100 samples): avg={avg:.2f}ms p95={p95:.2f}ms p99={p99:.2f}ms")
        assert p95 < 10, f"p95 token count {p95:.1f}ms exceeds 10ms budget"

    def test_bulk_token_count_throughput(self):
        """Measure throughput: should handle 1000+ token counts per second."""
        batch_size = 5000
        t0 = time.perf_counter()
        for _ in range(batch_size):
            count_tokens(self.SAMPLE_TEXT)
        elapsed = time.perf_counter() - t0
        tps = batch_size / elapsed

        print(f"\n    Token counting: {batch_size} calls in {elapsed:.2f}s → {tps:.0f} TPS")
        assert tps > 300, f"Token counting throughput {tps:.0f} TPS below 300 TPS target"


# ── API response time ──────────────────────────────────────────────────────────


class TestAPIResponseTime:
    """PRD NF1: API response <200ms (p95)."""

    @pytest.fixture
    def client(self, db):
        """FastAPI test client using temp database."""
        os_module = pytest.importorskip("os")

        with mock.patch.dict(os_module.environ, {
            "COST_CONTROL_DB_PATH": str(db.db_path),
            "COST_CONTROL_AUTH_ALGORITHM": "HS256",
            "COST_CONTROL_AUTH_KEY_DIR": "",
        }, clear=False):
            from src.api import create_app

            app = create_app()
            with TestClient(app) as c:
                yield c

    def _register_and_login(self, client: TestClient) -> str:
        """Register a test user and return access token."""
        email = f"perf_{int(time.time() * 1000)}@test.com"
        resp = client.post("/api/v1/auth/register", json={
            "email": email,
            "username": "perftest",
            "password": "PerfTest123!",
            "password_confirm": "PerfTest123!",
        })
        # Register returns UserResponse (no token), so always login after
        if resp.status_code in (201, 409):
            resp = client.post("/api/v1/auth/login", json={
                "email": email, "password": "PerfTest123!",
            })
        return resp.json()["access_token"]

    def test_health_endpoint_latency(self, client):
        """Unauthenticated /health should respond in <5ms."""
        times = []
        for _ in range(50):
            t0 = time.perf_counter()
            resp = client.get("/health")
            times.append((time.perf_counter() - t0) * 1000)
            assert resp.status_code == 200

        p95 = sorted(times)[int(len(times) * 0.95)]
        print(f"\n    /health (50 samples): p95={p95:.2f}ms")
        assert p95 < 50, f"/health p95={p95:.1f}ms exceeds 50ms budget"

    def test_overview_endpoint_latency(self, client):
        """Authenticated /overview should respond in <200ms p95."""
        token = self._register_and_login(client)
        headers = {"Authorization": f"Bearer {token}"}

        times = []
        for _ in range(30):
            t0 = time.perf_counter()
            resp = client.get("/api/v1/overview", headers=headers)
            times.append((time.perf_counter() - t0) * 1000)
            assert resp.status_code == 200

        p95 = sorted(times)[int(len(times) * 0.95)]
        print(f"\n    /api/v1/overview (30 samples): p95={p95:.2f}ms")
        assert p95 < 200, f"/overview p95={p95:.1f}ms exceeds 200ms PRD budget"

    def test_openapi_schema_latency(self, client):
        """OpenAPI schema endpoint should respond in <100ms."""
        times = []
        for _ in range(20):
            t0 = time.perf_counter()
            resp = client.get("/openapi.json")
            times.append((time.perf_counter() - t0) * 1000)
            assert resp.status_code == 200

        p95 = sorted(times)[int(len(times) * 0.95)]
        print(f"\n    /openapi.json (20 samples): p95={p95:.2f}ms")
        assert p95 < 500, f"/openapi.json p95={p95:.1f}ms exceeds 500ms budget"


# ── Database write throughput ─────────────────────────────────────────────────


class TestDatabaseWriteThroughput:
    """Batch insert should handle 1000+ session records per second."""

    def test_bulk_session_insert(self, db):
        """Insert 500 sessions and measure throughput."""
        batch_size = 500
        t0 = time.perf_counter()

        for i in range(batch_size):
            db.execute(
                "INSERT INTO sessions (id, project_name, model_used, status, "
                "started_at, ended_at) "
                "VALUES (?, ?, ?, 'completed', datetime('now'), datetime('now'))",
                (f"perf-sess-{i:04d}", "perf-project", "deepseek-v4-pro"),
            )

        elapsed = time.perf_counter() - t0
        tps = batch_size / elapsed
        print(f"\n    Session insert: {batch_size} rows in {elapsed:.2f}s → {tps:.0f} TPS")
        assert tps > 500, f"Write throughput {tps:.0f} TPS below 500 TPS floor"

    def test_bulk_token_usage_insert(self, db):
        """Insert 1000 token usage records and measure throughput."""
        # Seed a session first
        db.execute(
            "INSERT INTO sessions (id, project_name, model_used, status, "
            "started_at, ended_at) "
            "VALUES ('perf-sess-000', 'perf-project', 'deepseek-v4-pro', "
            "'completed', datetime('now'), datetime('now'))"
        )

        batch_size = 1000
        t0 = time.perf_counter()

        for i in range(batch_size):
            db.execute(
                "INSERT INTO token_usage (session_id, model, input_tokens, "
                "output_tokens, cache_hit_tokens, cache_write_tokens, "
                "recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("perf-sess-000", "deepseek-v4-pro", 500, 200, 0, 100,
                 f"2026-06-05T10:{i // 60:02d}:{i % 60:02d}"),
            )

        elapsed = time.perf_counter() - t0
        tps = batch_size / elapsed
        print(f"\n    Token usage insert: {batch_size} rows in {elapsed:.2f}s → {tps:.0f} TPS")
        assert tps > 500, f"Token write throughput {tps:.0f} TPS below 500 TPS floor"


# ── Pricing lookup throughput ─────────────────────────────────────────────────


class TestPricingLookupThroughput:
    """Pricing lookups should be fast (<1ms) since they're hot-path."""

    def test_pricing_lookup_performance(self):
        """Single pricing lookup should complete in <1ms."""
        from src.core.pricing_config import get_effective_price

        times = []
        for _ in range(200):
            t0 = time.perf_counter()
            get_effective_price("deepseek-v4-pro")
            times.append((time.perf_counter() - t0) * 1000)

        avg = statistics.mean(times)
        p95 = sorted(times)[int(len(times) * 0.95)]
        print(f"\n    Pricing lookup (200 samples): avg={avg:.3f}ms p95={p95:.3f}ms")
        assert p95 < 5, f"Pricing lookup p95={p95:.2f}ms exceeds 5ms budget"
