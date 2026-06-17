"""轻量级 HTTP 客户端，用于 FastAPI /api/v1 端点。

将认证 Token 存储在 st.session_state 中，所有页面共享单一登录会话。
每个方法返回解析后的 JSON，或抛出包含详细信息的 APIError。
"""

from __future__ import annotations

import os
from contextlib import suppress
from typing import Any

import requests
import streamlit as st


class APIError(Exception):
    """Unified error from the API layer."""

    def __init__(self, status_code: int, detail: Any) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"[{status_code}] {detail}")


def _api_url(path: str) -> str:
    base = os.getenv("COST_CONTROL_API_URL", "http://localhost:8000/api/v1")
    return f"{base.rstrip('/')}{path}"


def _auth_headers() -> dict[str, str]:
    h = {"Content-Type": "application/json"}
    token = st.session_state.get("access_token")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _request(method: str, path: str, **kwargs: Any) -> Any:
    url = _api_url(path)
    try:
        resp = requests.request(method, url, headers=_auth_headers(), timeout=30, **kwargs)
    except requests.RequestException as exc:
        raise APIError(0, f"Network error: {exc}") from exc

    if not resp.ok:
        detail = resp.text
        with suppress(Exception):
            detail = resp.json()
        raise APIError(resp.status_code, detail)

    if not resp.content:
        return None
    return resp.json()


# ── Auth ─────────────────────────────────────────────────────────────────

def login(email: str, password: str) -> dict:
    """POST /auth/login → store tokens in session_state."""
    data = _request("POST", "/auth/login", json={"email": email, "password": password})
    st.session_state.access_token = data["access_token"]
    st.session_state.refresh_token = data["refresh_token"]
    st.session_state.token_expires_in = data["expires_in"]
    return data  # type: ignore[no-any-return]
def register(email: str, username: str, password: str, password_confirm: str) -> dict:
    """POST /auth/register → returns user info."""
    return _request("POST", "/auth/register", json={  # type: ignore[no-any-return]
        "email": email,
        "username": username,
        "password": password,
        "password_confirm": password_confirm,
    })


def refresh_token() -> dict:
    """POST /auth/refresh → rotate tokens."""
    refresh = st.session_state.get("refresh_token")
    if not refresh:
        raise APIError(401, "No refresh token available")
    data = _request("POST", "/auth/refresh", json={"refresh_token": refresh})
    st.session_state.access_token = data["access_token"]
    st.session_state.refresh_token = data["refresh_token"]
    return data  # type: ignore[no-any-return]
def get_me() -> dict:
    """GET /auth/me → current user info."""
    return _request("GET", "/auth/me")  # type: ignore[no-any-return]
def logout() -> None:
    """Clear tokens from session state."""
    st.session_state.pop("access_token", None)
    st.session_state.pop("refresh_token", None)
    st.session_state.pop("token_expires_in", None)


def is_logged_in() -> bool:
    return bool(st.session_state.get("access_token"))


# ── RCA ──────────────────────────────────────────────────────────────────

def rca_trigger(
    session_ids: list[str],
    use_llm: bool = False,
    llm_provider: str = "ollama",
    anomaly_data: list[dict] | None = None,
) -> dict:
    """POST /root-cause/trigger → run root cause analysis."""
    return _request("POST", "/root-cause/trigger", json={  # type: ignore[no-any-return]
        "session_ids": session_ids,
        "use_llm": use_llm,
        "llm_provider": llm_provider,
        "anomaly_data": anomaly_data,
    })


def rca_history(
    limit: int = 20, offset: int = 0,
    severity: str | None = None,
    trigger_type: str | None = None,
) -> dict:
    """GET /root-cause/history → paginated RCA list."""
    params: dict = {"limit": limit, "offset": offset}
    if severity:
        params["severity"] = severity
    if trigger_type:
        params["trigger_type"] = trigger_type
    return _request("GET", "/root-cause/history", params=params)  # type: ignore[no-any-return]
def rca_detail(analysis_id: int) -> dict:
    """GET /root-cause/{id} → full analysis result."""
    return _request("GET", f"/root-cause/{analysis_id}")  # type: ignore[no-any-return]
def rca_feedback(analysis_id: int, feedback: str, note: str | None = None) -> dict:
    """POST /root-cause/{id}/feedback → submit helpful/not_helpful."""
    return _request("POST", f"/root-cause/{analysis_id}/feedback", json={  # type: ignore[no-any-return]
        "feedback": feedback,
        "note": note,
    })


# ── Agent ────────────────────────────────────────────────────────────────

def agent_status() -> dict:
    """GET /agent/status."""
    return _request("GET", "/agent/status")  # type: ignore[no-any-return]
def agent_analyze(use_llm: bool = False, llm_provider: str = "ollama") -> dict:
    """POST /agent/analyze → run bottleneck detection."""
    return _request("POST", "/agent/analyze", json={  # type: ignore[no-any-return]
        "use_llm": use_llm,
        "llm_provider": llm_provider,
    })


def agent_plans(limit: int = 20, offset: int = 0, status: str | None = None) -> dict:
    """GET /agent/plans → list optimization plans."""
    params: dict = {"limit": limit, "offset": offset}
    if status:
        params["status"] = status
    return _request("GET", "/agent/plans", params=params)  # type: ignore[no-any-return]
def agent_create_plan(report: dict, mode: str = "semi_auto") -> dict:
    """POST /agent/plans → create optimization plan from bottleneck report."""
    return _request("POST", "/agent/plans", json={"report": report, "mode": mode})  # type: ignore[no-any-return]
def agent_plan_detail(plan_id: int) -> dict:
    """GET /agent/plans/{id} → full plan with actions."""
    return _request("GET", f"/agent/plans/{plan_id}")  # type: ignore[no-any-return]
def agent_execute(plan_id: int, action_ids: list[int] | None = None, dry_run: bool = False) -> dict:
    """POST /agent/plans/{id}/execute."""
    return _request("POST", f"/agent/plans/{plan_id}/execute", json={  # type: ignore[no-any-return]
        "action_ids": action_ids,
        "dry_run": dry_run,
    })


def agent_history(plan_id: int | None = None, limit: int = 50, offset: int = 0) -> dict:
    """GET /agent/history."""
    params: dict = {"limit": limit, "offset": offset}
    if plan_id:
        params["plan_id"] = plan_id
    return _request("GET", "/agent/history", params=params)  # type: ignore[no-any-return]
def agent_stats() -> dict:
    """GET /agent/stats."""
    return _request("GET", "/agent/stats")  # type: ignore[no-any-return]
# ── Sessions (for RCA session picker) ────────────────────────────────────

def get_sessions(
    limit: int = 20, offset: int = 0,
    project: str | None = None,
    model: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """GET /sessions → paginated session list with optional filters."""
    params: dict[str, Any] = {"limit": limit, "offset": offset}
    if project:
        params["project"] = project
    if model:
        params["model"] = model
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return _request("GET", "/sessions", params=params)  # type: ignore[no-any-return]
def get_session_detail(session_id: str) -> dict:
    """GET /sessions/{session_id} → full session detail with tool events."""
    return _request("GET", f"/sessions/{session_id}")  # type: ignore[no-any-return]
# ── Monitoring ────────────────────────────────────────────────────────────

def monitoring_status() -> dict:
    """GET /monitoring/status → aggregated monitoring subsystem status."""
    return _request("GET", "/monitoring/status")  # type: ignore[no-any-return]
def health_check() -> dict:
    """GET /health → root-level health check (not under /api/v1)."""
    base = os.getenv("COST_CONTROL_API_URL", "http://localhost:8000/api/v1")
    # Strip /api/v1 suffix to hit the root /health endpoint
    root_url = base.rsplit("/api", 1)[0]
    url = f"{root_url}/health"
    try:
        resp = requests.get(url, timeout=10)
    except requests.RequestException as exc:
        raise APIError(0, f"Network error: {exc}") from exc
    if not resp.ok:
        raise APIError(resp.status_code, resp.text)
    return resp.json()  # type: ignore[no-any-return]
# ── Organizations ──────────────────────────────────────────────────────────


def list_organizations() -> list[dict]:
    """GET /organizations → list user's organizations."""
    return _request("GET", "/organizations")  # type: ignore[no-any-return]
def create_organization(name: str, slug: str = "", description: str = "") -> dict:
    """POST /organizations → create a new organization."""
    return _request("POST", "/organizations", json={  # type: ignore[no-any-return]
        "name": name, "slug": slug, "description": description,
    })


def get_organization(org_id: int) -> dict:
    """GET /organizations/{org_id} → organization detail."""
    return _request("GET", f"/organizations/{org_id}")  # type: ignore[no-any-return]
def update_organization(
    org_id: int,
    name: str | None = None,
    description: str | None = None,
    is_active: bool | None = None,
) -> dict:
    """PATCH /organizations/{org_id} → update organization."""
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if description is not None:
        body["description"] = description
    if is_active is not None:
        body["is_active"] = is_active
    return _request("PATCH", f"/organizations/{org_id}", json=body)  # type: ignore[no-any-return]
def delete_organization(org_id: int) -> None:
    """DELETE /organizations/{org_id}."""
    _request("DELETE", f"/organizations/{org_id}")


def list_members(org_id: int) -> list[dict]:
    """GET /organizations/{org_id}/members."""
    return _request("GET", f"/organizations/{org_id}/members")  # type: ignore[no-any-return]
def add_member(org_id: int, user_id: int, role: str = "viewer") -> dict:
    """POST /organizations/{org_id}/members."""
    return _request("POST", f"/organizations/{org_id}/members", json={  # type: ignore[no-any-return]
        "user_id": user_id, "role": role,
    })


def update_member_role(org_id: int, member_id: int, role: str) -> dict:
    """PATCH /organizations/{org_id}/members/{member_id}/role."""
    return _request("PATCH", f"/organizations/{org_id}/members/{member_id}/role", json={  # type: ignore[no-any-return]
        "role": role,
    })


def remove_member(org_id: int, member_id: int) -> None:
    """DELETE /organizations/{org_id}/members/{member_id}."""
    _request("DELETE", f"/organizations/{org_id}/members/{member_id}")


def leave_organization(org_id: int) -> dict:
    """POST /organizations/{org_id}/leave."""
    return _request("POST", f"/organizations/{org_id}/leave")  # type: ignore[no-any-return]
def list_invitations(org_id: int) -> list[dict]:
    """GET /organizations/{org_id}/invitations."""
    return _request("GET", f"/organizations/{org_id}/invitations")  # type: ignore[no-any-return]
def create_invitation(org_id: int, email: str, role: str = "viewer") -> dict:
    """POST /organizations/{org_id}/invitations."""
    return _request("POST", f"/organizations/{org_id}/invitations", json={  # type: ignore[no-any-return]
        "email": email, "role": role,
    })


def revoke_invitation(org_id: int, invitation_id: int) -> None:
    """DELETE /organizations/{org_id}/invitations/{invitation_id}."""
    _request("DELETE", f"/organizations/{org_id}/invitations/{invitation_id}")


def accept_invitation(token: str) -> dict:
    """POST /invitations/accept."""
    return _request("POST", "/invitations/accept", json={"token": token})  # type: ignore[no-any-return]
def pending_invitations() -> list[dict]:
    """GET /invitations/pending."""
    return _request("GET", "/invitations/pending")  # type: ignore[no-any-return]
def list_org_projects(org_id: int) -> list[dict]:
    """GET /organizations/{org_id}/projects."""
    return _request("GET", f"/organizations/{org_id}/projects")  # type: ignore[no-any-return]
def create_org_project(
    org_id: int, name: str, slug: str = "",
    description: str = "", path: str = "",
) -> dict:
    """POST /organizations/{org_id}/projects."""
    return _request("POST", f"/organizations/{org_id}/projects", json={  # type: ignore[no-any-return]
        "name": name, "slug": slug, "description": description, "path": path,
    })


def get_org_project(org_id: int, project_id: int) -> dict:
    """GET /organizations/{org_id}/projects/{project_id}."""
    return _request("GET", f"/organizations/{org_id}/projects/{project_id}")  # type: ignore[no-any-return]
def update_org_project(
    org_id: int, project_id: int,
    name: str | None = None,
    description: str | None = None,
    path: str | None = None,
    is_active: bool | None = None,
) -> dict:
    """PATCH /organizations/{org_id}/projects/{project_id}."""
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if description is not None:
        body["description"] = description
    if path is not None:
        body["path"] = path
    if is_active is not None:
        body["is_active"] = is_active
    return _request("PATCH", f"/organizations/{org_id}/projects/{project_id}", json=body)  # type: ignore[no-any-return]
def delete_org_project(org_id: int, project_id: int) -> None:
    """DELETE /organizations/{org_id}/projects/{project_id}."""
    _request("DELETE", f"/organizations/{org_id}/projects/{project_id}")


# ── Settings ───────────────────────────────────────────────────────────────


def get_full_config() -> dict:
    """GET /settings → full config with secrets masked."""
    return _request("GET", "/settings")  # type: ignore[no-any-return]
def get_settings_history(limit: int = 20) -> dict:
    """GET /settings/history → config version history."""
    return _request("GET", "/settings/history", params={"limit": limit})  # type: ignore[no-any-return]
def reload_config() -> dict:
    """POST /settings/reload → force reload config from disk."""
    return _request("POST", "/settings/reload")  # type: ignore[no-any-return]
def save_settings_version(comment: str = "", created_by: str = "dashboard") -> dict:
    """POST /settings/save-version → persist config version snapshot."""
    return _request("POST", "/settings/save-version", params={  # type: ignore[no-any-return]
        "comment": comment, "created_by": created_by,
    })


def rollback_settings(version_id: int, confirm: bool = False) -> dict:
    """POST /settings/rollback/{version_id} → restore config version."""
    return _request("POST", f"/settings/rollback/{version_id}", json={  # type: ignore[no-any-return]
        "confirm": confirm,
    })


def get_config_section(section: str) -> dict:
    """GET /settings/{section} → single config section."""
    return _request("GET", f"/settings/{section}")  # type: ignore[no-any-return]
# ── Alerts ─────────────────────────────────────────────────────────────────


def get_alerts(
    budget_id: int | None = None,
    alert_level: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """GET /alerts → alert history with optional filters."""
    params: dict[str, Any] = {"limit": limit}
    if budget_id is not None:
        params["budget_id"] = budget_id
    if alert_level is not None:
        params["alert_level"] = alert_level
    return _request("GET", "/alerts", params=params)  # type: ignore[no-any-return]
def check_alerts() -> dict:
    """POST /alerts/check → run threshold + spike checks."""
    return _request("POST", "/alerts/check")  # type: ignore[no-any-return]
# ── Budgets (CRUD) ─────────────────────────────────────────────────────────


def get_budgets() -> list[dict]:
    """GET /budgets → list all budgets with spend_pct + status."""
    return _request("GET", "/budgets")  # type: ignore[no-any-return]
def create_budget(
    name: str,
    project_name: str | None = None,
    monthly_limit: float = 100.0,
    warning_pct: float = 80.0,
    critical_pct: float = 100.0,
    enabled: bool = True,
    notification_channels: str = "console",
) -> dict:
    """POST /budgets → create or update a budget."""
    return _request("POST", "/budgets", json={  # type: ignore[no-any-return]
        "name": name,
        "project_name": project_name,
        "monthly_limit": monthly_limit,
        "warning_pct": warning_pct,
        "critical_pct": critical_pct,
        "enabled": enabled,
        "notification_channels": notification_channels,
    })


def get_budget_detail(budget_id: int) -> dict:
    """GET /budgets/{id} → budget detail with burn rate."""
    return _request("GET", f"/budgets/{budget_id}")  # type: ignore[no-any-return]
def delete_budget(budget_id: int) -> dict:
    """DELETE /budgets/{id} → delete a budget."""
    return _request("DELETE", f"/budgets/{budget_id}")  # type: ignore[no-any-return]
def toggle_budget(budget_id: int, enabled: bool) -> dict:
    """PUT /budgets/{id}/toggle → enable/disable a budget."""
    return _request("PUT", f"/budgets/{budget_id}/toggle", json={"enabled": enabled})  # type: ignore[no-any-return]
# ── Optimization (CRUD) ────────────────────────────────────────────────────


def get_optimization_rules() -> list[dict]:
    """GET /optimization/rules → list all optimization rules."""
    return _request("GET", "/optimization/rules")  # type: ignore[no-any-return]
def get_optimization_log(limit: int = 50) -> list[dict]:
    """GET /optimization/log → recent optimization detection log."""
    return _request("GET", "/optimization/log", params={"limit": limit})  # type: ignore[no-any-return]
def create_rule(
    rule_name: str,
    rule_type: str = "custom_sql",
    condition_sql: str = "",
    threshold: float = 0.0,
    suggestion: str = "",
    severity: str = "medium",
) -> dict:
    """POST /optimization/rules → create a custom optimization rule."""
    return _request("POST", "/optimization/rules", json={  # type: ignore[no-any-return]
        "rule_name": rule_name,
        "rule_type": rule_type,
        "condition_sql": condition_sql,
        "threshold": threshold,
        "suggestion": suggestion,
        "severity": severity,
    })


def update_rule(
    rule_id: int,
    **kwargs: Any,
) -> dict:
    """PUT /optimization/rules/{id} → update an existing rule."""
    return _request("PUT", f"/optimization/rules/{rule_id}", json=kwargs)  # type: ignore[no-any-return]
def delete_rule(rule_id: int) -> dict:
    """DELETE /optimization/rules/{id} → delete a rule."""
    return _request("DELETE", f"/optimization/rules/{rule_id}")  # type: ignore[no-any-return]
def toggle_rule(rule_id: int, enabled: bool) -> dict:
    """PUT /optimization/rules/{id}/toggle → enable/disable a rule."""
    return _request("PUT", f"/optimization/rules/{rule_id}/toggle", params={"enabled": enabled})  # type: ignore[no-any-return]
def test_rule(rule_data: dict) -> dict:
    """POST /optimization/rules/test → dry-run test a rule."""
    return _request("POST", "/optimization/rules/test", json=rule_data)  # type: ignore[no-any-return]
# ── Projects ──────────────────────────────────────────────────────────────


def get_projects() -> list[dict]:
    """GET /projects → list all projects with cost summaries."""
    return _request("GET", "/projects")  # type: ignore[no-any-return]
def get_project_detail(name: str) -> dict:
    """GET /projects/{name} → single project detail."""
    return _request("GET", f"/projects/{name}")  # type: ignore[no-any-return]
def get_project_names() -> list[str]:
    """GET /projects/names → distinct project name strings."""
    return _request("GET", "/projects/names")  # type: ignore[no-any-return]
# ── Models ────────────────────────────────────────────────────────────────


def get_models() -> list[str]:
    """GET /models → distinct model name strings."""
    return _request("GET", "/models")  # type: ignore[no-any-return]
# ── Analytics ─────────────────────────────────────────────────────────────


def get_attribution(dimension: str = "model_project") -> list[dict]:
    """GET /analytics/attribution?dimension= → cost attribution data."""
    return _request("GET", "/analytics/attribution", params={"dimension": dimension})  # type: ignore[no-any-return]
def get_forecast(days: int = 7, method: str = "ensemble") -> dict:
    """GET /analytics/forecast?days=&method= → cost forecast."""
    return _request("GET", "/analytics/forecast", params={"days": days, "method": method})  # type: ignore[no-any-return]
def get_period_comparison(
    period: str = "week", metric: str = "cost", group_by: str = "model",
) -> list[dict]:
    """GET /analytics/period-comparison → period-over-period comparison."""
    return _request("GET", "/analytics/period-comparison", params={  # type: ignore[no-any-return]
        "period": period, "metric": metric, "group_by": group_by,
    })


def get_anomalies(
    method: str = "zscore", threshold: float = 2.5, window_days: int = 30,
) -> list[dict]:
    """GET /analytics/anomalies → anomaly detection results."""
    return _request("GET", "/analytics/anomalies", params={  # type: ignore[no-any-return]
        "method": method, "threshold": threshold, "window_days": window_days,
    })


def get_daily_trends(start_date: str | None = None, end_date: str | None = None) -> list[dict]:
    """GET /trends/daily → daily aggregated trends."""
    params: dict[str, Any] = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return _request("GET", "/trends/daily", params=params)  # type: ignore[no-any-return]
# ── Analysis ───────────────────────────────────────────────────────────────


def get_recommendations() -> list[dict]:
    """GET /analysis/recommendations → prioritized recommendations."""
    return _request("GET", "/analysis/recommendations")  # type: ignore[no-any-return]
def get_savings_potential() -> dict:
    """GET /analysis/savings-potential → addressable savings by category."""
    return _request("GET", "/analysis/savings-potential")  # type: ignore[no-any-return]
def get_cost_trend(days: int = 30) -> dict:
    """GET /analysis/cost-trend?days= → trend direction, slope, volatility."""
    return _request("GET", "/analysis/cost-trend", params={"days": days})  # type: ignore[no-any-return]
def get_monthly_projection(days: int = 30) -> dict:
    """GET /analysis/monthly-projection?days= → projected monthly cost."""
    return _request("GET", "/analysis/monthly-projection", params={"days": days})  # type: ignore[no-any-return]
def get_project_trends(days: int = 30) -> list[dict]:
    """GET /analysis/project-trends?days= → per-project cost breakdown."""
    return _request("GET", "/analysis/project-trends", params={"days": days})  # type: ignore[no-any-return]
def get_savings_summary() -> dict:
    """GET /analysis/savings-summary → spend vs potential vs applied."""
    return _request("GET", "/analysis/savings-summary")  # type: ignore[no-any-return]
def get_savings_trend(days: int = 30) -> list[dict]:
    """GET /analysis/savings-trend?days= → cumulative savings over time."""
    return _request("GET", "/analysis/savings-trend", params={"days": days})  # type: ignore[no-any-return]
def get_routing_stats() -> dict:
    """GET /analysis/routing-stats → model router summary."""
    return _request("GET", "/analysis/routing-stats")  # type: ignore[no-any-return]
def get_router_log(limit: int = 50) -> list[dict]:
    """GET /analysis/router-log?limit= → raw routing decision log."""
    return _request("GET", "/analysis/router-log", params={"limit": limit})  # type: ignore[no-any-return]
def run_analysis_cycle() -> dict:
    """POST /analysis/run-cycle → trigger full analysis cycle."""
    return _request("POST", "/analysis/run-cycle")  # type: ignore[no-any-return]
def get_analysis_anomalies(threshold: float = 2.5, window_days: int = 30) -> dict:
    """GET /analysis/anomalies → zscore-based anomaly detection (cost, token, tool)."""
    return _request("GET", "/analysis/anomalies", params={  # type: ignore[no-any-return]
        "threshold": threshold, "window_days": window_days,
    })


def score_complexity_api(prompt_text: str, tool_count: int = 0) -> dict:
    """POST /analysis/score-complexity → heuristic complexity scoring."""
    return _request("POST", "/analysis/score-complexity", json={  # type: ignore[no-any-return]
        "prompt_text": prompt_text, "tool_count": tool_count,
    })


def recommend_model_api(complexity_score: float, thresholds: dict | None = None) -> dict:
    """POST /analysis/recommend-model → model tier recommendation."""
    body: dict[str, Any] = {"complexity_score": complexity_score}
    if thresholds:
        body["thresholds"] = thresholds
    return _request("POST", "/analysis/recommend-model", json=body)  # type: ignore[no-any-return]
# ── Budgets (extended) ─────────────────────────────────────────────────────


def get_budget_overview() -> list[dict]:
    """GET /budgets/overview → all budgets with spend_pct + status."""
    return _request("GET", "/budgets/overview")  # type: ignore[no-any-return]
def get_daily_spend_current_month(project_name: str | None = None) -> list[dict]:
    """GET /budgets/daily-spend?project_name= → daily burn-down data."""
    params: dict[str, Any] = {}
    if project_name:
        params["project_name"] = project_name
    return _request("GET", "/budgets/daily-spend", params=params)  # type: ignore[no-any-return]
def ensure_global_budget() -> dict:
    """POST /budgets/ensure-global → create default global budget."""
    return _request("POST", "/budgets/ensure-global")  # type: ignore[no-any-return]
# ── Optimizations (extended) ────────────────────────────────────────────────


def get_savings_by_rule_type() -> list[dict]:
    """GET /optimization/savings-by-type → savings grouped by rule type."""
    return _request("GET", "/optimization/savings-by-type")  # type: ignore[no-any-return]
def get_auto_apply_summary() -> dict:
    """GET /optimization/auto-apply-summary → auto-apply aggregate stats."""
    return _request("GET", "/optimization/auto-apply-summary")  # type: ignore[no-any-return]
def get_auto_apply_candidates(threshold: float | None = None) -> list[dict]:
    """GET /optimization/auto-apply-candidates?threshold= → unapplied high-confidence findings."""
    params: dict[str, Any] = {}
    if threshold is not None:
        params["threshold"] = threshold
    return _request("GET", "/optimization/auto-apply-candidates", params=params)  # type: ignore[no-any-return]
def auto_apply(threshold: float | None = None, dry_run: bool = False) -> dict:
    """POST /optimization/auto-apply → auto-apply or dry-run high-confidence recommendations."""
    body: dict[str, Any] = {"dry_run": dry_run}
    if threshold is not None:
        body["threshold"] = threshold
    return _request("POST", "/optimization/auto-apply", json=body)  # type: ignore[no-any-return]
def mark_optimization_applied(log_id: int) -> dict:
    """POST /optimization/log/{log_id}/mark-applied → mark single finding as applied."""
    return _request("POST", f"/optimization/log/{log_id}/mark-applied")  # type: ignore[no-any-return]
def get_custom_rules() -> list[dict]:
    """GET /optimization/rules/custom → user-created rules only (id > 8)."""
    return _request("GET", "/optimization/rules/custom")  # type: ignore[no-any-return]
def check_rule_name(name: str) -> dict:
    """GET /optimization/rules/check-name?name= → check if rule name already exists."""
    return _request("GET", "/optimization/rules/check-name", params={"name": name})  # type: ignore[no-any-return]
