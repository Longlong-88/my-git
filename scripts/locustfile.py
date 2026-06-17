"""Locust load test for AI Cost Control Expert API.

Usage:
    pip install locust
    locust -f scripts/locustfile.py --host http://localhost:8000
"""

from locust import HttpUser, between, task


class CostControlUser(HttpUser):
    """Simulates a user browsing the cost control dashboard."""

    wait_time = between(1, 3)

    @task(5)
    def overview(self):
        self.client.get("/api/v1/overview")

    @task(4)
    def sessions_list(self):
        self.client.get("/api/v1/sessions?limit=20")

    @task(3)
    def cost_trend(self):
        self.client.get(
            "/api/v1/analysis/cost-trend?start_date=2026-01-01&end_date=2026-06-04"
        )

    @task(2)
    def routing_stats(self):
        self.client.get("/api/v1/analysis/routing-stats")

    @task(2)
    def budgets_list(self):
        self.client.get("/api/v1/budgets")

    @task(1)
    def projects_list(self):
        self.client.get("/api/v1/projects")

    @task(1)
    def anomalies(self):
        self.client.get("/api/v1/analysis/anomalies")

    @task(1)
    def monitoring_status(self):
        self.client.get("/api/v1/monitoring/status")

    @task(1)
    def alerts_list(self):
        self.client.get("/api/v1/alerts?limit=10")


class AuthUser(HttpUser):
    """Simulates authenticated user operations (lower weight)."""

    wait_time = between(2, 5)

    @task(1)
    def health_check(self):
        self.client.get("/health")
