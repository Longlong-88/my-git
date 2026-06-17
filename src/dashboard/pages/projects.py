"""项目页面：按项目的费用聚合。"""

import streamlit as st

from src.dashboard.api_client import APIError, get_projects
from src.dashboard.components.charts import project_bar_chart
from src.dashboard.components.export import csv_download_button
from src.utils.i18n import t


def show():
    st.header(t("projects"))
    st.caption(t("projects_title"))

    try:
        items = get_projects()
    except APIError:
        st.error(t("projects_load_failed"))
        return

    if not items:
        st.info(t("no_project_data"))
        return

    import pandas as pd

    df = pd.DataFrame(items)

    # Summary cards
    total_projects = len(df)
    total_cost = df["total_cost"].sum()
    total_sessions = df["sessions"].sum()
    top_project = df.iloc[0]["project"] if len(df) > 0 else "-"

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(t("project_count"), total_projects)
    col2.metric(t("projects_total_cost"), f"{total_cost:.6f}")
    col3.metric(t("projects_total_sessions"), total_sessions)
    col4.metric(t("top_project"), top_project)

    # Charts
    st.plotly_chart(project_bar_chart(df), width="stretch")

    # Detail table
    st.subheader(t("project_details"))
    display_df = df.copy()
    display_df["total_cost"] = display_df["total_cost"].apply(lambda x: f"{x:.6f}")
    display_df["cost_saved"] = display_df["cost_saved"].apply(lambda x: f"{x:.6f}")
    st.dataframe(
        display_df, width="stretch", hide_index=True,
        column_config={
            "project": t("col_project"),
            "path": t("col_path"),
            "sessions": t("col_sessions"),
            "total_cost": t("total_cost_rmb"),
            "cost_saved": t("col_est_saved"),
            "first_session": t("col_first_session"),
            "last_session": t("col_last_session"),
        },
    )
    csv_download_button(df, "projects.csv", t("download_csv"))
