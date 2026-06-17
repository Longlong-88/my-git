"""高级分析页面：成本归因、周期对比、预测、增强异常检测。"""

import pandas as pd
import streamlit as st

from src.dashboard.api_client import (
    APIError,
    get_anomalies,
    get_attribution,
    get_daily_trends,
    get_forecast,
    get_period_comparison,
)
from src.dashboard.components.charts import (
    anomaly_scatter,
    attribution_bar_chart,
    forecast_chart,
    period_comparison_chart,
)
from src.dashboard.components.export import csv_download_button
from src.dashboard.components.metrics import render_metric_card
from src.utils.i18n import t

SEVERITY_COLORS = {"minor": "blue", "moderate": "orange", "severe": "red"}


def show():
    st.header(t("advanced_analytics"))
    st.caption(t("advanced_analytics_title"))

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            t("tab_cost_attribution"),
            t("tab_period_comparison"),
            t("tab_predictions"),
            t("tab_enhanced_anomalies"),
        ]
    )

    with tab1:
        _render_attribution()

    with tab2:
        _render_period_comparison()

    with tab3:
        _render_predictions()

    with tab4:
        _render_enhanced_anomalies()


def _render_attribution():
    st.subheader(t("multi_dim_attribution"))

    dimension = st.selectbox(
        t("dimension"),
        ["model_project", "tool", "time_of_day", "day_of_week", "duration", "weekly"],
        format_func=lambda x: t("dimension_" + x),
        key="attr_dimension",
    )

    try:
        items = get_attribution(dimension=dimension)
    except APIError:
        st.error(t("advanced_analytics_load_failed"))
        return

    if not items:
        st.info(t("no_attribution_model_project"))
        return

    df = pd.DataFrame(items)

    if dimension == "model_project":
        # API returns dimension_key with sub_items; build a flat DataFrame for the chart
        rows = []
        for item in items:
            for sub in item.get("sub_items", []):
                rows.append({
                    "model": f"{item['dimension_key']} / {sub['key']}",
                    "total_cost_rmb": sub["value"],
                })
        if not rows:
            st.info(t("no_attribution_model_project"))
            return
        df = pd.DataFrame(rows)
        st.plotly_chart(attribution_bar_chart(df, dimension), width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)
        csv_download_button(df, "attribution_model_project.csv", t("download_csv"))

    elif dimension == "tool":
        df = df.rename(columns={"dimension_key": "tool_name"})
        df = df.rename(columns={"tool_name": "model"})
        st.plotly_chart(attribution_bar_chart(df, dimension), width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)
        csv_download_button(df, "attribution_tool.csv", t("download_csv"))

    elif dimension == "time_of_day":
        df = df.rename(columns={"dimension_key": "bucket"})
        st.bar_chart(df.set_index("bucket")[["total_cost_rmb"]], width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)
        csv_download_button(df, "attribution_time_of_day.csv", t("download_csv"))

    elif dimension == "day_of_week":
        df = df.rename(columns={"dimension_key": "day_name"})
        st.bar_chart(df.set_index("day_name")[["total_cost_rmb"]], width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)
        csv_download_button(df, "attribution_day_of_week.csv", t("download_csv"))

    elif dimension == "duration":
        df = df.rename(columns={"dimension_key": "bucket"})
        st.bar_chart(df.set_index("bucket")[["total_cost_rmb"]], width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)
        csv_download_button(df, "attribution_duration.csv", t("download_csv"))

    elif dimension == "weekly":
        df = df.rename(columns={"dimension_key": "week_label"})
        st.bar_chart(df.set_index("week_label")[["total_cost_rmb"]], width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)
        csv_download_button(df, "attribution_weekly.csv", t("download_csv"))


def _render_period_comparison():
    st.subheader(t("period_over_period"))

    col1, col2, col3 = st.columns(3)
    with col1:
        period = st.selectbox(
            t("period"),
            ["day", "week", "month"],
            format_func=lambda x: t("period_" + x),
            key="po_period",
        )
    with col2:
        metric = st.selectbox(
            t("metric_field"),
            ["cost", "tokens", "sessions"],
            format_func=lambda x: t("metric_" + x),
            key="po_metric",
        )
    with col3:
        group_by = st.selectbox(
            t("group_by"),
            ["model", "project", "overall"],
            format_func=lambda x: t("group_" + x),
            key="po_group",
        )

    try:
        data = get_period_comparison(period=period, metric=metric, group_by=group_by)
    except APIError:
        st.error(t("advanced_analytics_load_failed"))
        return

    if not data:
        st.info(t("no_period_comparison"))
        return

    df = pd.DataFrame(data)

    # Summary metrics
    total_current = sum(d["current_period_value"] for d in data)
    total_prev = sum(d["previous_period_value"] for d in data)
    change = total_current - total_prev
    pct = (change / total_prev * 100) if total_prev > 0 else 0

    cols = st.columns(3)
    with cols[0]:
        if metric == "cost":
            render_metric_card(t("current_period_total"), f"{total_current:.4f}", prefix="¥")
        else:
            render_metric_card(t("current_period_total"), f"{total_current:,.0f}")
    with cols[1]:
        if metric == "cost":
            render_metric_card(t("previous_period_total"), f"{total_prev:.4f}", prefix="¥")
        else:
            render_metric_card(t("previous_period_total"), f"{total_prev:,.0f}")
    with cols[2]:
        direction = "▲" if change > 0 else "▼" if change < 0 else "—"
        render_metric_card(t("change"), f"{pct:+.1f}%", prefix=f"{direction} ")

    st.plotly_chart(period_comparison_chart(data), width="stretch")

    st.dataframe(
        df, width="stretch", hide_index=True,
        column_config={
            "group_key": t("col_group"),
            "current_period_value": st.column_config.NumberColumn(t("col_current"), format="%.4f"),
            "previous_period_value": st.column_config.NumberColumn(t("col_previous"), format="%.4f"),
            "absolute_change": st.column_config.NumberColumn(t("col_abs_change"), format="%.4f"),
            "percentage_change": st.column_config.NumberColumn(t("col_pct_change"), format="%.2f"),
            "direction": t("col_direction"),
        },
    )
    csv_download_button(df, "period_comparison.csv", t("download_csv"))


def _render_predictions():
    st.subheader(t("cost_forecasting"))

    col1, col2 = st.columns(2)
    with col1:
        method = st.selectbox(
            t("method"), ["sma", "ema", "double_ema", "linear", "ensemble"],
            key="fc_method",
        )
    with col2:
        days = st.selectbox(t("forecast_days"), [7, 30], key="fc_days")

    try:
        result = get_forecast(days=days, method=method)
    except APIError:
        st.error(t("advanced_analytics_load_failed"))
        return

    if result["data_points_used"] < 3:
        st.info(t("insufficient_forecast_data", points=result["data_points_used"]))
        return

    df = pd.DataFrame(result["predictions"])

    # Get historical data for the chart
    try:
        historical_items = get_daily_trends(start_date=None, end_date=None)
        historical_df = pd.DataFrame(historical_items) if historical_items else pd.DataFrame()
    except APIError:
        historical_df = pd.DataFrame()

    if not historical_df.empty and "total_cost" in historical_df.columns:
        st.plotly_chart(forecast_chart(historical_df, result["predictions"]), width="stretch")

    # Metrics
    if not df.empty:
        cols = st.columns(3)
        with cols[0]:
            st.metric(t("next_day_forecast"), f"¥{df['predicted_cost'].iloc[0]:.4f}")
        with cols[1]:
            st.metric(t("n_day_total", days=days), f"¥{df['predicted_cost'].sum():.4f}")
        with cols[2]:
            st.metric(t("avg_daily_forecast"), f"¥{df['predicted_cost'].mean():.4f}")

    st.dataframe(
        df, width="stretch", hide_index=True,
        column_config={
            "day_offset": t("col_day_offset"),
            "date": t("col_date"),
            "predicted_cost": st.column_config.NumberColumn(t("col_predicted_cost"), format="¥%.4f"),
            "ci_lower": st.column_config.NumberColumn(t("col_ci_low"), format="¥%.4f"),
            "ci_upper": st.column_config.NumberColumn(t("col_ci_high"), format="¥%.4f"),
            "method": t("col_method"),
        },
    )
    csv_download_button(df, "forecast.csv", t("download_csv"))


def _render_enhanced_anomalies():
    st.subheader(t("enhanced_anomaly_detection"))

    col1, col2, col3 = st.columns(3)
    with col1:
        method = st.selectbox(
            t("detection_method"), ["zscore", "iqr", "moving_avg", "ensemble"],
            key="an_method",
        )
    with col2:
        threshold = st.slider(
            t("threshold"), min_value=1.0, max_value=5.0, value=2.5, step=0.1,
            key="an_threshold",
        )
    with col3:
        window_days = st.slider(
            t("window_days"), min_value=5, max_value=90, value=30, step=5,
            key="an_window",
        )

    try:
        anomalies = get_anomalies(method=method, threshold=threshold, window_days=window_days)
    except APIError:
        st.error(t("advanced_analytics_load_failed"))
        return

    if not anomalies:
        st.info(t("no_anomalies_method", method=method, threshold=threshold))
        return

    df_all = pd.DataFrame(anomalies)

    cols = st.columns(4)
    with cols[0]:
        st.metric(t("total_anomalies"), len(df_all))
    with cols[1]:
        st.metric(t("unique_sessions"), df_all["session_id"].nunique())
    with cols[2]:
        severe_count = len(df_all[df_all.get("severity") == "severe"])
        st.metric(t("severe"), severe_count)
    with cols[3]:
        moderate_count = len(df_all[df_all.get("severity") == "moderate"])
        st.metric(t("moderate"), moderate_count)

    scatter_df = df_all.rename(columns={"score": "z_score"}) if "score" in df_all.columns else df_all.copy()
    if "z_score" not in scatter_df.columns and "score" in df_all.columns:
        scatter_df["z_score"] = df_all["score"]
    st.plotly_chart(anomaly_scatter(scatter_df, threshold=threshold), width="stretch")

    st.dataframe(
        df_all, width="stretch", hide_index=True,
        column_config={
            "session_id": t("col_session"),
            "metric": t("col_type"),
            "value": st.column_config.NumberColumn(t("col_value"), format="%.4f"),
            "score": st.column_config.NumberColumn(t("col_score"), format="%.2f"),
            "mean": st.column_config.NumberColumn(t("col_mean"), format="%.4f"),
            "severity": t("col_severity"),
            "method": t("col_method"),
        },
    )
    csv_download_button(df_all, "enhanced_anomalies.csv", t("download_csv"))
