"""仪表盘页面筛选组件。"""

from datetime import date, timedelta

import streamlit as st

from src.utils.i18n import t


def date_range_filter(key_prefix: str = "") -> tuple[date, date]:
    """Date range picker. Returns (start_date, end_date)."""
    col1, col2 = st.columns(2)
    with col1:
        start = st.date_input(
            t("start_date"),
            value=date.today() - timedelta(days=30),
            key=f"{key_prefix}_start",
        )
    with col2:
        end = st.date_input(
            t("end_date"),
            value=date.today(),
            key=f"{key_prefix}_end",
        )
    return start, end


def model_filter(models: list[str], key_prefix: str = "") -> list[str]:
    """Multiselect for model names."""
    if not models:
        st.info(t("no_model_data"))
        return []
    return st.multiselect(
        t("model_filter"),
        options=models,
        default=models,
        key=f"{key_prefix}_model",
    )


def project_filter(projects: list[str], key_prefix: str = "") -> list[str]:
    """Multiselect for project names."""
    if not projects:
        return []
    return st.multiselect(
        t("project_filter"),
        options=projects,
        default=projects,
        key=f"{key_prefix}_project",
    )
