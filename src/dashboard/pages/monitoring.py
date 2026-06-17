"""监控页面 — 系统健康、Prometheus、Sentry、Grafana 状态。"""

import streamlit as st

from src.dashboard.api_client import APIError, health_check, monitoring_status
from src.dashboard.components.metrics import render_metric_row
from src.utils.i18n import t

STATUS_INDICATOR = {
    "healthy": "🟢",
    "warning": "🟡",
    "error": "🔴",
    "disabled": "⚪",
}


def _status_badge(label: str, ok: bool, enabled: bool = True) -> str:
    """Return a colored HTML badge for a subsystem status."""
    if not enabled:
        color = "#9ca3af"
        icon = "⚪"
        text = t("monitoring_disabled")
    elif ok:
        color = "#22c55e"
        icon = "✅"
        text = t("monitoring_healthy")
    else:
        color = "#ef4444"
        icon = "❌"
        text = t("monitoring_unhealthy")
    return (
        f'<span style="display:inline-block;padding:4px 12px;border-radius:9999px;'
        f'background:{color}15;color:{color};font-size:13px;font-weight:600;'
        f'margin-left:8px;">{icon} {text}</span>'
    )


def _render_health_section(status: dict):
    """System health overview cards."""
    st.subheader(t("monitoring_system_health"))

    health = status.get("health", {})
    api_ok = health.get("status") == "ok"
    db_ok = health.get("db_connected", False)

    col1, col2, col3 = st.columns(3)
    with col1, st.container(border=True):
        st.caption(t("monitoring_api_server"))
        if api_ok:
            st.markdown(f"### ✅ {t('monitoring_online')}")
            st.caption(
                t(
                    "monitoring_api_version_label",
                    version=status.get("api_version", "?"),
                )
            )
        else:
            st.markdown(f"### ❌ {t('monitoring_offline')}")
    with col2, st.container(border=True):
        st.caption(t("monitoring_database"))
        if db_ok:
            st.markdown(f"### ✅ {t('monitoring_connected')}")
        else:
            st.markdown(f"### ❌ {t('monitoring_disconnected')}")
    with col3, st.container(border=True):
        st.caption(t("monitoring_health_endpoint"))
        health_text = (
            t("monitoring_healthy") if api_ok else t("monitoring_degraded")
        )
        indicator = (
            STATUS_INDICATOR["healthy"]
            if api_ok
            else STATUS_INDICATOR["error"]
        )
        st.markdown(f"### {indicator} {health_text}")


def _render_prometheus_section(status: dict):
    """Prometheus metrics subsystem detail."""
    prom = status.get("prometheus", {})
    enabled = prom.get("enabled", False)
    metrics_ok = prom.get("metrics_available", False)

    st.divider()
    st.subheader(t("monitoring_prometheus_metrics"))

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(
            t("monitoring_status_label"),
            t("monitoring_enabled") if enabled else t("monitoring_disabled"),
        )
    with col2:
        st.metric(
            t("monitoring_metrics_sdk"),
            t("monitoring_installed") if metrics_ok else t("monitoring_missing"),
        )
    with col3:
        st.metric(
            t("monitoring_metrics_port"),
            str(prom.get("metrics_port", 9090)),
        )
    with col4:
        st.metric(
            t("monitoring_endpoint_label"),
            prom.get("metrics_path", "/metrics"),
        )

    if enabled:
        st.caption(t("monitoring_prometheus_description"))
    else:
        st.info(t("monitoring_prometheus_disabled"))


def _render_sentry_section(status: dict):
    """Sentry error tracking subsystem detail."""
    sentry = status.get("sentry", {})
    enabled = sentry.get("enabled", False)
    initialized = sentry.get("initialized", False)

    st.divider()
    st.subheader(t("monitoring_sentry_error_tracking"))

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(
            t("monitoring_status_label"),
            t("monitoring_enabled") if enabled else t("monitoring_disabled"),
        )
    with col2:
        st.metric(
            t("monitoring_initialized"),
            t("monitoring_yes") if initialized else t("monitoring_no"),
        )
    with col3:
        st.metric(
            t("monitoring_environment"),
            sentry.get("environment", "?"),
        )
    with col4:
        dsn_set = sentry.get("dsn_configured", False)
        st.metric(
            t("monitoring_dsn_label"),
            t("monitoring_configured") if dsn_set else t("monitoring_not_set"),
        )

    if enabled and not initialized:
        if not sentry.get("dsn_configured"):
            st.warning(t("monitoring_sentry_no_dsn"))
        else:
            st.warning(t("monitoring_sentry_init_failed"))

    if initialized:
        st.caption(t("monitoring_sentry_description"))


def _render_grafana_section(status: dict):
    """Grafana dashboard links."""
    grafana = status.get("grafana", {})

    st.divider()
    st.subheader(t("monitoring_grafana_dashboards"))

    dashboards_dir = grafana.get("dashboard_dir", "config/grafana/dashboards/")
    count = grafana.get("dashboards_count", 0)

    import os

    dashboards = []
    if os.path.isdir(dashboards_dir):
        for f in sorted(os.listdir(dashboards_dir)):
            if f.endswith(".json"):
                name = f.replace(".json", "").replace("-", " ").title()
                dashboards.append((name, f))

    col1, col2 = st.columns([1, 3])
    with col1:
        st.metric(t("monitoring_dashboards_count"), count)
    with col2:
        if dashboards:
            st.caption(
                t("monitoring_grafana_location", path=dashboards_dir)
            )
        else:
            st.info(t("monitoring_no_dashboard_files"))

    if dashboards:
        cols = st.columns(len(dashboards))
        for i, (name, filename) in enumerate(dashboards):
            with cols[i], st.container(border=True):
                st.markdown(f"**{name}**")
                st.code(filename, language=None)
                grafana_url = os.getenv("GRAFANA_URL", "http://localhost:3000")
                st.link_button(
                    t("monitoring_open_grafana"),
                    grafana_url,
                    use_container_width=True,
                )


def show():
    """Entry point for the Monitoring page."""
    st.header(t("monitoring_title"))
    st.caption(t("monitoring_page_description"))

    # Fetch monitoring status from API
    try:
        status = monitoring_status()
    except APIError as exc:
        st.error(t("monitoring_fetch_failed", detail=exc.detail))
        st.info(t("monitoring_api_server_hint"))
        return

    # Fetch root-level health check
    try:
        hc = health_check()
    except APIError:
        hc = None

    # Quick metrics row
    prom = status.get("prometheus", {})
    sentry = status.get("sentry", {})
    grafana = status.get("grafana", {})

    render_metric_row([
        {
            "label": t("monitoring_label_api"),
            "value": (
                t("monitoring_online")
                if (hc or {}).get("status") == "ok"
                else t("monitoring_unknown")
            ),
        },
        {
            "label": t("monitoring_label_database"),
            "value": (
                t("monitoring_connected")
                if status.get("health", {}).get("db_connected")
                else t("monitoring_unknown")
            ),
        },
        {
            "label": t("monitoring_label_prometheus"),
            "value": (
                t("monitoring_active")
                if prom.get("enabled")
                else t("monitoring_off")
            ),
        },
        {
            "label": t("monitoring_label_sentry"),
            "value": (
                t("monitoring_active")
                if sentry.get("initialized")
                else t("monitoring_off")
            ),
        },
        {
            "label": t("monitoring_label_grafana"),
            "value": t(
                "monitoring_dashboard_count_label",
                count=grafana.get("dashboards_count", 0),
            ),
        },
    ])

    st.divider()

    # Subsystem detail sections
    _render_health_section(status)
    _render_prometheus_section(status)
    _render_sentry_section(status)
    _render_grafana_section(status)

    # Refresh button
    st.divider()
    col1, col2, col3 = st.columns([1, 1, 3])
    with col1:
        if st.button(t("monitoring_refresh_status"), use_container_width=True):
            st.rerun()
