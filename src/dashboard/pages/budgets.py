"""预算页面：管理月度限额、查看消耗曲线、创建/编辑预算。"""

import pandas as pd
import streamlit as st

from src.dashboard.api_client import (
    APIError,
    create_budget,
    delete_budget,
    ensure_global_budget,
    get_budget_detail,
    get_budget_overview,
    get_budgets,
    get_daily_spend_current_month,
    toggle_budget,
)
from src.dashboard.components.charts import budget_gauge_chart, burn_down_chart
from src.dashboard.components.export import csv_download_button
from src.utils.i18n import t


def show():
    st.header(t("budgets"))
    st.caption(t("budgets_description"))

    tab1, tab2 = st.tabs([t("tab_budget_overview"), t("tab_manage_budgets")])

    with tab1:
        _render_overview()

    with tab2:
        _render_manage()


def _render_overview():
    try:
        budgets = get_budgets()
    except APIError:
        st.error(t("budgets_load_failed"))
        return

    if not budgets:
        st.info(t("no_budgets_defined"))
        if st.button(t("create_default_budget")):
            try:
                ensure_global_budget()
            except APIError:
                st.error(t("budgets_load_failed"))
                return
            st.rerun()
        return

    try:
        overview_df = pd.DataFrame(get_budget_overview())
    except APIError:
        st.error(t("budgets_load_failed"))
        return

    csv_download_button(overview_df, "budgets.csv", t("download_csv"))

    st.dataframe(
        overview_df, width="stretch", hide_index=True,
        column_config={
            "name": t("col_budget_name"),
            "project_name": t("col_project"),
            "monthly_limit_rmb": st.column_config.NumberColumn(t("col_monthly_limit"), format="¥%.2f"),
            "current_spend_rmb": st.column_config.NumberColumn(t("col_current_spend"), format="¥%.4f"),
            "spend_pct": st.column_config.NumberColumn(t("col_spend_pct"), format="%.1f%%"),
            "status": t("col_status"),
            "enabled": st.column_config.CheckboxColumn(t("col_enabled"), disabled=True),
        },
    )

    st.plotly_chart(budget_gauge_chart(overview_df), width="stretch")

    budget_names = [b["name"] for b in budgets]
    selected = st.selectbox(t("view_burn_down"), budget_names)
    if selected:
        proj = next((b.get("project_name") for b in budgets if b["name"] == selected), None)
        try:
            daily_df = pd.DataFrame(get_daily_spend_current_month(project_name=proj))
        except APIError:
            st.error(t("budgets_load_failed"))
            return

        limit_rmb = next((b["monthly_limit_rmb"] for b in budgets if b["name"] == selected), None)
        if not daily_df.empty:
            st.plotly_chart(burn_down_chart(daily_df, monthly_limit=limit_rmb),
                          width="stretch")

        col1, col2, col3 = st.columns(3)
        for _, b in [(i, b) for i, b in enumerate(budgets) if b["name"] == selected]:
            try:
                detail = get_budget_detail(b["id"])
            except APIError:
                continue
            with col1:
                st.metric(t("daily_burn"), f"¥{detail.get('daily_burn', 0):.4f}")
            with col2:
                st.metric(t("projected_monthly"), f"¥{detail.get('projected_monthly', 0):.4f}")
            with col3:
                st.metric(t("burn_status"), detail.get("burn_status", "unknown"))


def _render_manage():
    with st.expander(t("create_edit_budget"), expanded=True):
        _budget_form()

    try:
        budgets = get_budgets()
    except APIError:
        st.error(t("budgets_load_failed"))
        return

    if not budgets:
        return

    st.subheader(t("existing_budgets"))
    for b in budgets:
        col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
        with col1:
            status = b.get("status", "ok")
            color = {"ok": "green", "warning": "orange", "critical": "red",
                     "disabled": "grey"}.get(status, "grey")
            st.markdown(f"**{b['name']}** :{color}[{status.upper()}]")
            st.caption(t("budget_card_info",
                        limit=b['monthly_limit_rmb'],
                        spend=b['current_spend_rmb'],
                        pct=b.get('spend_pct', 0),
                        channels=b.get('notification_channels', 'console')))
        with col2:
            new_state = st.toggle(t("col_enabled"), value=bool(b["enabled"]), key=f"budget_{b['id']}")
            if new_state != bool(b["enabled"]):
                try:
                    toggle_budget(b["id"], new_state)
                except APIError:
                    st.error(t("budgets_load_failed"))
                    return
                st.rerun()
        with col3:
            try:
                detail = get_budget_detail(b["id"])
            except APIError:
                detail = {}
            st.caption(t("burn_rate_detail", daily_burn=detail.get('daily_burn', 0)))
        with col4:
            if st.button(t("delete"), key=f"del_{b['id']}"):
                try:
                    delete_budget(b["id"])
                except APIError:
                    st.error(t("budgets_load_failed"))
                    return
                st.rerun()
        st.divider()


def _budget_form():
    with st.form("budget_form"):
        name = st.text_input(t("budget_name"), placeholder=t("budget_name_placeholder"))
        col1, col2 = st.columns(2)
        with col1:
            monthly_limit = st.number_input(
                t("monthly_limit_rmb"), min_value=0.0, value=100.0, step=10.0,
                help=t("monthly_limit_help"),
            )
            warning_pct = st.slider(t("warning_threshold_pct"), 50, 100, 80)
        with col2:
            project_name = st.text_input(
                t("project_name_optional"), placeholder=t("project_name_placeholder"),
            )
            critical_pct = st.slider(t("critical_threshold_pct"), 60, 100, 100)
        channels = st.multiselect(
            t("notification_channels"), ["console", "slack", "email"],
            default=["console"],
            help=t("notification_channels_help"),
        )
        enabled = st.checkbox(t("enabled_checkbox"), value=True)

        if st.form_submit_button(t("save_budget"), type="primary") and name:
            try:
                create_budget(
                    name=name, project_name=project_name or None,
                    monthly_limit=monthly_limit, warning_pct=warning_pct,
                    critical_pct=critical_pct, enabled=enabled,
                    notification_channels=",".join(channels),
                )
            except APIError:
                st.error(t("budgets_load_failed"))
                return
            st.toast(t("budget_saved", name=name))
            st.rerun()

