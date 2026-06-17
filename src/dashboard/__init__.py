"""AI 成本控制专家 — Streamlit 仪表盘。

⚠️ 已弃用（2026-06-10）：此 Streamlit 仪表盘已被 React 前端替代。
前端代码位于 frontend/ 目录，提供完整的 17 页 SPA 体验。
Streamlit 仪表盘仅保留用于向后兼容，将在 v2.0 中移除。

Entry point for the cost-tracking dashboard. Run with:
    python -m streamlit run src/dashboard/__init__.py
"""

import contextlib
import warnings

import streamlit as st

from src.analysis.settings_loader import get_dashboard_config
from src.core.database import get_db
from src.dashboard.components.charts import (
    daily_cost_chart,
    daily_sessions_bar,
    model_pie_chart,
    tool_frequency_bar,
)
from src.dashboard.components.export import csv_download_button
from src.dashboard.components.filters import date_range_filter
from src.dashboard.components.metrics import render_metric_row
from src.dashboard.pages import (
    advanced_analytics,
    agent,
    alerts_page,
    analysis,
    auth,
    budgets,
    model_compare,
    monitoring,
    optimizations,
    organizations,
    projects,
    prompt_optimizer,
    root_cause,
    sessions,
    settings_page,
)
from src.dashboard.theme import inject_theme
from src.data.queries import (
    get_cache_hit_rate,
    get_daily_trends_date_filtered,
    get_model_distribution,
    get_overview_metrics,
    get_recent_sessions,
    get_tool_usage_stats,
)
from src.utils.i18n import render_language_selector, t
from src.utils.logging_setup import setup_logging

# ── Deprecation warning (React frontend is the canonical UI) ────────────────
warnings.warn(
    "Streamlit dashboard is deprecated. Use the React frontend (frontend/) instead. "
    "This will be removed in v2.0.",
    DeprecationWarning,
    stacklevel=2,
)

with contextlib.suppress(Exception):
    setup_logging()


def _budget_health_widget(db):
    """Animated gradient budget progress bars for the overview page."""
    from src.monitoring.budget_manager import get_all_budgets
    all_budgets = get_all_budgets(db)
    if not all_budgets:
        return
    with st.expander(t("budget_health"), expanded=False):
        for b in all_budgets:
            pct = min(b.get("spend_pct", 0), 100)
            status = b.get("status", "ok")
            status_class = (
                "budget-bar-critical" if status == "critical"
                else "budget-bar-warning" if status == "warning"
                else "budget-bar-normal"
            )
            name = f"{b['name']} ({b.get('project_name') or 'global'})"
            st.markdown(
                f"""<div class="budget-bar-wrap">
                    <div class="budget-bar-label">
                        <span class="name">{name}</span>
                        <span>¥{b['current_spend_rmb']:.4f} / ¥{b['monthly_limit_rmb']:.2f} ({pct:.1f}%)</span>
                    </div>
                    <div class="budget-bar {status_class}">
                        <div class="budget-bar-fill" style="width: {pct}%;"></div>
                    </div>
                </div>""",
                unsafe_allow_html=True,
            )


def show_overview():
    """Main overview page with KPIs, trends, and recent activity."""
    st.header(t("cost_control_overview"))

    try:
        db = get_db()
    except Exception:
        st.error(t("dashboard_db_error"))
        return

    try:
        metrics = get_overview_metrics(db)
    except Exception:
        st.error(t("dashboard_db_error"))
        return

    if metrics["total_sessions"] == 0:
        st.info(t("no_session_data"))
        st.caption(t("hooks_configured_in"))
        return

    try:
        cache_hit_rate = get_cache_hit_rate(db)
    except Exception:
        cache_hit_rate = 0
    render_metric_row([
        {"label": t("total_cost_rmb"), "value": metrics["total_cost_rmb"], "prefix": "¥"},
        {"label": t("total_sessions"), "value": metrics["total_sessions"]},
        {"label": t("total_tokens"), "value": metrics["total_tokens"]},
        {"label": t("avg_efficiency"), "value": metrics["avg_tokens_per_rmb"],
         "suffix": " tok/RMB"},
        {"label": t("cache_hit_rate"), "value": cache_hit_rate, "suffix": "%"},
    ])

    _budget_health_widget(db)

    start_date, end_date = date_range_filter(key_prefix="overview")
    st.divider()

    st.subheader(t("daily_trends"))
    try:
        daily_df = get_daily_trends_date_filtered(
            db, start_date=str(start_date), end_date=str(end_date)
        )
    except Exception:
        st.error(t("dashboard_db_error"))
        daily_df = None
    if daily_df is not None and not daily_df.empty:
        st.plotly_chart(
            daily_cost_chart(daily_df), width="stretch",
            config={"displayModeBar": False},
        )

        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(
                daily_sessions_bar(daily_df), width="stretch",
                config={"displayModeBar": False},
            )
        with col2:
            try:
                model_df = get_model_distribution(db)
            except Exception:
                model_df = None
            if model_df is not None:
                st.plotly_chart(
                    model_pie_chart(model_df), width="stretch",
                    config={"displayModeBar": False},
                )
    elif daily_df is None:
        pass  # error already shown
    else:
        st.info(t("no_daily_aggregate_data"))

    try:
        tool_df = get_tool_usage_stats(db)
    except Exception:
        tool_df = None
    if tool_df is not None and not tool_df.empty:
        st.subheader(t("tool_usage"))
        st.plotly_chart(
            tool_frequency_bar(tool_df), width="stretch",
            config={"displayModeBar": False},
        )

    st.subheader(t("recent_sessions"))
    try:
        recent_df = get_recent_sessions(db, limit=10)
    except Exception:
        st.error(t("dashboard_db_error"))
        return
    display_df = recent_df.copy()
    display_df["cost_rmb"] = display_df["cost_rmb"].apply(lambda x: f"{x:.6f}")
    display_df.drop(columns=["session_id_full"], inplace=True, errors="ignore")
    st.dataframe(
        display_df, width="stretch", hide_index=True,
        column_config={
            "session_id": t("col_session"),
            "project": t("col_project"),
            "model": t("col_model"),
            "started_at": t("col_started"),
            "status": t("col_status"),
            "input_tokens": st.column_config.NumberColumn(t("col_in_tokens"), format="%d"),
            "output_tokens": st.column_config.NumberColumn(t("col_out_tokens"), format="%d"),
            "cost_rmb": t("col_cost_rmb"),
            "duration_min": st.column_config.NumberColumn(t("col_min"), format="%.1f"),
            "tool_calls": t("col_tools"),
            "tokens_per_rmb": st.column_config.NumberColumn(t("col_tok_per_rmb"), format="%.0f"),
        },
    )
    csv_download_button(recent_df, "recent_sessions.csv", t("download_csv"))


# ── App entry ──────────────────────────────────────────────────────────────

def main():
    """Streamlit dashboard entry point."""
    st.set_page_config(
        page_title=t("app_title"),
        page_icon="💰",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    inject_theme()

    dashboard_config = get_dashboard_config()
    refresh_interval = dashboard_config.get("refresh_interval_seconds", 60)
    if refresh_interval > 0:
        with contextlib.suppress(Exception):
            st.autorefresh(interval=refresh_interval * 1000, limit=None)  # type: ignore[attr-defined]

    st.sidebar.title(t("app_title"))
    st.sidebar.caption(t("app_subtitle"))
    # ── Deprecation banner ──
    st.sidebar.warning(
        "⚠️ **Streamlit Dashboard is deprecated.**\n\n"
        "Use the new React frontend instead:\n\n"
        "```bash\ncd frontend && npm run dev\n```\n"
        "This Streamlit UI will be removed in v2.0.",
        icon="⚠️",
    )
    render_language_selector()

    pg = st.navigation(
        {
            t("nav_dashboard"): [
                st.Page(show_overview, title=t("dashboard"), icon="📊", url_path="dashboard"),
            ],
            t("nav_cost_audit"): [
                st.Page(analysis.show, title=t("insights"), icon="🔍", url_path="insights"),
                st.Page(advanced_analytics.show, title=t("advanced_analytics"), icon="📈", url_path="advanced_analytics"),
                st.Page(sessions.show, title=t("sessions"), icon="📋", url_path="sessions"),
                st.Page(projects.show, title=t("projects"), icon="📁", url_path="projects"),
                st.Page(model_compare.show, title=t("model_compare"), icon="⚖️", url_path="model_compare"),
                st.Page(root_cause.show, title="Root Cause Analysis", icon="🩺", url_path="root_cause"),
            ],
            t("nav_strategy_optimization"): [
                st.Page(prompt_optimizer.show, title=t("prompt_optimizer"), icon="✂️", url_path="prompt_optimizer"),
                st.Page(optimizations.show, title=t("optimizations"), icon="💡", url_path="optimizations"),
                st.Page(agent.show, title="AI Agent", icon="🤖", url_path="agent"),
            ],
            t("nav_organizations"): [
                st.Page(organizations.show, title=t("organizations"), icon="🏢", url_path="organizations"),
            ],
            t("nav_settings"): [
                st.Page(auth.show, title="Account", icon="👤", url_path="account"),
                st.Page(settings_page.show, title=t("config_settings"), icon="⚙️", url_path="config_settings"),
                st.Page(budgets.show, title=t("budgets"), icon="💰", url_path="budgets"),
            ],
            t("nav_monitoring"): [
                st.Page(monitoring.show, title="Monitoring", icon="🖥️", url_path="monitoring"),
                st.Page(alerts_page.show, title=t("alerts"), icon="🔔", url_path="alerts"),
            ],
        }
    )

    pg.run()


if __name__ == "__main__":
    main()
