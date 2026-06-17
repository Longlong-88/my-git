"""集成测试: 组织生命周期 — 创建/查看/更新/删除/切换。"""

from __future__ import annotations

import contextlib
import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def org_keys_dir() -> str:
    """模块级临时密钥目录。"""
    path = os.path.join(tempfile.gettempdir(), "test_org_keys")
    os.makedirs(path, exist_ok=True)
    return path


@pytest.fixture
def client(org_keys_dir: str):
    """创建带临时数据库的 TestClient。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = org_keys_dir

    from src.core.database import reset_db
    reset_db()

    # 创建所有表 (包括新的 RBAC 表)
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
    """注册用户并登录, 返回 tokens。"""
    client.post("/api/v1/auth/register", json={
        "email": email,
        "username": username,
        "password": password,
        "password_confirm": password,
    })
    resp = client.post("/api/v1/auth/login", json={
        "email": email, "password": password,
    })
    assert resp.status_code == 200, resp.text
    return resp.json()


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ═══════════════════════════════════════════════════════════════════════════════
# 组织 CRUD
# ═══════════════════════════════════════════════════════════════════════════════


class TestOrganizationCRUD:
    """组织生命周期测试。"""

    def test_create_organization(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "orgcrud@example.com", "orgcrud")
        resp = client.post("/api/v1/organizations", json={
            "name": "My Organization",
            "slug": "my-org",
            "description": "Test org",
        }, headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["name"] == "My Organization"
        assert data["slug"] == "my-org"
        assert data["role"] == "admin"  # 创建者自动成为 admin
        assert data["member_count"] == 1

    def test_create_org_duplicate_slug(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "dupslug@example.com", "dupslug")
        client.post("/api/v1/organizations", json={
            "name": "Org One", "slug": "same-slug",
        }, headers=_auth_header(tokens["access_token"]))
        resp = client.post("/api/v1/organizations", json={
            "name": "Org Two", "slug": "same-slug",
        }, headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 409

    def test_list_organizations(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "lister@example.com", "lister")
        # 创建 2 个组织
        client.post("/api/v1/organizations", json={
            "name": "List Org 1", "slug": "list-org-1",
        }, headers=_auth_header(tokens["access_token"]))
        client.post("/api/v1/organizations", json={
            "name": "List Org 2", "slug": "list-org-2",
        }, headers=_auth_header(tokens["access_token"]))

        resp = client.get("/api/v1/organizations",
                          headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2

    def test_get_organization_detail(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "detail@example.com", "detailer")
        create_resp = client.post("/api/v1/organizations", json={
            "name": "Detail Org", "slug": "detail-org",
        }, headers=_auth_header(tokens["access_token"]))
        org_id = create_resp.json()["id"]

        resp = client.get(f"/api/v1/organizations/{org_id}",
                          headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
        assert resp.json()["name"] == "Detail Org"

    def test_get_nonexistent_org_returns_404(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "neorg@example.com", "neorg")
        resp = client.get("/api/v1/organizations/99999",
                          headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 404

    def test_update_organization(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "updater@example.com", "updater")
        create_resp = client.post("/api/v1/organizations", json={
            "name": "Update Org", "slug": "update-org",
        }, headers=_auth_header(tokens["access_token"]))
        org_id = create_resp.json()["id"]

        resp = client.patch(f"/api/v1/organizations/{org_id}", json={
            "name": "Updated Org Name",
            "description": "New description",
        }, headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Org Name"

    def test_delete_organization(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "deleter@example.com", "deleter")
        create_resp = client.post("/api/v1/organizations", json={
            "name": "Delete Org", "slug": "delete-org",
        }, headers=_auth_header(tokens["access_token"]))
        org_id = create_resp.json()["id"]

        resp = client.delete(f"/api/v1/organizations/{org_id}",
                             headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 204

    def test_user_without_org_sees_empty_list(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "noorg@example.com", "noorg")
        # 不创建组织, 直接查看
        resp = client.get("/api/v1/organizations",
                          headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
        assert len(resp.json()) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# 组织切换
# ═══════════════════════════════════════════════════════════════════════════════


class TestOrganizationSwitch:
    """组织切换测试。"""

    def test_switch_org_returns_new_token_with_org_context(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "switcher@example.com", "switcher")
        create_resp = client.post("/api/v1/organizations", json={
            "name": "Switch Org", "slug": "switch-org",
        }, headers=_auth_header(tokens["access_token"]))
        org_id = create_resp.json()["id"]

        resp = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["org_id"] == org_id
        assert data["role"] == "admin"

        # 新 token 应包含 org 上下文
        import jwt
        payload = jwt.decode(data["access_token"],
                             options={"verify_signature": False})
        assert payload.get("org_id") == org_id
        assert payload.get("role") == "admin"

    def test_switch_to_non_member_org_fails(self, client: TestClient) -> None:
        # 用户 1 创建组织
        tokens1 = _register_and_login(client, "owner1@example.com", "owner1")
        create_resp = client.post("/api/v1/organizations", json={
            "name": "Owner Org", "slug": "owner-org",
        }, headers=_auth_header(tokens1["access_token"]))
        org_id = create_resp.json()["id"]

        # 用户 2 尝试切换
        tokens2 = _register_and_login(client, "stranger@example.com", "stranger")
        resp = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(tokens2["access_token"]))
        assert resp.status_code == 403  # 不是成员

    def test_my_organizations_lists_orgs(self, client: TestClient) -> None:
        tokens = _register_and_login(client, "myorgs@example.com", "myorgs")
        client.post("/api/v1/organizations", json={
            "name": "My Org A", "slug": "my-org-a",
        }, headers=_auth_header(tokens["access_token"]))
        client.post("/api/v1/organizations", json={
            "name": "My Org B", "slug": "my-org-b",
        }, headers=_auth_header(tokens["access_token"]))

        resp = client.get("/api/v1/auth/my-organizations",
                          headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        roles = {o["role"] for o in data}
        assert "admin" in roles


# ═══════════════════════════════════════════════════════════════════════════════
# 成员管理
# ═══════════════════════════════════════════════════════════════════════════════


class TestMembers:
    """成员管理集成测试。"""

    def _create_org_and_admin(self, client: TestClient) -> tuple[dict, int]:
        tokens = _register_and_login(client, "admin_mem@example.com", "admin_mem")
        create_resp = client.post("/api/v1/organizations", json={
            "name": "Member Test Org", "slug": "member-test-org",
        }, headers=_auth_header(tokens["access_token"]))
        return tokens, create_resp.json()["id"]

    def _register_other_user(self, client: TestClient, email: str, username: str) -> dict:
        return _register_and_login(client, email, username)

    def test_list_members(self, client: TestClient) -> None:
        tokens, org_id = self._create_org_and_admin(client)
        resp = client.get(f"/api/v1/organizations/{org_id}/members",
                          headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1  # 创建者
        assert data[0]["role"] == "admin"

    def test_add_member_by_user_id(self, client: TestClient) -> None:
        tokens, org_id = self._create_org_and_admin(client)
        other_tokens = self._register_other_user(
            client, "joiner@example.com", "joiner",
        )

        # 需要知道 other user 的 ID — 通过 /auth/me 获取
        me_resp = client.get("/api/v1/auth/me",
                             headers=_auth_header(other_tokens["access_token"]))
        other_id = me_resp.json()["id"]

        resp = client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": other_id,
            "role": "viewer",
        }, headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 201, resp.text

        # 验证成员列表
        list_resp = client.get(f"/api/v1/organizations/{org_id}/members",
                               headers=_auth_header(tokens["access_token"]))
        assert len(list_resp.json()) == 2

    def test_non_admin_cannot_add_member(self, client: TestClient) -> None:
        tokens, org_id = self._create_org_and_admin(client)
        # 添加一个 viewer
        viewer_tokens = self._register_other_user(
            client, "viewermem@example.com", "viewermem",
        )
        me_resp = client.get("/api/v1/auth/me",
                             headers=_auth_header(viewer_tokens["access_token"]))
        viewer_id = me_resp.json()["id"]

        client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": viewer_id, "role": "viewer",
        }, headers=_auth_header(tokens["access_token"]))

        # viewer 尝试添加另一个成员
        other = self._register_other_user(
            client, "anothermem@example.com", "anothermem",
        )
        other_me = client.get("/api/v1/auth/me",
                              headers=_auth_header(other["access_token"]))
        other_id = other_me.json()["id"]

        # viewer 切换到该组织
        switch_resp = client.post("/api/v1/auth/switch-org", json={
            "org_id": org_id,
        }, headers=_auth_header(viewer_tokens["access_token"]))
        viewer_new_token = switch_resp.json()["access_token"]

        resp = client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": other_id, "role": "viewer",
        }, headers=_auth_header(viewer_new_token))
        assert resp.status_code == 403

    def test_leave_organization(self, client: TestClient) -> None:
        tokens, org_id = self._create_org_and_admin(client)
        # 添加另一个 admin 后才能离开
        other = self._register_other_user(client, "coadmin@example.com", "coadmin")
        other_me = client.get("/api/v1/auth/me",
                               headers=_auth_header(other["access_token"]))
        other_id = other_me.json()["id"]

        client.post(f"/api/v1/organizations/{org_id}/members", json={
            "user_id": other_id, "role": "admin",
        }, headers=_auth_header(tokens["access_token"]))

        # 现在原 admin 可以离开
        resp = client.post(f"/api/v1/organizations/{org_id}/leave",
                           headers=_auth_header(tokens["access_token"]))
        assert resp.status_code == 200
