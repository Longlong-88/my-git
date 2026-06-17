"""告警页面 — 告警历史、突增检测和预算阈值检查。"""

import pandas as pd
import streamlit as st

from src.dashboard.api_client import APIError, check_alerts, get_alerts
from src.utils.i18n import t


def _render_alert_history():
    st.subheader(t("tab_alert_history"))

    col1, col2, col3 = st.columns(3)
    with col1:
        level_filter = st.selectbox(
            t("alert_level"),
            [t("alerts_all"), "warning", "critical"],
            key="alert_level_filter",
        )
    with col2:
        budget_filter = st.text_input(
            t("alerts_budget_id"),
            placeholder=t("alerts_all"),
            key="alert_budget_filter",
        )
    with col3:
        limit = st.number_input(
            t("alerts_limit"), min_value=1, max_value=500, value=50,
        )

    try:
        budget_id = int(budget_filter) if budget_filter else None
        alerts = get_alerts(
            budget_id=budget_id,
            alert_level=None if level_filter == t("alerts_all") else level_filter,
            limit=limit,
        )
    except APIError as exc:
        st.error(t("alerts_load_failed", detail=exc.detail))
        return

    if not alerts:
        st.info(t("alerts_none_recorded"))
        return

    st.caption(t("alerts_count", count=len(alerts)))

    df = pd.DataFrame(alerts)

    for _, row in df.iterrows():
        level = row.get("alert_level", "info")
        icon = "🔴" if level == "critical" else "🟡"
        with st.container(border=True):
            cols = st.columns([1, 11])
            with cols[0]:
                st.markdown(f"### {icon}")
            with cols[1]:
                st.markdown(
                    f"**{row.get('title', t('alerts_default_title'))}**"
                )
                detail_parts = []
                if row.get("spend_rmb") is not None:
                    detail_parts.append(
                        t("alerts_detail_spend", spend=f"{row['spend_rmb']:.4f}")
                    )
                if row.get("limit_rmb"):
                    detail_parts.append(
                        t("alerts_detail_limit", limit=f"{row['limit_rmb']:.2f}")
                    )
                if row.get("budget_name"):
                    detail_parts.append(
                        t("alerts_detail_budget", name=row["budget_name"])
                    )
                if row.get("channels"):
                    detail_parts.append(
                        t("alerts_detail_channels", channels=row["channels"])
                    )
                st.caption(" | ".join(detail_parts))
                st.caption(
                    t(
                        "alerts_detail_triggered",
                        time=row.get("triggered_at", "?"),
                    )
                )


def _render_alert_check():
    st.subheader(t("alerts_run_check"))
    st.caption(t("alerts_run_check_description"))

    if st.button(
        t("alerts_run_check_button"), use_container_width=True, type="primary",
    ):
        with st.spinner(t("alerts_checking")):
            try:
                result = check_alerts()
            except APIError as exc:
                st.error(t("alerts_check_failed", detail=exc.detail))
                return

        budget_results = result.get("budgets", [])
        spike_results = result.get("spikes", [])

        col1, col2 = st.columns(2)
        with col1:
            st.metric(t("alerts_budget_thresholds"), len(budget_results))
        with col2:
            st.metric(t("alerts_daily_spikes"), len(spike_results))

        if budget_results:
            st.markdown(f"**{t('alerts_budget_threshold_results')}**")
            for b in budget_results:
                with st.container(border=True):
                    triggered = b.get("triggered", False)
                    icon = "🔴" if triggered else "✅"
                    st.markdown(
                        t(
                            "alerts_budget_spend_line",
                            icon=icon,
                            name=b.get("budget_name", t("alerts_default_budget")),
                            spend=f"{b.get('spend_rmb', 0):.4f}",
                            limit=f"{b.get('limit_rmb', 0):.2f}",
                            pct=f"{b.get('spend_pct', 0):.1f}",
                        )
                    )
                    if triggered:
                        st.caption(
                            t(
                                "alerts_budget_level_detail",
                                level=b.get("level", "?"),
                                detail=b.get("detail", ""),
                            )
                        )

        if spike_results:
            st.markdown(f"**{t('alerts_spike_detection_results')}**")
            for s in spike_results:
                with st.container(border=True):
                    is_spike = s.get("is_spike", False)
                    icon = "🔴" if is_spike else "✅"
                    st.markdown(
                        t(
                            "alerts_spike_detail_line",
                            icon=icon,
                            date=s.get("date", "?"),
                            cost=f"{s.get('daily_cost_rmb', 0):.4f}",
                            avg=f"{s.get('avg_cost_rmb', 0):.4f}",
                            zscore=f"{s.get('score', 0):.2f}",
                        )
                    )

        if not budget_results and not spike_results:
            st.info(t("alerts_no_results"))


def show():
    st.header(t("alerts"))
    st.caption(t("alerts_page_description"))

    _render_alert_check()
    st.divider()
    _render_alert_history()
