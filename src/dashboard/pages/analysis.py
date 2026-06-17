"""分析页面：建议、异常、趋势和模型路由洞察。"""

import pandas as pd
import streamlit as st

from src.dashboard.api_client import (
    APIError,
    get_analysis_anomalies,
    get_cost_trend,
    get_monthly_projection,
    get_project_trends,
    get_recommendations,
    get_router_log,
    get_routing_stats,
    get_savings_potential,
    get_savings_summary,
    get_savings_trend,
    run_analysis_cycle,
)
from src.dashboard.components.charts import anomaly_scatter, routing_pie, savings_trend_chart
from src.dashboard.components.constants import SEVERITY_COLORS, SEVERITY_EMOJI
from src.dashboard.components.export import csv_download_button
from src.utils.i18n import t


def show():
    st.header(t("analysis_insights"))
    st.caption(t("analysis_description"))

    tab1, tab2, tab3, tab4 = st.tabs(
        [t("tab_recommendations"), t("tab_anomalies"), t("tab_trends"), t("tab_model_router")]
    )

    with tab1:
        _render_recommendations()

    with tab2:
        _render_anomalies()

    with tab3:
        _render_trends()

    with tab4:
        _render_router()


def _render_recommendations():
    st.subheader(t("actionable_recommendations"))

    if st.button(t("run_analysis_cycle"), help=t("run_analysis_help")):
        with st.spinner(t("running_analysis")):
            try:
                summary = run_analysis_cycle()
            except APIError:
                st.error(t("analysis_load_failed"))
                return
        st.toast(t("found_issues",
                   total=summary['total_findings'],
                   rules=summary['rules_evaluated'],
                   savings=f"{summary['total_potential_savings_rmb']:.4f}"))
        st.rerun()

    try:
        recs = get_recommendations()
        potential = get_savings_potential()
    except APIError:
        st.error(t("analysis_load_failed"))
        return

    if not recs:
        st.info(t("no_recommendations_yet"))
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        high_count = sum(1 for r in recs if r["priority"] == "high")
        st.metric(t("high_priority"), high_count)
    with col2:
        st.metric(t("total_recommendations"), len(recs))
    with col3:
        st.metric(t("addressable_savings"),
                  f"¥{potential['total_addressable_savings_rmb']:.4f}")

    if potential.get("by_category"):
        st.caption(t("savings_by_category"))
        cat_data = pd.DataFrame([
            {"category": k, "savings": v}
            for k, v in potential["by_category"].items()
        ])
        st.bar_chart(cat_data.set_index("category"), width="stretch")

    st.divider()

    for r in recs:
        icon = SEVERITY_EMOJI.get(r["priority"], "")
        color = SEVERITY_COLORS.get(r["priority"], "grey")
        with st.container():
            st.markdown(
                f"{icon} **{r['title']}** "
                f":{color}[{r['priority'].upper()}] "
                f"— *¥{r['estimated_savings_rmb']:.4f}*"
            )
            st.caption(r["description"])
            if r.get("session_id"):
                st.caption(f"Session: `{r['session_id'][:24]}...`")


def _render_anomalies():
    st.subheader(t("anomaly_detection"))

    threshold = st.slider(
        t("zscore_threshold"), min_value=1.0, max_value=5.0,
        value=2.5, step=0.1,
        help=t("zscore_threshold_help"),
    )

    try:
        anomalies = get_analysis_anomalies(threshold=threshold)
    except APIError:
        st.error(t("analysis_load_failed"))
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(t("cost_anomalies"), len(anomalies["cost_anomalies"]))
    with col2:
        st.metric(t("token_anomalies"), len(anomalies["token_anomalies"]))
    with col3:
        st.metric(t("tool_anomalies"), len(anomalies["tool_anomalies"]))

    if anomalies["total_anomalies"] == 0:
        st.info(t("no_anomalies_detected"))
        return

    all_anomalies = (
        [("Cost", a) for a in anomalies["cost_anomalies"]] +
        [("Token", a) for a in anomalies["token_anomalies"]] +
        [("Tool", a) for a in anomalies["tool_anomalies"]]
    )

    df = pd.DataFrame([{
        "type": t,
        "session": a["session_id"][:16],
        "value": a["value"],
        "z_score": a["score"],
        "mean": a.get("mean", 0),
    } for t, a in all_anomalies])

    st.plotly_chart(anomaly_scatter(df, threshold=threshold), width="stretch")

    st.dataframe(
        df, width="stretch", hide_index=True,
        column_config={
            "type": t("col_metric"),
            "session": t("col_session"),
            "value": st.column_config.NumberColumn(t("col_value"), format="%.4f"),
            "z_score": st.column_config.NumberColumn(t("col_zscore"), format="%.2f"),
            "mean": st.column_config.NumberColumn(t("col_mean"), format="%.4f"),
        },
    )
    csv_download_button(df, "anomalies.csv", t("download_csv"))


def _render_trends():
    st.subheader(t("cost_trends"))

    try:
        trend = get_cost_trend()
        projection = get_monthly_projection()
        savings_df = pd.DataFrame(get_savings_trend())
        savings = get_savings_summary()
        project_df = pd.DataFrame(get_project_trends())
    except APIError:
        st.error(t("analysis_load_failed"))
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        direction = trend.get("direction", "stable")
        emoji = {"increasing": "📈", "decreasing": "📉", "stable": "➡️"}.get(direction, "")
        st.metric(t("trend_direction"), f"{emoji} {direction.title()}")
    with col2:
        st.metric(t("daily_slope"), f"{trend.get('daily_slope_rmb', 0):.6f} RMB/day")
    with col3:
        st.metric(t("volatility"), f"{trend.get('volatility', 0):.2%}")

    if not savings_df.empty:
        st.plotly_chart(savings_trend_chart(savings_df), width="stretch")

    st.divider()
    st.subheader(t("monthly_projection"))

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(t("projected_monthly_cost"),
                  f"¥{projection.get('projected_monthly_rmb', 0):.4f}")
    with col2:
        st.metric(t("low_estimate_95ci"),
                  f"¥{projection.get('confidence_low', 0):.4f}")
    with col3:
        st.metric(t("high_estimate_95ci"),
                  f"¥{projection.get('confidence_high', 0):.4f}")

    st.divider()
    st.subheader(t("savings_summary"))
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(t("total_spend"), f"¥{savings['total_spend_rmb']:.4f}")
    with col2:
        st.metric(t("potential_savings"), f"¥{savings['total_potential_savings_rmb']:.4f}")
    with col3:
        st.metric(t("savings_rate"), f"{savings['savings_rate']:.1%}")

    st.divider()
    st.subheader(t("project_breakdown"))
    if not project_df.empty:
        st.dataframe(
            project_df, width="stretch", hide_index=True,
            column_config={
                "project": t("col_project"),
                "total_cost": st.column_config.NumberColumn(t("col_total_cost"), format="¥%.4f"),
                "sessions": st.column_config.NumberColumn(t("col_sessions"), format="%d"),
                "cost_share": st.column_config.NumberColumn(t("col_share"), format="%.1%%"),
                "cost_saved": st.column_config.NumberColumn(t("col_saved"), format="¥%.4f"),
            },
        )
        csv_download_button(project_df, "project_trends.csv", t("download_csv"))
    else:
        st.info(t("no_project_data_yet"))


def _render_router():
    st.subheader(t("model_routing_insights"))

    try:
        stats = get_routing_stats()
    except APIError:
        st.error(t("analysis_load_failed"))
        return

    if stats["total_routing_decisions"] == 0:
        st.info(t("no_routing_decisions"))
        with st.expander(t("try_complexity_scorer")):
            prompt = st.text_area(t("paste_prompt"), height=100,
                                  placeholder=t("enter_sample_prompt"))
            if prompt:
                from src.analysis.model_router import recommend_model, score_complexity
                scoring = score_complexity(prompt)
                rec = recommend_model(scoring["complexity_score"])
                st.metric(t("complexity_score"), f"{scoring['complexity_score']:.2f}")
                st.metric(t("recommended_model"), rec["model"])
                st.caption(rec["reason"])
        return

    st.metric(t("total_routing_decisions"), stats["total_routing_decisions"])
    st.metric(t("routing_potential_savings"), f"¥{stats['potential_savings_rmb']:.4f}")

    if stats["by_model"]:
        df = pd.DataFrame(stats["by_model"])
        st.plotly_chart(routing_pie(df), width="stretch")
        st.dataframe(
            df, width="stretch", hide_index=True,
            column_config={
                "model": t("col_model_used"),
                "count": st.column_config.NumberColumn(t("col_decisions"), format="%d"),
                "actual_cost": st.column_config.NumberColumn(t("col_actual_cost"), format="¥%.4f"),
                "saved_vs_pro": st.column_config.NumberColumn(t("col_saved_vs_pro"), format="¥%.4f"),
            },
        )

    try:
        router_log = pd.DataFrame(get_router_log(limit=30))
    except APIError:
        return

    if not router_log.empty:
        st.subheader(t("recent_routing_decisions"))
        st.dataframe(
            router_log, width="stretch", hide_index=True,
            column_config={
                "session_id": t("col_session"),
                "complexity_score": st.column_config.NumberColumn(t("col_complexity"), format="%.2f"),
                "selected_model": t("col_selected_model"),
                "decision_reason": t("col_reason"),
                "actual_cost": st.column_config.NumberColumn(t("col_actual_cost"), format="¥%.6f"),
                "pro_cost": st.column_config.NumberColumn(t("col_if_pro"), format="¥%.6f"),
                "routed_at": t("col_routed_at"),
            },
        )
