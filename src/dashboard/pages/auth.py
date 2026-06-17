"""认证页面 — 登录、注册、Token 管理。"""

import streamlit as st

from src.dashboard.api_client import (
    APIError,
    get_me,
    is_logged_in,
    login,
    logout,
    refresh_token,
    register,
)
from src.utils.i18n import t


def _render_login_form():
    """Apple-style login form."""
    with st.form("login_form", clear_on_submit=True):
        st.text_input(
            t("auth_email_or_username"),
            key="login_email",
            placeholder=t("auth_email_placeholder"),
        )
        st.text_input(
            t("auth_password"),
            type="password",
            key="login_password",
            placeholder=t("auth_password_placeholder"),
        )
        submitted = st.form_submit_button(
            t("auth_sign_in"), type="primary", use_container_width=True,
        )

    if submitted:
        email = st.session_state.get("login_email", "").strip()
        password = st.session_state.get("login_password", "")
        if not email or not password:
            st.error(t("auth_fill_all_fields"))
            return
        try:
            result = login(email, password)
            st.success(t("auth_welcome_back", seconds=result["expires_in"]))
            st.rerun()
        except APIError as exc:
            detail = exc.detail
            if isinstance(detail, dict):
                detail = detail.get("detail", str(detail))
            st.error(t("auth_login_failed", detail=detail))


def _render_register_form():
    """Apple-style registration form in an expander."""
    with st.expander(t("auth_create_new_account"), expanded=False):
        with st.form("register_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                email = st.text_input(
                    t("auth_email"),
                    key="reg_email",
                    placeholder=t("auth_email_placeholder"),
                )
            with col2:
                username = st.text_input(
                    t("auth_username"),
                    key="reg_username",
                    placeholder=t("auth_username_placeholder"),
                )
            pw1 = st.text_input(
                t("auth_password"),
                type="password",
                key="reg_pw1",
                placeholder=t("auth_password_requirement"),
            )
            pw2 = st.text_input(
                t("auth_confirm_password"),
                type="password",
                key="reg_pw2",
                placeholder=t("auth_confirm_password_placeholder"),
            )
            submitted = st.form_submit_button(
                t("auth_create_account"), type="primary", use_container_width=True,
            )

        if submitted:
            if not all([email, username, pw1, pw2]):
                st.error(t("auth_fill_all_fields"))
                return
            if pw1 != pw2:
                st.error(t("auth_passwords_mismatch"))
                return
            try:
                user = register(email, username, pw1, pw2)
                st.success(
                    t("auth_account_created", username=user["username"])
                )
            except APIError as exc:
                detail = exc.detail
                if isinstance(detail, dict):
                    detail = detail.get("detail", str(detail))
                st.error(t("auth_registration_failed", detail=detail))


def _render_user_info():
    """Show current user info and token management."""
    try:
        user = get_me()
    except APIError:
        st.warning(t("auth_session_expired"))
        logout()
        st.rerun()

    # User card
    role_text = (
        t("auth_role_superuser")
        if user.get("is_superuser")
        else t("auth_role_member")
    )
    st.markdown(
        f"""<div class="metric-card">
        <p class="metric-label">{t("auth_signed_in_as")}</p>
        <h2 class="metric-value" style="font-size:22px;">{user['username']}</h2>
        <p style="color:#7a7a7a;margin:4px 0 0 0;font-size:13px;">{user['email']}</p>
        <p style="color:#7a7a7a;margin:2px 0 0 0;font-size:12px;">
            {role_text} · ID {user['id']}
        </p>
    </div>""",
        unsafe_allow_html=True,
    )

    # Token display
    with st.expander(t("auth_access_token"), expanded=False):
        token = st.session_state.get("access_token", "")
        st.code(token[:80] + "…" if len(token) > 80 else token, language="text")
        st.caption(
            t(
                "auth_expires_in",
                seconds=st.session_state.get("token_expires_in", "?"),
            )
        )

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        if st.button(t("auth_refresh_token"), use_container_width=True):
            try:
                result = refresh_token()
                st.success(t("auth_token_refreshed", seconds=result["expires_in"]))
                st.rerun()
            except APIError as exc:
                st.error(t("auth_refresh_failed", detail=exc.detail))

    with col2:
        if st.button(t("auth_sign_out"), type="primary", use_container_width=True):
            logout()
            st.rerun()


def show():
    """Entry point for the Auth page."""
    st.header(t("auth_title"))

    if is_logged_in():
        _render_user_info()
    else:
        st.caption(t("auth_login_prompt"))
        _render_login_form()
        st.divider()
        _render_register_form()
