"""AI 优化代理 — 智能瓶颈分析和自动优化。"""

import streamlit as st

from src.dashboard.api_client import (
    APIError,
    agent_analyze,
    agent_create_plan,
    agent_execute,
    agent_history,
    agent_plan_detail,
    agent_plans,
    agent_stats,
    agent_status,
)
from src.utils.i18n import t

CATEGORY_ICONS = {
    "database": "🗄️", "cache": "⚡", "code_structure": "🧩",
    "model_selection": "🤖", "token_efficiency": "📝",
    "cost_spike": "📈", "tool_optimization": "🔧",
    "usage_pattern": "⏰", "prompt_optimization": "💬", "other": "📌",
}
STATUS_COLORS = {
    "idle": "gray", "analyzing": "blue", "planning": "orange",
    "awaiting_approval": "purple", "executing": "green",
    "verifying": "teal", "complete": "green",
}


def show():
    st.header(t("agent_title"))
    st.caption(t("agent_subtitle"))

    # ── Status Bar ──────────────────────────────────────────────────────────
    try:
        status_data = agent_status()
        stats_data = agent_stats()
    except APIError as exc:
        st.error(t("agent_connect_failed", detail=exc.detail))
        return

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        status = status_data.get("status", "idle")
        color = STATUS_COLORS.get(status, "gray")
        st.markdown(t("agent_status_line", status=status.upper(), color=color))
    with col2:
        plan_id = status_data.get("current_plan_id")
        st.metric(t("agent_active_plan"), plan_id or t("agent_none"))
    with col3:
        try:
            plans_list = agent_plans(limit=1).get("items", [])
            latest = plans_list[0] if plans_list else None
            st.metric(
                t("agent_last_analysis"),
                str(latest["created_at"])[:19] if latest else t("never"),
            )
        except APIError:
            st.metric(t("agent_last_analysis"), t("agent_unknown"))
    with col4:
        st.metric(
            t("agent_total_savings"),
            f"¥{stats_data.get('total_savings_achieved_rmb', 0):.4f}",
        )

    st.divider()

    # ── Tabs ────────────────────────────────────────────────────────────────
    tab1, tab2, tab3, tab4 = st.tabs([
        t("agent_tab_analyze"), t("agent_tab_plans"),
        t("agent_tab_execute"), t("agent_tab_history"),
    ])

    # ── Tab 1: Analyze ──────────────────────────────────────────────────────
    with tab1:
        _render_analyze_tab()

    # ── Tab 2: Plans ────────────────────────────────────────────────────────
    with tab2:
        _render_plans_tab()

    # ── Tab 3: Execute ──────────────────────────────────────────────────────
    with tab3:
        _render_execute_tab()

    # ── Tab 4: History ──────────────────────────────────────────────────────
    with tab4:
        _render_history_tab()


def _render_analyze_tab():
    st.subheader(t("agent_system_bottleneck_analysis"))

    col_a, col_b = st.columns([3, 1])
    with col_a:
        use_llm = st.checkbox(
            t("agent_use_llm"), value=False,
            help=t("agent_use_llm_help"),
        )
    with col_b:
        llm_provider = st.selectbox(
            t("agent_llm_provider"), ["ollama", "deepseek"],
            disabled=not use_llm,
        )

    if st.button(t("agent_run_analysis"), type="primary", use_container_width=True):
        with st.spinner(t("agent_analyzing")):
            try:
                st.session_state.report = agent_analyze(
                    use_llm=use_llm, llm_provider=llm_provider,
                )
                st.session_state.plan = None
                st.session_state.exec_result = None
            except APIError as exc:
                st.error(t("agent_analysis_failed", detail=exc.detail))
                st.session_state.report = None

    report = st.session_state.get("report")
    if report:
        st.divider()
        st.subheader(t("agent_analysis_results"))

        ms = report.get("metrics_summary", {})
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric(
            t("agent_db_tables"),
            ms.get("table_row_counts", {}).get("sessions", "?"),
        )
        c2.metric(
            t("agent_cache_hit_rate"),
            f"{ms.get('avg_cache_hit_rate', 0):.1%}",
        )
        c3.metric(t("agent_models"), ms.get("model_count", 0))
        c4.metric(t("agent_rule_findings"), ms.get("rule_findings_count", 0))
        c5.metric(t("agent_anomalies_count"), ms.get("anomaly_count", 0))

        if report.get("llm_used"):
            st.info(t("agent_llm_analysis_via", provider=report.get("llm_provider", "?")))

        bottlenecks = report.get("bottlenecks", [])
        if not bottlenecks:
            st.success(t("agent_no_bottlenecks"))
        else:
            st.markdown(t("agent_bottlenecks_found", n=len(bottlenecks)))
            for b in bottlenecks:
                icon = CATEGORY_ICONS.get(b.get("category", "other"), "📌")
                with st.expander(
                    t(
                        "agent_bottleneck_expander",
                        icon=icon,
                        severity=b.get("severity", "?").upper(),
                        title=b.get("title") or t("agent_unknown"),
                        cost=b.get("estimated_monthly_impact_rmb", 0),
                    )
                ):
                    st.markdown(
                        t("agent_label_category",
                          value=b.get("category", "?"))
                    )
                    st.markdown(
                        t("agent_label_description",
                          value=b.get("description", t("agent_na")))
                    )
                    st.markdown(
                        t("agent_label_evidence",
                          value=b.get("evidence", t("agent_na")))
                    )
                    st.markdown(
                        t("agent_label_suggestion",
                          value=b.get("suggestion", t("agent_na")))
                    )
                    st.progress(
                        {"high": 0.9, "medium": 0.6, "low": 0.3}.get(
                            b.get("severity", "low"), 0.3,
                        ),
                        text=t(
                            "agent_severity_text",
                            severity=b.get("severity", "?"),
                        ),
                    )

        # Generate Plan
        st.divider()
        mode = st.radio(
            t("agent_plan_mode_label"), ["semi_auto", "auto"], horizontal=True,
            help=t("agent_plan_mode_help"),
        )
        if st.button(t("agent_generate_plan"), type="primary"):
            with st.spinner(t("agent_generating_plan")):
                try:
                    st.session_state.plan = agent_create_plan(
                        report=report, mode=mode,
                    )
                    st.success(
                        t("agent_plan_created",
                          id=st.session_state.plan["id"])
                    )
                    st.rerun()
                except APIError as exc:
                    st.error(t("agent_plan_generation_failed", detail=exc.detail))


def _render_plans_tab():
    st.subheader(t("agent_optimization_plans"))

    try:
        all_plans = agent_plans(limit=50).get("items", [])
    except APIError as exc:
        st.error(t("agent_load_plans_failed", detail=exc.detail))
        return

    if not all_plans:
        st.info(t("agent_no_plans_yet"))
    else:
        for p in all_plans:
            status_color = STATUS_COLORS.get(p["status"], "gray")
            with st.expander(
                t(
                    "agent_plan_expander",
                    id=p["id"],
                    status=p["status"],
                    status_color=status_color,
                    mode=p["mode"],
                    savings=p.get("total_estimated_savings_rmb", 0),
                )
            ):
                c1, c2, c3 = st.columns(3)
                c1.metric(
                    t("agent_actions"),
                    f"{p.get('actions_executed', 0)}/{p.get('actions_total', 0)}",
                )
                c2.metric(
                    t("agent_est_savings"),
                    f"¥{p.get('total_estimated_savings_rmb', 0):.4f}",
                )
                c3.metric(
                    t("agent_actual_savings"),
                    f"¥{p.get('total_actual_savings_rmb', 0):.4f}",
                )
                st.caption(
                    t("agent_created_label",
                      created=p.get("created_at", "?"))
                )

                if st.button(t("agent_load_detail"), key=f"load_plan_{p['id']}"):
                    try:
                        st.session_state.plan = agent_plan_detail(p["id"])
                        st.rerun()
                    except APIError as exc:
                        st.error(t("agent_load_plan_failed", detail=exc.detail))

        # Show loaded plan actions
        plan_data = st.session_state.get("plan")
        if plan_data:
            actions = plan_data.get("actions", [])
            if actions:
                st.divider()
                st.markdown(
                    t("agent_loaded_plan_actions", id=plan_data["id"])
                )
                for a in actions:
                    icon = CATEGORY_ICONS.get(a.get("category", "other"), "📌")
                    auto_badge = "🤖 Auto" if a.get("auto_applicable") else "👤 Review"
                    st.markdown(
                        t(
                            "agent_action_summary",
                            icon=icon,
                            title=a.get("title", "?"),
                            priority=a.get("priority", "?"),
                            badge=auto_badge,
                            savings=a.get("estimated_savings_rmb", 0),
                        )
                    )


def _render_execute_tab():
    st.subheader(t("agent_execute_plan"))

    plan = st.session_state.get("plan")
    if not plan:
        try:
            plans_list = agent_plans(limit=1).get("items", [])
            if plans_list:
                plan = agent_plan_detail(plans_list[0]["id"])
                st.session_state.plan = plan
        except APIError:
            pass

    if not plan:
        st.info(t("agent_no_active_plan"))
        return

    plan_id = plan["id"]
    st.markdown(
        t("agent_plan_info", id=plan_id,
          mode=plan.get("mode", "?"), status=plan.get("status", "?"))
    )

    actions = plan.get("actions", [])
    if actions:
        selected = []
        for a in actions:
            icon = CATEGORY_ICONS.get(a.get("category", "other"), "📌")
            auto_label = " [AUTO]" if a.get("auto_applicable") else ""
            key = f"action_{plan_id}_{a['action_index']}"
            if st.checkbox(
                t(
                    "agent_action_checkbox",
                    icon=icon,
                    auto_label=auto_label,
                    title=a.get("title", "?"),
                    savings=a.get("estimated_savings_rmb", 0),
                    priority=a.get("priority", "?"),
                ),
                value=a.get("auto_applicable", False),
                key=key,
            ):
                selected.append(a["action_index"])

        c1, c2 = st.columns(2)
        with c1:
            dry_run = st.checkbox(t("agent_dry_run"), value=False)
        with c2:
            exec_disabled = len(selected) == 0 and not dry_run
            if st.button(
                t("agent_execute_selected"), type="primary",
                disabled=exec_disabled, use_container_width=True,
            ):
                with st.spinner(t("agent_executing")):
                    try:
                        st.session_state.exec_result = agent_execute(
                            plan_id,
                            action_ids=selected if selected else None,
                            dry_run=dry_run,
                        )
                        st.rerun()
                    except APIError as exc:
                        st.error(t("agent_execution_failed", detail=exc.detail))

    exec_result = st.session_state.get("exec_result")
    if exec_result:
        st.divider()
        st.subheader(t("agent_execution_result"))
        c1, c2, c3 = st.columns(3)
        c1.metric(t("agent_executed"), exec_result.get("executed", 0))
        c2.metric(t("agent_total_actions"), exec_result.get("total_actions", 0))
        c3.metric(
            t("agent_savings_metric"),
            f"¥{exec_result.get('total_savings_rmb', 0):.4f}",
        )
        if exec_result.get("dry_run"):
            st.warning(t("agent_dry_run_warning"))

        for r in exec_result.get("results", []):
            status_icon = (
                "✅" if r["status"] == "completed"
                else "⏳" if r["status"] == "pending"
                else "❌"
            )
            st.markdown(
                t(
                    "agent_exec_result_item",
                    status_icon=status_icon,
                    title=r.get("title", "?"),
                    status=r["status"],
                    savings=r.get("savings_achieved_rmb", 0),
                )
            )
            if r.get("note"):
                st.caption(f"  {r['note']}")
            if r.get("error"):
                st.caption(t("agent_action_error", error=r["error"]))


def _render_history_tab():
    st.subheader(t("agent_execution_history"))

    try:
        history_data = agent_history(limit=100)
        execs = history_data.get("items", [])
    except APIError as exc:
        st.error(t("agent_load_history_failed", detail=exc.detail))
        return

    if not execs:
        st.info(t("agent_no_executions"))
        return

    total_savings = sum(
        e.get("savings_achieved_rmb", 0) for e in execs
        if e.get("status") == "completed"
    )
    c1, c2 = st.columns(2)
    c1.metric(t("agent_total_executions"), len(execs))
    c2.metric(t("agent_lifetime_savings"), f"¥{total_savings:.4f}")

    st.divider()
    for e in execs:
        status_icon = (
            "✅" if e.get("status") == "completed"
            else "⏳" if e.get("status") == "pending"
            else "❌"
        )
        icon = CATEGORY_ICONS.get(e.get("category", "other"), "📌")
        st.markdown(
            t(
                "agent_history_item",
                status_icon=status_icon,
                icon=icon,
                title=e.get("action_title", "?"),
                mode=e.get("mode", "?"),
                savings=e.get("savings_achieved_rmb", 0),
                created=str(e.get("created_at", ""))[:19],
            )
        )
