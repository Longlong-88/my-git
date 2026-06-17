"""根因分析 — 触发、历史、详情和反馈。"""

from typing import Any

import streamlit as st

from src.dashboard.api_client import (
    APIError,
    get_sessions,
    rca_detail,
    rca_feedback,
    rca_history,
    rca_trigger,
)
from src.dashboard.components.constants import (
    SEVERITY_EMOJI,
)
from src.dashboard.components.metrics import render_metric_row
from src.utils.i18n import t

# ── Severity key → i18n key mapping (used instead of SEVERITY_LABELS) ────
_RCA_SEV_KEY_MAP = {
    "severe": "rca_severity_severe",
    "moderate": "rca_severity_moderate",
    "minor": "rca_severity_minor",
}


def _render_trigger_tab():
    """Tab 1: trigger a new root cause analysis."""
    st.subheader(t("rca_trigger_analysis"))

    # Session picker
    try:
        sessions_resp = get_sessions(limit=50)
        sessions = sessions_resp.get("items", [])
    except APIError:
        sessions = []
        st.warning(t("rca_load_sessions_failed"))

    if not sessions:
        st.info(t("rca_no_sessions"))
        return

    session_options = {
        f"{s['session_id'][:20]}… — {s.get('model', '?')} ({s.get('project', '?')})": s["session_id"]
        for s in sessions
    }
    selected = st.multiselect(
        t("rca_select_sessions"),
        options=list(session_options.keys()),
        help=t("rca_select_sessions_help"),
    )

    col1, col2 = st.columns([3, 1])
    with col1:
        use_llm = st.checkbox(t("rca_use_llm"), value=False)
    with col2:
        llm_provider = st.selectbox(
            t("rca_provider"), ["ollama", "deepseek"],
            disabled=not use_llm,
        )

    if st.button(
        t("rca_run_analysis"), type="primary",
        use_container_width=True, disabled=not selected,
    ):
        session_ids = [session_options[k] for k in selected]
        with st.spinner(t("rca_analyzing_sessions", n=len(session_ids))):
            try:
                result = rca_trigger(
                    session_ids, use_llm=use_llm, llm_provider=llm_provider,
                )
                st.session_state.rca_result = result
                st.success(t("rca_analysis_complete", id=result["id"]))
                st.rerun()
            except APIError as exc:
                st.error(t("rca_analysis_failed", detail=exc.detail))

    # Show last result inline
    cached_result: Any = st.session_state.get("rca_result")
    if cached_result:
        st.divider()
        _render_result_detail(cached_result)


def _render_history_tab():
    """Tab 2: browse past RCA results."""
    st.subheader(t("rca_analysis_history"))

    col1, col2, col3 = st.columns(3)
    with col1:
        severity_filter = st.selectbox(
            t("rca_severity_filter"),
            ["All", "severe", "moderate", "minor"],
            key="rca_sev",
        )
    with col2:
        trigger_filter = st.selectbox(
            t("rca_trigger_filter"),
            ["All", "manual", "auto"],
            key="rca_trigger",
        )
    with col3:
        limit = st.selectbox(t("rca_per_page"), [10, 20, 50], index=1)

    sv = None if severity_filter == "All" else severity_filter
    tt = None if trigger_filter == "All" else trigger_filter

    try:
        resp = rca_history(limit=limit, severity=sv, trigger_type=tt)
        items = resp.get("items", [])
        total = resp.get("total", 0)
    except APIError as exc:
        st.error(t("rca_load_history_failed", detail=exc.detail))
        return

    st.caption(t("rca_analyses_found", total=total))
    if not items:
        st.info(t("rca_no_analyses"))
        return

    for item in items:
        sev = item.get("severity", "minor")
        sev_label = t(_RCA_SEV_KEY_MAP.get(sev, "rca_severity_minor"))
        sev_color = (
            "red" if sev == "severe"
            else "orange" if sev == "moderate"
            else "green"
        )

        with st.expander(
            t(
                "rca_history_expander",
                id=item["id"],
                severity_color=sev_color,
                severity_label=sev_label,
                cause=item.get("primary_cause") or t("rca_unknown_cause"),
                cost=item.get("total_cost_impact_rmb", 0),
            )
        ):
            c1, c2, c3, c4 = st.columns(4)
            c1.metric(t("rca_label_sessions"), item.get("session_count", 0))
            c2.metric(
                t("rca_label_confidence"),
                f"{item.get('confidence_score', 0):.0%}",
            )
            c3.metric(
                t("rca_label_cost_impact"),
                f"¥{item.get('total_cost_impact_rmb', 0):.4f}",
            )
            c4.metric(
                t("rca_label_trigger"),
                item.get("trigger_type", "?"),
            )

            if item.get("llm_used"):
                st.caption(t("rca_llm_enhanced"))

            col_a, col_b, col_c = st.columns(3)
            with col_a:
                if st.button(
                    t("rca_view_details"), key=f"rca_view_{item['id']}",
                ):
                    try:
                        st.session_state.rca_result = rca_detail(item["id"])
                        st.rerun()
                    except APIError as exc:
                        st.error(t("rca_failed_detail", detail=exc.detail))

            with col_b:
                fb = item.get("feedback")
                if fb:
                    emoji = "👍" if fb == "helpful" else "👎"
                    st.caption(t("rca_feedback_label", emoji=emoji))

    # Show detail if loaded
    result = st.session_state.get("rca_result")
    if result:
        st.divider()
        st.subheader(t("rca_full_detail", id=result["id"]))
        _render_result_detail(result)


def _render_result_detail(result: dict):
    """Shared detail view for a single RCA result."""

    sev = result.get("severity", "minor")
    render_metric_row([
        {
            "label": t("rca_label_severity"),
            "value": sev.upper(),
            "suffix": "",
        },
        {
            "label": t("rca_label_confidence"),
            "value": result.get("confidence_score", 0),
            "suffix": "%",
        },
        {
            "label": t("rca_label_cost_impact"),
            "value": result.get("total_cost_impact_rmb", 0),
            "prefix": "¥",
        },
        {
            "label": t("rca_label_sessions"),
            "value": len(result.get("session_ids", [])),
        },
    ])

    # Primary cause
    if result.get("primary_cause"):
        st.markdown(
            t("rca_primary_cause", cause=result["primary_cause"])
        )
    if result.get("root_cause_description"):
        st.markdown(result["root_cause_description"])

    # Contributing factors
    factors = result.get("contributing_factors", [])
    if factors:
        st.markdown(t("rca_contributing_factors"))
        for f in factors:
            st.markdown(f"- {f}")

    # Pattern matches
    patterns = result.get("patterns_matched", [])
    if patterns:
        st.markdown(t("rca_pattern_matches"))
        for p in patterns:
            p_name = p.get("pattern_name", "?")
            p_conf = p.get("confidence", 0)
            p_desc = p.get("description", "")
            matched = "✅" if p.get("matched") else "❌"
            st.markdown(
                t(
                    "rca_pattern_item",
                    matched=matched,
                    name=p_name,
                    confidence=p_conf,
                    description=p_desc,
                )
            )

    # Recommendations
    recs = result.get("recommendations", [])
    if recs:
        st.markdown(t("rca_recommendations"))
        for r in recs:
            p_icon = SEVERITY_EMOJI.get(r.get("priority", "low"), "⚪")
            st.markdown(
                t(
                    "rca_recommendation_item",
                    icon=p_icon,
                    title=r.get("title", "?"),
                    category=r.get("category", "?"),
                    savings=r.get("estimated_savings_rmb", 0),
                    description=r.get("description", ""),
                )
            )

    # LLM summary
    if result.get("llm_used") and result.get("llm_summary"):
        with st.expander(t("rca_llm_summary"), expanded=False):
            st.info(result["llm_summary"])

    # Feedback
    st.divider()
    fb_current = result.get("feedback")
    if fb_current:
        fb_display = (
            t("rca_helpful") if fb_current == "helpful"
            else t("rca_not_helpful")
        )
        st.caption(t("rca_current_feedback", feedback=fb_display))
    else:
        col_fb1, col_fb2, col_fb3 = st.columns([1, 1, 2])
        with col_fb1:
            if st.button(t("rca_helpful"), key=f"fb_help_{result['id']}"):
                try:
                    rca_feedback(result["id"], "helpful")
                    st.success(t("rca_feedback_thanks"))
                    st.rerun()
                except APIError as exc:
                    st.error(t("rca_failed_detail", detail=exc.detail))
        with col_fb2:
            if st.button(t("rca_not_helpful"), key=f"fb_not_{result['id']}"):
                try:
                    rca_feedback(result["id"], "not_helpful")
                    st.success(t("rca_feedback_thanks"))
                    st.rerun()
                except APIError as exc:
                    st.error(t("rca_failed_detail", detail=exc.detail))


def show():
    """Entry point for the Root Cause Analysis page."""
    st.header(t("rca_title"))
    st.caption(t("rca_subtitle"))

    tab1, tab2 = st.tabs([t("rca_tab_analyze"), t("rca_tab_history")])

    with tab1:
        _render_trigger_tab()

    with tab2:
        _render_history_tab()
