"""设置页面 — 查看配置、版本历史、重载和回滚。"""

import json

import streamlit as st

from src.dashboard.api_client import (
    APIError,
    get_config_section,
    get_full_config,
    get_settings_history,
    reload_config,
    rollback_settings,
    save_settings_version,
)
from src.utils.i18n import t


def _render_config_viewer(config: dict):
    """Pretty-print config as syntax-highlighted JSON."""
    formatted = json.dumps(config, indent=2, ensure_ascii=False, default=str)
    st.code(formatted, language="json", line_numbers=True)


def _render_full_config():
    try:
        cfg = get_full_config()
    except APIError as exc:
        st.error(t("settings_load_failed", error=exc.detail))
        return

    st.subheader(t("settings_full_config_header"))

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(t("settings_env_metric"), cfg.get("env", "?"))
    with col2:
        st.metric(t("settings_config_hash_metric"), (cfg.get("config_hash", ""))[:12])
    with col3:
        st.metric(t("settings_loaded_at_metric"), str(cfg.get("loaded_at", ""))[:19])

    with st.expander(t("settings_view_full_config"), expanded=False):
        _render_config_viewer(cfg.get("config", {}))


def _render_section_explorer():
    st.subheader(t("settings_section_explorer"))
    sections = [
        "app", "database", "monitoring", "dashboard",
        "llm", "pricing", "slack", "email", "agent",
    ]
    selected = st.selectbox(t("settings_select_section"), sections)

    if selected:
        try:
            data = get_config_section(selected)
        except APIError as exc:
            st.error(t("settings_operation_failed", error=exc.detail))
            return

        st.caption(t("settings_section_info",
                      section=data.get("section", selected),
                      hash=data.get("hash", "?")))
        _render_config_viewer(data.get("data", {}))


def _render_version_history():
    st.subheader(t("settings_version_history_header"))

    try:
        history = get_settings_history()
    except APIError as exc:
        st.error(t("settings_history_load_failed", error=exc.detail))
        return

    versions = history.get("versions", [])
    if not versions:
        st.info(t("settings_no_history"))
        return

    st.caption(t("settings_version_count", count=len(versions)))

    for v in versions:
        with st.container(border=True):
            cols = st.columns([1, 2, 1, 1])
            with cols[0]:
                st.markdown(f"**v{v['id']}**")
                st.caption(t("settings_version_hash", hash=v.get("config_hash", "")[:12]))
            with cols[1]:
                st.caption(t("settings_version_created", date=str(v.get("created_at", ""))[:19]))
                st.caption(t("settings_version_by",
                              user=v.get("created_by", "?"),
                              comment=v.get("comment", "")))
            with cols[2]:
                st.caption(t("settings_version_env", env=v.get("env", "?")))
            with cols[3]:
                if st.button(t("settings_rollback_btn"), key=f"rollback_{v['id']}"):
                    st.session_state[f"confirm_rollback_{v['id']}"] = True

        if st.session_state.get(f"confirm_rollback_{v['id']}"):
            st.warning(t("settings_rollback_confirm_msg", id=v["id"]))
            c1, c2 = st.columns(2)
            with c1:
                if st.button(t("settings_confirm_btn"), key=f"confirm_btn_{v['id']}"):
                    try:
                        result = rollback_settings(v["id"], confirm=True)
                        if result.get("success"):
                            st.success(result.get("message") or t("settings_rollback_success"))
                        else:
                            st.error(result.get("message") or t("settings_rollback_failed"))
                        st.session_state[f"confirm_rollback_{v['id']}"] = False
                        st.rerun()
                    except APIError as exc:
                        st.error(t("settings_operation_failed", error=exc.detail))
            with c2:
                if st.button(t("cancel"), key=f"cancel_btn_{v['id']}"):
                    st.session_state[f"confirm_rollback_{v['id']}"] = False
                    st.rerun()


def _render_actions():
    st.subheader(t("settings_actions_header"))

    col1, col2, col3 = st.columns(3)

    with col1, st.container(border=True):
        st.markdown(f"**{t('settings_reload_config_title')}**")
        st.caption(t("settings_reload_config_desc"))
        if st.button(t("settings_reload_btn"), use_container_width=True):
            try:
                result = reload_config()
                if result.get("changes_detected"):
                    st.success(t("settings_reloaded", sections=result.get("sections_changed", [])))
                else:
                    st.info(t("settings_no_changes"))
            except APIError as exc:
                st.error(t("settings_operation_failed", error=exc.detail))

    with col2, st.container(border=True):
        st.markdown(f"**{t('settings_save_version_title')}**")
        st.caption(t("settings_save_version_desc"))
        comment = st.text_input(
            t("settings_comment_label"),
            placeholder=t("settings_comment_placeholder"),
            key="save_comment",
        )
        if st.button(t("settings_save_version_btn"), use_container_width=True):
            try:
                result = save_settings_version(comment=comment)
                st.success(t("settings_version_saved", id=result.get("version_id")))
            except APIError as exc:
                st.error(t("settings_operation_failed", error=exc.detail))

    with col3, st.container(border=True):
        st.markdown(f"**{t('settings_config_info_title')}**")
        st.caption(t("settings_config_info_desc"))


def show():
    st.header(t("settings_page_title"))
    st.caption(t("settings_page_subtitle"))

    _render_full_config()
    st.divider()
    _render_section_explorer()
    st.divider()
    _render_version_history()
    st.divider()
    _render_actions()
