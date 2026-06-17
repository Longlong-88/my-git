"""指标卡片组件 — Apple 风格简洁卡片。"""

import streamlit as st


def render_metric_card(label: str, value, prefix: str = "", suffix: str = ""):
    """Render a single clean metric card with subtle hover border accent."""
    if isinstance(value, (int, float)):
        if suffix == "%":
            formatted_value = f"{value * 100:.1f}"
        elif isinstance(value, int) or (isinstance(value, float) and value == int(value)):
            formatted_value = f"{int(value):,}"
        else:
            formatted_value = f"{value:,.2f}"
    else:
        formatted_value = str(value)

    display_value = f"{prefix}{formatted_value}{suffix}"
    st.markdown(
        f"""<div class="metric-card">
            <p class="metric-label">{label}</p>
            <h2 class="metric-value">{display_value}</h2>
        </div>""",
        unsafe_allow_html=True,
    )


def render_metric_row(metrics: list[dict]):
    """Render a horizontal row of metric cards.

    Each dict should have: label, value, and optionally prefix, suffix.
    """
    cols = st.columns(len(metrics))
    for i, m in enumerate(metrics):
        with cols[i]:
            render_metric_card(
                label=m["label"],
                value=m["value"],
                prefix=m.get("prefix", ""),
                suffix=m.get("suffix", ""),
            )
