"""集成测试: 权限隔离 — 角色访问控制 / 跨组织隔离 / superuser 绕过。"""

from __future__ import annotations

import contextlib
import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def perm_keys_dir() -> str:
    path = os.path.join(tempfile.gettempdir(), "test_perm_keys")
    os.makedirs(path, exist_ok=True)
    return path


@pytest.fixture
def client(perm_keys_dir: str):
    """创建带临时数据库的 TestClient。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = perm_keys_dir

    from src.core.database import reset_db
    reset_db()

    from src.data.engine import get_session
    session = get_session()
    try:
        from src.data.base import Base
        from src.data.models import (
            InvitationModel,
            OrganizationMemberModel,
            OrganizationModel,
            ProjectModel,
            RefreshTokenModel,
            TokenBlacklistModel,
            UserModel,
        )
        Base.metadata.create_all(
            session.get_bind(),
            tables=[
                UserModel.__table__,
                RefreshTokenModel.__table__,
                TokenBlacklistModel.__table__,
                OrganizationModel.__table__,
                OrganizationMemberModel.__table__,
                ProjectModel.__table__,
                InvitationModel.__table__,
            ],
        )
    finally:
        session.close()

    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        from src.core.rate_limiter import get_rate_limiter
        get_rate_limiter().clear()
        yield tc

    # 清理
    from src.core.database import reset_db
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    from src.data.engine import reset_engine
    reset_db()
    with contextlib.suppress(Exception):
        reset_engine()
    with contextlib.suppress(OSError):
        os.unlink(db_path)


def _register_and_login(client: TestClient, email: str, username: str, password: str = "MyPass123") -> dict:
    client.post("/api/v1/auth/register", json={
        "email": email, "username": username,
        "password": password, "password_confirm": password,
    })
    resp = client.post("/api/v1/auth/login", json={
        "email": email, "password": password,
    })
    return resp.json()


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ═══════════════════════════════════════════════════════════════════════════════
# 角色访问控制
# ═══════════════════════════════════════════════════════════════════════════════


class TestRoleBasedAccess:
    """基于角色的访问控制测试。"""

    def test_viewer_cannot_update_org(self, client: TestClient) -> None:
        # admin 创建组织
        admin = _register_and_login(client, "admin_rbac@example.com", "admin_rbac")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "RBAC Org", "slug": "rbac-org",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        # viewer 加入
        viewer = _register_and_login(client, "viewer_rbac@example.com", "viewer_rbac")
        viewer_me = client.get("/api/v1/auth/me",
                               headers=_auth_header(viewer["access_token"]))
        viewer_id = viewer_me.json()["id"]

        client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": viewer_id, "role": "viewer",
        }, headers=_auth_header(admin["access_token"]))

        # viewer 切换到该组织
        switch_resp = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(viewer["access_token"]))
        viewer_token = switch_resp.json()["access_token"]

        # viewer 尝试更新组织 → 403
        resp = client.patch(f"/api/v1/organizations/{org_id}", json={
            "name": "Hacked Name",
        }, headers=_auth_header(viewer_token))
        assert resp.status_code == 403

    def test_viewer_cannot_create_project(self, client: TestClient) -> None:
        admin = _register_and_login(client, "admin_rbac2@example.com", "admin_rbac2")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "RBAC Org 2", "slug": "rbac-org-2",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        viewer = _register_and_login(client, "viewer_rbac2@example.com", "viewer_rbac2")
        viewer_me = client.get("/api/v1/auth/me",
                               headers=_auth_header(viewer["access_token"]))
        viewer_id = viewer_me.json()["id"]

        client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": viewer_id, "role": "viewer",
        }, headers=_auth_header(admin["access_token"]))

        switch_resp = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(viewer["access_token"]))
        viewer_token = switch_resp.json()["access_token"]

        resp = client.post(f"/api/v1/organizations/{org_id}/projects", json={
            "name": "Viewer Project", "slug": "viewer-proj",
        }, headers=_auth_header(viewer_token))
        assert resp.status_code == 403

    def test_manager_can_manage_projects(self, client: TestClient) -> None:
        admin = _register_and_login(client, "admin_rbac3@example.com", "admin_rbac3")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "RBAC Org 3", "slug": "rbac-org-3",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        manager = _register_and_login(client, "mgr_rbac@example.com", "mgr_rbac")
        mgr_me = client.get("/api/v1/auth/me",
                            headers=_auth_header(manager["access_token"]))
        mgr_id = mgr_me.json()["id"]

        client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": mgr_id, "role": "manager",
        }, headers=_auth_header(admin["access_token"]))

        switch_resp = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(manager["access_token"]))
        mgr_token = switch_resp.json()["access_token"]

        # manager 可以创建项目
        resp = client.post(f"/api/v1/organizations/{org_id}/projects", json={
            "name": "Manager Project", "slug": "mgr-proj",
        }, headers=_auth_header(mgr_token))
        assert resp.status_code == 201

        # manager 可以创建邀请
        resp = client.post(f"/api/v1/organizations/{org_id}/invitations", json={
            "email": "invite@example.com", "role": "viewer",
        }, headers=_auth_header(mgr_token))
        assert resp.status_code == 201

    def test_manager_cannot_change_roles(self, client: TestClient) -> None:
        admin = _register_and_login(client, "admin_rbac4@example.com", "admin_rbac4")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "RBAC Org 4", "slug": "rbac-org-4",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        manager = _register_and_login(client, "mgr_rbac4@example.com", "mgr_rbac4")
        mgr_me = client.get("/api/v1/auth/me",
                            headers=_auth_header(manager["access_token"]))
        mgr_id = mgr_me.json()["id"]

        client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": mgr_id, "role": "manager",
        }, headers=_auth_header(admin["access_token"]))

        switch_resp = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(manager["access_token"]))
        mgr_token = switch_resp.json()["access_token"]

        # 获取成员列表找到 admin 的 member_id
        list_resp = client.get(f"/api/v1/organizations/{org_id}/members",
                               headers=_auth_header(mgr_token))
        members = list_resp.json()
        admin_member_id = next(m["id"] for m in members if m["role"] == "admin")

        # manager 尝试改 admin 的角色 → 403
        resp = client.patch(
            f"/api/v1/organizations/{org_id}/members/{admin_member_id}/role",
            json={"role": "viewer"},
            headers=_auth_header(mgr_token),
        )
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# 跨组织数据隔离
# ═══════════════════════════════════════════════════════════════════════════════


class TestCrossOrgIsolation:
    """跨组织数据隔离测试。"""

    def test_user_cannot_see_other_org_data(self, client: TestClient) -> None:
        # 用户 A 创建组织 A
        user_a = _register_and_login(client, "user_a_iso@example.com", "user_a_iso")
        org_a_resp = client.post("/api/v1/organizations", json={
            "name": "Org Alpha", "slug": "org-alpha",
        }, headers=_auth_header(user_a["access_token"]))
        org_a_id = org_a_resp.json()["id"]

        # 用户 A 在组织 A 中创建项目
        client.post(f"/api/v1/organizations/{org_a_id}/projects", json={
            "name": "Alpha Project", "slug": "alpha-proj",
        }, headers=_auth_header(user_a["access_token"]))

        # 用户 B 创建组织 B
        user_b = _register_and_login(client, "user_b_iso@example.com", "user_b_iso")
        org_b_resp = client.post("/api/v1/organizations", json={
            "name": "Org Beta", "slug": "org-beta",
        }, headers=_auth_header(user_b["access_token"]))
        org_b_id = org_b_resp.json()["id"]

        # 用户 B 查看组织 B 的项目 — 只有自己的
        resp = client.get(f"/api/v1/organizations/{org_b_id}/projects",
                          headers=_auth_header(user_b["access_token"]))
        assert resp.status_code == 200
        assert len(resp.json()) == 0  # B 没有创建项目

        # 用户 B 无法查看组织 A 的项目
        resp = client.get(f"/api/v1/organizations/{org_a_id}/projects",
                          headers=_auth_header(user_b["access_token"]))
        assert resp.status_code == 403

    def test_cannot_see_other_org_members(self, client: TestClient) -> None:
        user_a = _register_and_login(client, "user_a_mem@example.com", "user_a_mem")
        org_a_resp = client.post("/api/v1/organizations", json={
            "name": "Org Members A", "slug": "org-members-a",
        }, headers=_auth_header(user_a["access_token"]))
        org_a_id = org_a_resp.json()["id"]

        user_b = _register_and_login(client, "user_b_mem@example.com", "user_b_mem")
        org_b_resp = client.post("/api/v1/organizations", json={
            "name": "Org Members B", "slug": "org-members-b",
        }, headers=_auth_header(user_b["access_token"]))
        _org_b_id = org_b_resp.json()["id"]

        # 用户 B 不能查看组织 A 的成员
        resp = client.get(f"/api/v1/organizations/{org_a_id}/members",
                          headers=_auth_header(user_b["access_token"]))
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# 邀请流程
# ═══════════════════════════════════════════════════════════════════════════════


class TestInvitations:
    """邀请流程集成测试。"""

    def test_invitation_full_flow(self, client: TestClient) -> None:
        # admin 创建组织
        admin = _register_and_login(client, "inviter@example.com", "inviter")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "Invite Org", "slug": "invite-org",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        # admin 创建邀请
        inv_resp = client.post(f"/api/v1/organizations/{org_id}/invitations", json={
            "email": "newbie@example.com", "role": "viewer",
        }, headers=_auth_header(admin["access_token"]))
        assert inv_resp.status_code == 201
        token = inv_resp.json()["token"]

        # 新用户注册
        newbie = _register_and_login(client, "newbie@example.com", "newbie")

        # 新用户查看待处理邀请
        pending = client.get("/api/v1/invitations/pending",
                             headers=_auth_header(newbie["access_token"]))
        assert pending.status_code == 200
        assert len(pending.json()) == 1
        assert pending.json()[0]["token"] == token

        # 接受邀请
        accept = client.post("/api/v1/invitations/accept", json={
            "token": token,
        }, headers=_auth_header(newbie["access_token"]))
        assert accept.status_code == 200, accept.text

        # 验证新用户成为组织成员
        switch = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(newbie["access_token"]))
        assert switch.status_code == 200
        assert switch.json()["role"] == "viewer"

    def test_expired_invitation_rejected(self, client: TestClient) -> None:
        admin = _register_and_login(client, "expinviter@example.com", "expinviter")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "Expire Org", "slug": "expire-org",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        inv_resp = client.post(f"/api/v1/organizations/{org_id}/invitations", json={
            "email": "late@example.com", "role": "viewer",
        }, headers=_auth_header(admin["access_token"]))
        token = inv_resp.json()["token"]

        # 手动标记邀请为 expired (模拟过期)
        from src.data.engine import get_session
        from src.data.models.invitation import InvitationModel
        session = get_session()
        try:
            inv = session.query(InvitationModel).filter(
                InvitationModel.token == token,
            ).first()
            inv.status = "expired"
            session.commit()
        finally:
            session.close()

        # 尝试接受过期邀请
        late_user = _register_and_login(client, "late@example.com", "lateuser")
        resp = client.post("/api/v1/invitations/accept", json={
            "token": token,
        }, headers=_auth_header(late_user["access_token"]))
        assert resp.status_code != 200

    def test_revoked_invitation_rejected(self, client: TestClient) -> None:
        admin = _register_and_login(client, "revoker@example.com", "revoker")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "Revoke Org", "slug": "revoke-org",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        inv_resp = client.post(f"/api/v1/organizations/{org_id}/invitations", json={
            "email": "revoked@example.com", "role": "viewer",
        }, headers=_auth_header(admin["access_token"]))
        inv_id = inv_resp.json()["id"]
        token = inv_resp.json()["token"]

        # 撤销邀请
        del_resp = client.delete(
            f"/api/v1/organizations/{org_id}/invitations/{inv_id}",
            headers=_auth_header(admin["access_token"]),
        )
        assert del_resp.status_code == 204

        # 尝试接受
        revoked_user = _register_and_login(client, "revoked@example.com", "revokeduser")
        resp = client.post("/api/v1/invitations/accept", json={
            "token": token,
        }, headers=_auth_header(revoked_user["access_token"]))
        assert resp.status_code != 200


# ═══════════════════════════════════════════════════════════════════════════════
# 项目隔离
# ═══════════════════════════════════════════════════════════════════════════════


class TestProjectIsolation:
    """组织项目 CRUD 测试。"""

    def test_crud_project(self, client: TestClient) -> None:
        admin = _register_and_login(client, "projadmin@example.com", "projadmin")
        org_resp = client.post("/api/v1/organizations", json={
            "name": "Project Org", "slug": "project-org",
        }, headers=_auth_header(admin["access_token"]))
        org_id = org_resp.json()["id"]

        # Create
        resp = client.post(f"/api/v1/organizations/{org_id}/projects", json={
            "name": "Test Project", "slug": "test-proj",
            "description": "A test project",
        }, headers=_auth_header(admin["access_token"]))
        assert resp.status_code == 201
        proj_id = resp.json()["id"]
        assert resp.json()["name"] == "Test Project"

        # Read
        resp = client.get(f"/api/v1/organizations/{org_id}/projects/{proj_id}",
                          headers=_auth_header(admin["access_token"]))
        assert resp.status_code == 200

        # List
        resp = client.get(f"/api/v1/organizations/{org_id}/projects",
                          headers=_auth_header(admin["access_token"]))
        assert resp.status_code == 200
        assert len(resp.json()) == 1

        # Update
        resp = client.patch(f"/api/v1/organizations/{org_id}/projects/{proj_id}", json={
            "name": "Updated Project",
        }, headers=_auth_header(admin["access_token"]))
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Project"

        # Delete
        resp = client.delete(f"/api/v1/organizations/{org_id}/projects/{proj_id}",
                             headers=_auth_header(admin["access_token"]))
        assert resp.status_code == 204
