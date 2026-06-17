"""仪表盘页面 CSV/JSON 导出辅助。"""

import json

import pandas as pd
import streamlit as st


def csv_download_button(df: pd.DataFrame, filename: str,
                         label: str = "Download CSV") -> None:
    """Render a CSV download button for a DataFrame."""
    if df.empty:
        return
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(label, csv, filename, "text/csv")


def json_download_button(data, filename: str,
                          label: str = "Download JSON") -> None:
    """Render a JSON download button for list-of-dict data."""
    if not data:
        return
    json_str = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    st.download_button(label, json_str.encode("utf-8"), filename, "application/json")
