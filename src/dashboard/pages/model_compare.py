"""模型对比页面：跨模型的假设成本比较。"""

import streamlit as st

from src.core.cost_calculator import compare_model_cost
from src.dashboard.components.charts import model_comparison_bar
from src.utils.i18n import t

MODEL_LABEL_KEYS = {
    "deepseek-8b-local": "model_deepseek_local",
    "deepseek-v4-flash": "model_deepseek_flash",
    "deepseek-v4-pro": "model_deepseek_pro",
}


def _model_label(model_id: str) -> str:
    """Return the translated display name for a model id."""
    key = MODEL_LABEL_KEYS.get(model_id, model_id)
    return t(key)


def show():
    st.header(t("model_cost_comparison"))
    st.caption(t("model_compare_description"))

    col1, col2 = st.columns(2)
    with col1:
        input_tokens = st.number_input(
            t("input_tokens"), min_value=0, value=5000, step=1000,
            help=t("input_tokens_help"),
        )
    with col2:
        output_tokens = st.number_input(
            t("output_tokens"), min_value=0, value=2000, step=500,
            help=t("output_tokens_help"),
        )

    total = input_tokens + output_tokens
    st.caption(t("total_tokens_label", total=total))

    comparisons = compare_model_cost(input_tokens, output_tokens)

    # Render chart
    st.plotly_chart(model_comparison_bar(comparisons), width="stretch")

    # Savings breakdown
    _render_savings_table(comparisons)


def _render_savings_table(comparisons: list[dict]):
    if len(comparisons) < 2:
        return

    pro_cost = next((c["cost_rmb"] for c in comparisons if c["model"] == "deepseek-v4-pro"), 0)
    flash_cost = next((c["cost_rmb"] for c in comparisons if c["model"] == "deepseek-v4-flash"), 0)
    local_cost = next((c["cost_rmb"] for c in comparisons if c["model"] == "deepseek-8b-local"), 0)

    st.subheader(t("savings_analysis"))

    col1, col2 = st.columns(2)
    with col1:
        flash_vs_pro = pro_cost - flash_cost
        pct = (flash_vs_pro / pro_cost * 100) if pro_cost > 0 else 0
        st.metric(
            t("flash_vs_pro"), f"{flash_vs_pro:.6f} RMB",
            delta=f"Save {pct:.0f}%",
            delta_color="inverse",
        )
    with col2:
        local_vs_pro = pro_cost - local_cost
        pct = (local_vs_pro / pro_cost * 100) if pro_cost > 0 else 0
        st.metric(
            t("local_vs_pro"), f"{local_vs_pro:.6f} RMB",
            delta=f"Save {pct:.0f}%",
            delta_color="inverse",
        )

    st.divider()
    st.subheader(t("model_details"))
    for c in comparisons:
        model_label = _model_label(c["model"])
        detail = c.get("detail", {})
        with st.container():
            st.markdown(f"**{model_label}** — {c['cost_rmb']:.6f} RMB")
            if "input_cost" in detail:
                st.caption(f"  Input: {detail['input_cost']:.6f} | "
                           f"Output: {detail['output_cost']:.6f}")
            if "effective_input_price" in detail:
                st.caption(f"  Effective price: {detail['effective_input_price']:.4f} / 1K tokens (input)")
