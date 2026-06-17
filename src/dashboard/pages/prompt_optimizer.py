"""提示词优化页面：基于 LLM 的提示词效率分析。"""

import streamlit as st

from src.llm.prompt_optimizer import estimate_token_savings, optimize_prompt
from src.utils.i18n import t


def show():
    st.header(t("prompt_optimizer"))
    st.caption(t("prompt_optimizer_title"))

    col1, col2 = st.columns([3, 1])
    with col1:
        prompt_text = st.text_area(
            t("paste_your_prompt"),
            height=200,
            placeholder=t("prompt_placeholder"),
            key="prompt_input",
        )
    with col2:
        provider = st.radio(
            t("optimization_provider"),
            ["ollama", "deepseek"],
            format_func=lambda x: t("provider_" + x),
            help=t("provider_help"),
        )
        analyze_btn = st.button(t("analyze_optimize"), type="primary", width="stretch")

    if not analyze_btn or not prompt_text.strip():
        return

    with st.spinner(t("analyzing_with_provider", provider=provider)):
        result = optimize_prompt(prompt_text, provider=provider)

    if not result.get("available"):
        st.error(t("provider_unavailable", error=result.get('error', 'Unknown error')))
        if provider == "ollama":
            st.info(t("ollama_not_running"))
        elif provider == "deepseek":
            st.info(t("deepseek_key_missing"))
        return

    if "error" in result and not result.get("available", True):
        return

    st.divider()

    # Metrics row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(t("original_tokens"), result["original_tokens"])
    with col2:
        st.metric(t("optimized_tokens"), result["optimized_tokens"])
    with col3:
        delta_color = "inverse" if result["tokens_saved"] > 0 else "normal"
        st.metric(t("tokens_saved"), result["tokens_saved"], delta=f"{result['savings_pct']:.1f}%",
                  delta_color=delta_color)  # type: ignore[arg-type]
    with col4:
        savings_rmb = (result["tokens_saved"] / 1000) * 0.001
        st.metric(t("est_cost_savings"), f"\u00a5{savings_rmb:.6f}")

    # Side-by-side comparison
    st.subheader(t("comparison"))
    col1, col2 = st.columns(2)
    with col1:
        st.caption(t("original"))
        st.code(prompt_text, language=None, wrap_lines=True)
    with col2:
        st.caption(t("optimized"))
        st.code(result["optimized_text"], language=None, wrap_lines=True)

    # Suggestions
    if result.get("suggestions"):
        st.subheader(t("suggestions"))
        for s in result["suggestions"]:
            st.markdown(f"- {s}")

    st.caption(t("optimized_by", model=result.get('model', provider), provider=provider))


def show_manual_check():
    """Standalone token comparison without LLM call."""
    st.header(t("manual_token_check"))
    st.caption(t("manual_token_check_desc"))

    col1, col2 = st.columns(2)
    with col1:
        original = st.text_area(t("original_prompt"), height=150, key="manual_orig")
    with col2:
        optimized = st.text_area(t("optimized_prompt"), height=150, key="manual_opt")

    if original and optimized and st.button(t("compare")):
        savings = estimate_token_savings(original, optimized)
        st.metric(t("tokens_saved_metric"), savings["tokens_saved"],
                  delta=f"{savings['savings_pct']:.1f}%")
