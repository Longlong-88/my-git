"""优化页面：规则、检测到的节省和应用操作。"""

import pandas as pd
import streamlit as st

from src.dashboard.api_client import (
    APIError,
    auto_apply,
    check_rule_name,
    create_rule,
    delete_rule,
    get_auto_apply_candidates,
    get_auto_apply_summary,
    get_custom_rules,
    get_optimization_log,
    get_optimization_rules,
    get_savings_by_rule_type,
    mark_optimization_applied,
    toggle_rule,
    update_rule,
)
from src.dashboard.api_client import (
    test_rule as api_test_rule,
)
from src.dashboard.components.charts import savings_by_type_bar
from src.dashboard.components.constants import SEVERITY_COLORS
from src.dashboard.components.export import csv_download_button
from src.utils.i18n import t

_RULE_TEMPLATES = [
    {
        "name": "Expensive Session Detector",
        "description": "Detect sessions with total cost above ¥1.00.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, total_cost_rmb as input_tokens FROM cost_summaries WHERE total_cost_rmb > ?",
        "threshold": 1.0,
        "suggestion": "Expensive session detected: cost exceeds threshold",
        "severity": "high",
    },
    {
        "name": "Idle Session Detector",
        "description": "Detect sessions running longer than 2 hours.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, duration_minutes as input_tokens FROM cost_summaries WHERE duration_minutes > ?",
        "threshold": 120.0,
        "suggestion": "Long-running session: duration exceeds threshold",
        "severity": "medium",
    },
    {
        "name": "Low Efficiency Session",
        "description": "Detect sessions with low tokens-per-RMB efficiency.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, tokens_per_rmb as input_tokens FROM cost_summaries WHERE tokens_per_rmb < ? AND tokens_per_rmb > 0",
        "threshold": 5000.0,
        "suggestion": "Low efficiency: fewer tokens per RMB than expected",
        "severity": "low",
    },
    {
        "name": "High Output Token Session",
        "description": "Detect sessions with unusually high output tokens.",
        "rule_type": "custom_sql",
        "condition_sql": "SELECT session_id, total_output_tokens as input_tokens FROM cost_summaries WHERE total_output_tokens > ?",
        "threshold": 10000.0,
        "suggestion": "High output tokens exceed threshold",
        "severity": "medium",
    },
]

_TEMPLATE_I18N = {
    0: ("template_expensive_session", "template_expensive_session_desc"),
    1: ("template_idle_session", "template_idle_session_desc"),
    2: ("template_low_efficiency", "template_low_efficiency_desc"),
    3: ("template_high_output", "template_high_output_desc"),
}


def show():
    st.header(t("optimization_insights"))
    st.caption(t("optimization_description"))

    try:
        rules_list = get_optimization_rules()
        log_list = get_optimization_log()
        savings_list = get_savings_by_rule_type()
        apply_stats = get_auto_apply_summary()
    except APIError:
        st.error(t("optimizations_load_failed"))
        return

    rules_df = pd.DataFrame(rules_list) if rules_list else pd.DataFrame()
    log_df = pd.DataFrame(log_list) if log_list else pd.DataFrame()
    savings_df = pd.DataFrame(savings_list) if savings_list else pd.DataFrame()

    tab1, tab2, tab3 = st.tabs([t("tab_rules"), t("tab_detection_log"), t("tab_custom_rules")])

    with tab1:
        if rules_df.empty:
            st.info(t("no_optimization_rules"))
        else:
            _render_rules(rules_df)

    with tab2:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric(t("findings"), apply_stats["total"])
        with col2:
            st.metric(t("applied"), apply_stats["applied"],
                      delta=f"{apply_stats['apply_pct']}%" if apply_stats["total"] > 0 else None)
        with col3:
            st.metric(t("pending_savings"), f"¥{apply_stats['pending_savings']:.4f}")
        with col4:
            st.metric(t("realized_savings"), f"¥{apply_stats['applied_savings']:.4f}")

        if not log_df.empty:
            _render_actions(log_df, apply_stats)
            _render_log_table(log_df)
            csv_download_button(log_df, "optimization_log.csv", t("download_csv"))
            if not savings_df.empty:
                st.plotly_chart(savings_by_type_bar(savings_df), width="stretch")
                total_savings = savings_df["total_savings"].sum()
                st.metric(t("potential_savings"), f"¥{total_savings:.6f}")
        else:
            st.info(t("no_patterns_detected"))

    with tab3:
        _render_custom_rules()


def _render_actions(log_df, apply_stats):
    unapplied = log_df[log_df["was_applied"] == False]  # noqa: E712
    if unapplied.empty:
        st.success(t("all_findings_applied"))
        return

    col1, col2 = st.columns(2)
    with col1:
        if st.button(t("dry_run_preview"), help=t("dry_run_help")):
            try:
                result = auto_apply(dry_run=True)
            except APIError:
                st.error(t("optimizations_load_failed"))
                return
            st.info(t("dry_run_result",
                      candidates=result['candidates_count'],
                      savings=f"{result['potential_savings_rmb']:.4f}"))

    with col2:
        if st.button(t("apply_all_high_confidence"), help=t("apply_all_help")):
            with st.spinner(t("auto_applying")):
                try:
                    result = auto_apply()
                except APIError:
                    st.error(t("optimizations_load_failed"))
                    return
            st.toast(t("applied_result",
                       applied=result['applied_count'],
                       candidates=result['candidates_count'],
                       savings=f"{result['total_savings_applied']:.4f}"))
            st.rerun()

    col1, col2 = st.columns([3, 1])
    with col1:
        selected_id = st.selectbox(
            t("select_finding"),
            unapplied["id"].tolist(),
            format_func=lambda x: f"#{x} — {unapplied[unapplied['id'] == x]['pattern'].values[0][:40]}...",
            key="apply_select",
        )
    with col2:
        if st.button(t("apply"), key="apply_single"):
            try:
                mark_optimization_applied(int(selected_id))
            except APIError:
                st.warning(t("apply_failed"))
                return
            st.toast(t("finding_applied", id=selected_id))
            st.rerun()


def _render_log_table(log_df):
    st.subheader(t("detected_patterns"))

    try:
        candidates = get_auto_apply_candidates(threshold=0.0)
    except APIError:
        candidates = []
    conf_map = {c["log_id"]: c["confidence"] for c in candidates}

    display_log = log_df.copy()
    display_log["confidence"] = display_log["id"].apply(lambda x: conf_map.get(x))
    display_log["savings_rmb"] = display_log["savings_rmb"].apply(lambda x: f"{x:.6f}")
    display_log["was_applied"] = display_log["was_applied"].apply(
        lambda x: "✅" if x else "❌"
    )
    st.dataframe(
        display_log, width="stretch", hide_index=True,
        column_config={
            "id": t("col_id"),
            "rule_name": t("col_rule"),
            "severity": t("col_severity_opt"),
            "session_id": t("col_session_opt"),
            "pattern": t("col_pattern"),
            "affected_tokens": t("col_affected_tokens"),
            "savings_rmb": t("col_potential_savings"),
            "was_applied": t("col_applied"),
            "confidence": st.column_config.NumberColumn(t("col_confidence"), format="%.2f"),
            "created_at": t("col_detected_at"),
        },
    )


def _render_rules(df):
    for _, rule in df.iterrows():
        rid = rule["id"]
        severity = rule["severity"]
        color = SEVERITY_COLORS.get(severity, "grey")
        enabled = bool(rule["enabled"])

        with st.container():
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1:
                st.markdown(f"**{rule['name']}**")
                st.caption(rule["suggestion"])
            with col2:
                st.markdown(f":{color}[{severity.upper()}]")
            with col3:
                new_state = st.toggle(
                    t("enabled_checkbox"), value=enabled, key=f"rule_{rid}",
                    help=t("disable_rule_help"),
                )
                if new_state != enabled:
                    try:
                        toggle_rule(rid, new_state)
                    except APIError:
                        st.error(t("optimizations_load_failed"))
                        return
                    st.rerun()
            st.caption(t("last_triggered",
                        rule_type=rule['type'],
                        threshold=rule['threshold'],
                        last=rule['last_triggered'] or t("never")))
            st.divider()


def _render_custom_rules():
    if "editing_rule_id" not in st.session_state:
        st.session_state.editing_rule_id = None
    if "custom_rule_form_data" not in st.session_state:
        st.session_state.custom_rule_form_data = {}

    # ── Rule Templates ──────────────────────────────────────────────────
    with st.expander(t("quick_start_templates"), expanded=False):
        st.caption(t("click_template"))
        cols = st.columns(len(_RULE_TEMPLATES))
        for i, tpl in enumerate(_RULE_TEMPLATES):
            with cols[i]:
                name_key, desc_key = _TEMPLATE_I18N.get(i, (tpl["name"], tpl["description"]))
                st.markdown(f"**{t(name_key)}**")  # type: ignore[arg-type]
                st.caption(t(desc_key))  # type: ignore[arg-type]
                if st.button(t("use_template"), key=f"tpl_{i}"):
                    st.session_state.custom_rule_form_data = dict(tpl)
                    st.session_state.editing_rule_id = None
                    st.rerun()

    st.divider()

    # ── Form ────────────────────────────────────────────────────────────
    form_data = st.session_state.custom_rule_form_data
    is_editing = st.session_state.editing_rule_id is not None
    form_label = t("edit_rule") if is_editing else t("create_custom_rule")

    with st.expander(form_label, expanded=bool(form_data) or is_editing):
        with st.form("custom_rule_form"):
            rule_name = st.text_input(
                t("rule_name"), value=form_data.get("name", ""),
                placeholder=t("rule_name_placeholder"),
                help=t("rule_name_help"),
            )
            col1, col2 = st.columns(2)
            with col1:
                rule_type = st.selectbox(
                    t("rule_type"),
                    ["custom_sql", "prompt_length", "tool_overuse", "usage_pattern"],
                    index=["custom_sql", "prompt_length", "tool_overuse", "usage_pattern"].index(
                        form_data.get("rule_type", "custom_sql")
                    ) if form_data.get("rule_type") else 0,
                )
                threshold = st.number_input(
                    t("threshold_field"), value=float(form_data.get("threshold", 0.0)),
                    min_value=0.0, step=1.0,
                    help=t("threshold_help"),
                )
            with col2:
                severity = st.selectbox(
                    t("severity"), ["low", "medium", "high"],
                    index=["low", "medium", "high"].index(
                        form_data.get("severity", "medium")
                    ) if form_data.get("severity") else 1,
                )
            condition_sql = st.text_area(
                t("condition_sql"),
                value=form_data.get("condition_sql", ""),
                height=80,
                help=t("condition_sql_help"),
                placeholder=t("condition_sql_placeholder"),
            )
            suggestion = st.text_area(
                t("suggestion"),
                value=form_data.get("suggestion", ""),
                height=60,
                help=t("suggestion_help"),
                placeholder=t("suggestion_placeholder"),
            )

            col1, col2, col3 = st.columns(3)
            with col1:
                submit_label = t("update_rule") if is_editing else t("save_rule")
                submitted = st.form_submit_button(submit_label, type="primary")
            with col2:
                test_clicked = st.form_submit_button(t("test_rule"))
            with col3:
                if is_editing:
                    cancel_clicked = st.form_submit_button(t("cancel_edit"))
                else:
                    cancel_clicked = False

        if cancel_clicked:
            st.session_state.editing_rule_id = None
            st.session_state.custom_rule_form_data = {}
            st.rerun()

        if test_clicked:
            if not condition_sql.strip():
                st.error(t("enter_condition_sql"))
            else:
                from src.analysis.rule_engine import validate_rule_sql
                valid, error = validate_rule_sql(condition_sql)
                if not valid:
                    st.error(t("sql_validation_failed", error=error))
                else:
                    with st.spinner(t("testing_rule")):
                        try:
                            result = api_test_rule({
                                "condition_sql": condition_sql,
                                "threshold": threshold,
                                "suggestion": suggestion,
                                "rule_name": rule_name or "_test_",
                                "severity": severity,
                            })
                        except APIError:
                            st.error(t("optimizations_load_failed"))
                            return
                    if result["valid"]:
                        n = result["total_violations"]
                        if n == 0:
                            st.info(t("no_violations"))
                        else:
                            st.success(t("violations_found", n=n, m=min(n, 5)))
                            for f in result["findings"][:5]:
                                st.json(f)
                    else:
                        st.error(t("rule_test_failed", error=result['error']))

        if submitted:
            if not rule_name.strip() or not condition_sql.strip() or not suggestion.strip():
                st.error(t("required_fields"))
            else:
                from src.analysis.rule_engine import validate_rule_sql
                valid, error = validate_rule_sql(condition_sql)
                if not valid:
                    st.error(t("sql_validation_failed", error=error))
                elif severity not in ("low", "medium", "high"):
                    st.error(t("severity_invalid"))
                else:
                    try:
                        if is_editing:
                            rid = st.session_state.editing_rule_id
                            update_rule(
                                rid, rule_name=rule_name, rule_type=rule_type,
                                condition_sql=condition_sql, threshold=threshold,
                                suggestion=suggestion, severity=severity,
                            )
                            st.toast(t("rule_updated", rule_name=rule_name))
                            st.session_state.editing_rule_id = None
                            st.session_state.custom_rule_form_data = {}
                            st.rerun()
                        else:
                            name_check = check_rule_name(rule_name)
                            if name_check.get("exists"):
                                st.error(t("rule_exists", rule_name=rule_name))
                            else:
                                create_rule(
                                    rule_name=rule_name, rule_type=rule_type,
                                    condition_sql=condition_sql, threshold=threshold,
                                    suggestion=suggestion, severity=severity,
                                )
                                st.toast(t("rule_created", rule_name=rule_name))
                                st.session_state.custom_rule_form_data = {}
                                st.rerun()
                    except APIError as e:
                        st.error(str(e))

    st.divider()

    # ── Custom Rules List ───────────────────────────────────────────────
    try:
        custom_rules = get_custom_rules()
    except APIError:
        st.error(t("optimizations_load_failed"))
        return

    if not custom_rules:
        st.info(t("no_custom_rules"))
        return

    st.subheader(t("your_custom_rules"))
    for r in custom_rules:
        rid = r["id"]
        severity = r["severity"]
        color = SEVERITY_COLORS.get(severity, "grey")

        with st.container():
            col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
            with col1:
                st.markdown(f"**{r['rule_name']}** :{color}[{severity.upper()}]")
                st.caption(r["suggestion"])
                st.caption(t("rule_info_line", rule_type=r['rule_type'], threshold=r['threshold']))
            with col2:
                new_state = st.toggle(
                    t("on"), value=bool(r["enabled"]), key=f"cust_{rid}",
                )
                if new_state != bool(r["enabled"]):
                    try:
                        toggle_rule(rid, new_state)
                    except APIError:
                        st.error(t("optimizations_load_failed"))
                        return
                    st.rerun()
            with col3:
                if st.button(t("edit"), key=f"edit_{rid}"):
                    st.session_state.editing_rule_id = rid
                    st.session_state.custom_rule_form_data = {
                        "name": r["rule_name"],
                        "rule_type": r["rule_type"],
                        "condition_sql": r["condition_sql"],
                        "threshold": r["threshold"],
                        "suggestion": r["suggestion"],
                        "severity": r["severity"],
                    }
                    st.rerun()
            with col4:
                if st.button(t("delete"), key=f"del_{rid}"):
                    try:
                        delete_rule(rid)
                    except APIError:
                        st.error(t("optimizations_load_failed"))
                        return
                    st.toast(t("rule_deleted"))
                    st.rerun()
            st.divider()
