"""组织页面 — 组织 CRUD、成员、邀请和项目。"""

import streamlit as st

from src.dashboard.api_client import (
    APIError,
    accept_invitation,
    add_member,
    create_invitation,
    create_org_project,
    create_organization,
    delete_org_project,
    delete_organization,
    get_organization,
    is_logged_in,
    leave_organization,
    list_invitations,
    list_members,
    list_org_projects,
    list_organizations,
    pending_invitations,
    remove_member,
    revoke_invitation,
    update_member_role,
    update_organization,
)
from src.dashboard.components.constants import ROLE_COLORS, html_badge
from src.dashboard.components.metrics import render_metric_row
from src.utils.i18n import t


def _role_badge(role: str) -> str:
    """Render a coloured badge for a role identifier (admin/manager/viewer).

    Role values are internal codes — they are not translated.
    """
    return html_badge(role.upper(), ROLE_COLORS.get(role, "#6b7280"))


def _status_badge(active: bool) -> str:
    if active:
        return f'<span style="color:#22c55e;font-weight:600;">{t("org_status_active")}</span>'
    return f'<span style="color:#9ca3af;font-weight:600;">{t("org_status_inactive")}</span>'


# ── Create Org Form ────────────────────────────────────────────────────────


def _render_create_org():
    with st.expander(t("org_create_expander"), expanded=False), st.form("create_org_form"):
        name = st.text_input(t("org_full_name_label"), placeholder=t("org_name_placeholder"))
        slug = st.text_input(t("org_slug_label"), placeholder=t("org_slug_placeholder"))
        description = st.text_area(t("org_description_label"), placeholder=t("org_description_placeholder"))
        submitted = st.form_submit_button(t("org_create_btn"), use_container_width=True)
        if submitted and name:
            try:
                org = create_organization(name=name, slug=slug, description=description)
                st.success(t("org_created", name=org.get("name")))
                st.rerun()
            except APIError as exc:
                st.error(t("org_operation_failed", error=exc.detail))


# ── Members Tab ────────────────────────────────────────────────────────────


def _render_members_tab(org_id: int):
    try:
        members = list_members(org_id)
    except APIError as exc:
        st.error(t("org_members_load_failed", error=exc.detail))
        return

    st.caption(t("org_member_count", count=len(members)))

    for m in members:
        cols = st.columns([2, 2, 1, 1])
        with cols[0]:
            st.markdown(f"**{m.get('username') or m.get('email', '?')}**")
            st.caption(m.get("email", ""))
        with cols[1]:
            st.markdown(_role_badge(m.get("role", "viewer")), unsafe_allow_html=True)
            st.caption(t("org_joined_date", date=str(m.get("joined_at", ""))[:10]))
        with cols[2]:
            role_options = ["viewer", "manager", "admin"]
            current_role = m.get("role", "viewer")
            role_index = role_options.index(current_role) if current_role in role_options else 0
            new_role = st.selectbox(
                t("org_role_label"), role_options, key=f"role_{m['id']}",
                index=role_index,
                label_visibility="collapsed",
            )
        with cols[3]:
            c1, c2 = st.columns(2)
            with c1:
                if st.button(t("org_update_btn"), key=f"upd_{m['id']}"):
                    try:
                        update_member_role(org_id, m["id"], new_role)
                        st.rerun()
                    except APIError as exc:
                        st.error(t("org_operation_failed", error=exc.detail))
            with c2:
                if st.button(t("org_remove_btn"), key=f"rm_{m['id']}"):
                    try:
                        remove_member(org_id, m["id"])
                        st.rerun()
                    except APIError as exc:
                        st.error(t("org_operation_failed", error=exc.detail))
        st.divider()

    st.subheader(t("org_add_member_header"))
    with st.form(f"add_member_{org_id}"):
        user_id = st.number_input(t("org_user_id_label"), min_value=1, step=1)
        role = st.selectbox(t("org_role_label"), ["viewer", "manager", "admin"], key=f"add_role_{org_id}")
        if st.form_submit_button(t("org_add_member_btn"), use_container_width=True):
            try:
                add_member(org_id, user_id, role)
                st.success(t("org_member_added"))
                st.rerun()
            except APIError as exc:
                st.error(t("org_operation_failed", error=exc.detail))


# ── Invitations Tab ────────────────────────────────────────────────────────


def _render_invitations_tab(org_id: int):
    try:
        invitations = list_invitations(org_id)
    except APIError as exc:
        st.error(t("org_invites_load_failed", error=exc.detail))
        return

    st.caption(t("org_invitation_count", count=len(invitations)))

    for inv in invitations:
        cols = st.columns([2, 1, 1, 1])
        with cols[0]:
            st.markdown(f"**{inv.get('email', '?')}**")
            st.caption(t("org_invitation_info",
                          role=inv.get("role", "viewer"),
                          status=inv.get("status", "?")))
        with cols[1]:
            st.caption(t("org_invitation_expires", date=str(inv.get("expires_at", ""))[:10]))
        with cols[2]:
            if inv.get("token"):
                st.code(inv["token"], language=None)
        with cols[3]:
            if st.button(t("org_revoke_btn"), key=f"revoke_{inv['id']}"):
                try:
                    revoke_invitation(org_id, inv["id"])
                    st.rerun()
                except APIError as exc:
                    st.error(t("org_operation_failed", error=exc.detail))
        st.divider()

    st.subheader(t("org_invite_member_header"))
    with st.form(f"invite_{org_id}"):
        email = st.text_input(t("org_email_label"), placeholder=t("org_email_placeholder"))
        role = st.selectbox(t("org_role_label"), ["viewer", "manager", "admin"], key=f"inv_role_{org_id}")
        if st.form_submit_button(t("org_send_invitation_btn"), use_container_width=True):
            try:
                result = create_invitation(org_id, email, role)
                token = result.get("token", "")
                st.success(t("org_invitation_created"))
                if token:
                    st.info(t("org_share_token_prefix") + f" **{token}**")
                st.rerun()
            except APIError as exc:
                st.error(t("org_operation_failed", error=exc.detail))


# ── Projects Tab ───────────────────────────────────────────────────────────


def _render_projects_tab(org_id: int):
    try:
        projects = list_org_projects(org_id)
    except APIError as exc:
        st.error(t("org_projects_load_failed", error=exc.detail))
        return

    st.caption(t("org_project_count", count=len(projects)))

    for p in projects:
        with st.container(border=True):
            cols = st.columns([2, 1, 1, 1])
            with cols[0]:
                st.markdown(f"**{p.get('name', '?')}**")
                st.caption(t("org_project_info", slug=p.get("slug", ""), path=p.get("path", "")))
                st.markdown(_status_badge(p.get("is_active", True)), unsafe_allow_html=True)
            with cols[1]:
                st.metric(t("col_sessions"), p.get("total_sessions", 0))
            with cols[2]:
                st.metric(t("cost_rmb"), f"\u00a5{p.get('total_cost_rmb', 0):.4f}")
            with cols[3]:
                if st.button(t("delete"), key=f"del_proj_{p['id']}"):
                    try:
                        delete_org_project(org_id, p["id"])
                        st.rerun()
                    except APIError as exc:
                        st.error(t("org_operation_failed", error=exc.detail))

    st.subheader(t("org_create_project_header"))
    with st.form(f"create_project_{org_id}"):
        name = st.text_input(t("org_project_name_label"), placeholder=t("org_project_name_placeholder"))
        slug = st.text_input(t("org_slug_label"), placeholder=t("org_project_slug_placeholder"))
        description = st.text_area(t("org_description_label"))
        path = st.text_input(t("org_path_label"), placeholder=t("org_path_placeholder"))
        if st.form_submit_button(t("org_create_project_btn"), use_container_width=True):
            try:
                create_org_project(org_id, name=name, slug=slug, description=description, path=path)
                st.success(t("org_project_created", name=name))
                st.rerun()
            except APIError as exc:
                st.error(t("org_operation_failed", error=exc.detail))


# ── Org Detail View ────────────────────────────────────────────────────────


def _render_org_detail(org_id: int):
    try:
        org = get_organization(org_id)
    except APIError as exc:
        st.error(t("org_load_failed", error=exc.detail))
        return

    st.header(org.get("name", t("org_fallback_name", id=org_id)))
    st.caption(org.get("description", ""))
    st.markdown(
        t("org_detail_slug_prefix") + f"`{org.get('slug', '')}` | "
        + _status_badge(org.get("is_active", True)),
        unsafe_allow_html=True,
    )

    render_metric_row([
        {"label": t("org_metric_members"), "value": org.get("member_count", 0)},
        {"label": t("org_metric_projects"), "value": org.get("project_count", 0)},
        {"label": t("org_metric_your_role"), "value": (org.get("role") or "?").title()},
        {"label": t("org_metric_created"), "value": str(org.get("created_at", ""))[:10]},
    ])

    st.divider()

    tab1, tab2, tab3, tab4 = st.tabs([
        t("org_tab_members"),
        t("org_tab_invitations"),
        t("org_tab_projects"),
        t("org_tab_settings"),
    ])

    with tab1:
        _render_members_tab(org_id)
    with tab2:
        _render_invitations_tab(org_id)
    with tab3:
        _render_projects_tab(org_id)
    with tab4, st.form(f"edit_org_{org_id}"):
        new_name = st.text_input(t("org_name_label"), value=org.get("name", ""))
        new_desc = st.text_area(t("org_description_label"), value=org.get("description", ""))
        new_active = st.checkbox(t("org_active_label"), value=org.get("is_active", True))
        c1, c2 = st.columns(2)
        with c1:
            if st.form_submit_button(t("org_save_changes_btn"), use_container_width=True):
                try:
                    update_organization(
                        org_id, name=new_name,
                        description=new_desc, is_active=new_active,
                    )
                    st.success(t("org_updated"))
                    st.rerun()
                except APIError as exc:
                    st.error(t("org_operation_failed", error=exc.detail))
        with c2:
            if st.form_submit_button(t("org_leave_btn"), use_container_width=True, type="secondary"):
                try:
                    leave_organization(org_id)
                    st.success(t("org_left"))
                    st.rerun()
                except APIError as exc:
                    st.error(t("org_operation_failed", error=exc.detail))

    if st.button(t("org_delete_btn"), type="primary", key=f"delete_org_{org_id}"):
        try:
            delete_organization(org_id)
            st.success(t("org_deleted"))
            st.rerun()
        except APIError as exc:
            st.error(t("org_operation_failed", error=exc.detail))


# ── Pending Invitations ────────────────────────────────────────────────────


def _render_pending_invitations():
    try:
        pending = pending_invitations()
    except APIError:
        return

    if not pending:
        return

    st.subheader(t("org_pending_invitations"))
    for inv in pending:
        with st.container(border=True):
            cols = st.columns([2, 1, 1])
            with cols[0]:
                st.markdown(f"**{inv.get('org_name', t('org_fallback_org_name'))}**")
                st.caption(t("org_invitation_from",
                              email=inv.get("invited_by_email", "?"),
                              role=inv.get("role", "viewer")))
            with cols[1]:
                st.caption(t("org_invitation_expires", date=str(inv.get("expires_at", ""))[:10]))
            with cols[2]:
                if st.button(t("org_accept_btn"), key=f"accept_{inv['id']}"):
                    try:
                        accept_invitation(inv["token"])
                        st.success(t("org_joined"))
                        st.rerun()
                    except APIError as exc:
                        st.error(t("org_operation_failed", error=exc.detail))


# ── Main Entry ─────────────────────────────────────────────────────────────


def show():
    st.header(t("nav_organizations"))
    st.caption(t("org_page_subtitle"))

    if not is_logged_in():
        st.warning(t("org_login_required"))
        return

    _render_pending_invitations()

    try:
        orgs = list_organizations()
    except APIError as exc:
        st.error(t("org_list_load_failed", error=exc.detail))
        return

    if not orgs:
        st.info(t("org_no_membership"))
        _render_create_org()
        return

    # Org selector
    org_names = {o.get("name", f"#{o['id']}"): o["id"] for o in orgs}
    selected = st.selectbox(t("org_select_label"), options=list(org_names.keys()))

    if selected:
        st.divider()
        _render_org_detail(org_names[selected])

    st.divider()
    _render_create_org()
