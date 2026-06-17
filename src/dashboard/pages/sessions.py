"""会话页面：会话列表，支持下钻详情。"""

import pandas as pd
import streamlit as st

from src.dashboard.api_client import (
    APIError,
    get_models,
    get_project_names,
    get_session_detail,
    get_sessions,
)
from src.dashboard.components.export import csv_download_button
from src.dashboard.components.filters import date_range_filter, model_filter, project_filter
from src.dashboard.components.metrics import render_metric_card
from src.utils.i18n import t


def show():
    st.header(t("sessions"))
    st.caption(t("sessions_title"))

    try:
        projects = get_project_names()
        models_list = get_models()
    except APIError:
        st.error(t("sessions_load_failed"))
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        selected_projects = project_filter(projects, key_prefix="sess")
    with col2:
        selected_models = model_filter(models_list, key_prefix="sess")
    with col3:
        start_date, end_date = date_range_filter(key_prefix="sess")

    project = selected_projects[0] if len(selected_projects) == 1 else None
    model = selected_models[0] if len(selected_models) == 1 else None

    try:
        result = get_sessions(
            project=project,
            model=model,
            start_date=str(start_date),
            end_date=str(end_date),
            limit=500,
        )
        items = result.get("items", [])
    except APIError:
        st.error(t("sessions_load_failed"))
        return

    if not items:
        st.info(t("no_sessions_in_range"))
        return

    df = pd.DataFrame(items)

    # Apply client-side filtering for multi-select
    if len(selected_projects) > 1:
        df = df[df["project"].isin(selected_projects)]
    if len(selected_models) > 1:
        df = df[df["model"].isin(selected_models)]

    if df.empty:
        st.info(t("no_sessions_in_range"))
        return

    st.metric(t("sessions_found"), len(df))
    csv_download_button(df, "sessions.csv", t("download_csv"))

    display_cols = ["session_id", "project", "model", "started_at", "status",
                    "total_cost", "input_tokens", "output_tokens",
                    "duration_min", "tool_calls"]
    display_df = df[display_cols].copy()
    display_df["session_id"] = display_df["session_id"].apply(
        lambda x: x[:12] + "..." if len(str(x)) > 12 else x
    )

    event = st.dataframe(
        display_df, width="stretch", hide_index=True,
        column_config={
            "total_cost": st.column_config.NumberColumn(t("col_cost_rmb"), format="%.6f"),
            "duration_min": st.column_config.NumberColumn(t("col_duration_min"), format="%.1f"),
        },
        selection_mode="single-row", on_select="rerun",
    )

    # Session detail drill-down
    if event and event.selection and "rows" in event.selection:  # type: ignore[attr-defined]
        rows = event.selection["rows"]  # type: ignore[attr-defined]
        if rows:
            row_idx = rows[0]
            full_id = df.iloc[row_idx]["session_id"]
            try:
                detail = get_session_detail(full_id)
                if detail:
                    _render_session_detail(detail)
            except APIError:
                pass


def _render_session_detail(d: dict):
    st.divider()
    st.subheader(t("session_detail_title", id=d['session_id'][:20]))

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(t("cost_rmb"), f"{d['total_cost']:.6f}", prefix="¥")
    with col2:
        render_metric_card(t("total_tokens"), f"{d['input_tokens'] + d['output_tokens']:,}")
    with col3:
        render_metric_card(t("duration_min"), f"{d['duration_min']:.1f}")
    with col4:
        render_metric_card(t("efficiency"), f"{d['tokens_per_rmb']:,.0f}", suffix=" tok/RMB")

    col1, col2, col3 = st.columns(3)
    with col1:
        render_metric_card(t("input_tokens_detail"), f"{d['input_tokens']:,}")
    with col2:
        render_metric_card(t("output_tokens_detail"), f"{d['output_tokens']:,}")
    with col3:
        render_metric_card(t("cache_hit_tokens"), f"{d['cache_hit_tokens']:,}")

    col1, col2 = st.columns(2)
    with col1:
        render_metric_card(t("api_cost"), f"{d['api_cost']:.6f}", prefix="¥")
    with col2:
        render_metric_card(t("local_cost"), f"{d['local_cost']:.6f}", prefix="¥")

    st.caption(t("session_info_line", model=d['model'], project=d['project'],
                 started=d['started_at'], tools=d['tool_calls']))

    # Tool events sub-table
    if d["tool_events"]:
        st.subheader(t("tool_events"))
        tools_df = pd.DataFrame(d["tool_events"])
        st.dataframe(
            tools_df, width="stretch", hide_index=True,
            column_config={
                "name": t("col_tool_name"),
                "est_input_tokens": t("col_est_input_tokens"),
                "est_result_tokens": t("col_est_result_tokens"),
                "input_size": t("col_input_size"),
                "result_size": t("col_result_size"),
                "timestamp": t("col_timestamp"),
            },
        )
