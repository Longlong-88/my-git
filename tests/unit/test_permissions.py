"""单元测试: RBAC 权限引擎 — 角色层次 / 权限矩阵 / 依赖工厂。"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.core.permissions import (
    OrgRole,
    check_permission,
    get_allowed_roles,
    has_role,
    require_org_member,
    require_permission,
    require_role,
)


class TestRoleHierarchy:
    """角色层次比较测试。"""

    def test_admin_above_all(self) -> None:
        assert has_role(OrgRole.ADMIN, OrgRole.ADMIN)
        assert has_role(OrgRole.ADMIN, OrgRole.MANAGER)
        assert has_role(OrgRole.ADMIN, OrgRole.VIEWER)

    def test_manager_above_viewer_only(self) -> None:
        assert has_role(OrgRole.MANAGER, OrgRole.MANAGER)
        assert has_role(OrgRole.MANAGER, OrgRole.VIEWER)
        assert not has_role(OrgRole.MANAGER, OrgRole.ADMIN)

    def test_viewer_lowest(self) -> None:
        assert has_role(OrgRole.VIEWER, OrgRole.VIEWER)
        assert not has_role(OrgRole.VIEWER, OrgRole.MANAGER)
        assert not has_role(OrgRole.VIEWER, OrgRole.ADMIN)

    def test_none_role_always_fails(self) -> None:
        assert not has_role(None, OrgRole.VIEWER)
        assert not has_role(None, OrgRole.ADMIN)

    def test_unknown_role_always_fails(self) -> None:
        assert not has_role("super_admin", OrgRole.VIEWER)


class TestCheckPermission:
    """细粒度权限矩阵测试。"""

    def test_admin_has_all_permissions(self) -> None:
        for perm in ["org:read", "org:write", "org:delete", "member:invite",
                      "member:remove", "member:change_role", "project:write",
                      "project:delete", "data:write"]:
            assert check_permission(OrgRole.ADMIN, perm), f"admin 应有权限: {perm}"

    def test_manager_limited_permissions(self) -> None:
        assert check_permission(OrgRole.MANAGER, "member:invite")
        assert check_permission(OrgRole.MANAGER, "project:write")
        assert not check_permission(OrgRole.MANAGER, "org:delete")
        assert not check_permission(OrgRole.MANAGER, "member:change_role")

    def test_viewer_readonly(self) -> None:
        assert check_permission(OrgRole.VIEWER, "org:read")
        assert check_permission(OrgRole.VIEWER, "member:read")
        assert check_permission(OrgRole.VIEWER, "project:read")
        assert check_permission(OrgRole.VIEWER, "data:read")
        assert not check_permission(OrgRole.VIEWER, "project:write")
        assert not check_permission(OrgRole.VIEWER, "data:write")
        assert not check_permission(OrgRole.VIEWER, "member:invite")

    def test_none_role_no_permissions(self) -> None:
        assert not check_permission(None, "data:read")

    def test_unknown_permission_returns_false(self) -> None:
        assert not check_permission(OrgRole.ADMIN, "nonexistent:perm")


class TestGetAllowedRoles:
    """可分配角色范围测试。"""

    def test_admin_can_assign_manager_and_viewer(self) -> None:
        allowed = get_allowed_roles(OrgRole.ADMIN)
        assert OrgRole.MANAGER in allowed
        assert OrgRole.VIEWER in allowed
        assert OrgRole.ADMIN not in allowed

    def test_manager_can_only_assign_viewer(self) -> None:
        allowed = get_allowed_roles(OrgRole.MANAGER)
        assert allowed == [OrgRole.VIEWER]

    def test_viewer_cannot_assign_anyone(self) -> None:
        allowed = get_allowed_roles(OrgRole.VIEWER)
        assert allowed == []


class TestRequireRoleDependency:
    """require_role 依赖工厂测试。"""

    def _make_user(self, is_superuser=False, _org_role=None, _active_org_id=None):
        user = MagicMock()
        user.is_superuser = is_superuser
        user._org_role = _org_role
        user._active_org_id = _active_org_id
        return user

    def test_superuser_always_passes(self) -> None:
        user = self._make_user(is_superuser=True)
        dep = require_role("admin")
        dep(user)  # 不抛异常

    def test_admin_passes_for_manager(self) -> None:
        user = self._make_user(_org_role="admin", _active_org_id=1)
        dep = require_role("manager")
        dep(user)

    def test_viewer_fails_for_manager(self) -> None:
        user = self._make_user(_org_role="viewer", _active_org_id=1)
        dep = require_role("manager")
        with pytest.raises(PermissionDeniedError, match="权限不足"):
            dep(user)

    def test_no_org_raises(self) -> None:
        user = self._make_user(_org_role=None, _active_org_id=None)
        dep = require_role("viewer")
        with pytest.raises(PermissionDeniedError, match="未选择活动组织"):
            dep(user)

    def test_role_equal_matches(self) -> None:
        user = self._make_user(_org_role="manager", _active_org_id=1)
        dep = require_role("manager")
        dep(user)


class TestRequirePermissionDependency:
    """require_permission 依赖工厂测试。"""

    def _make_user(self, is_superuser=False, _org_role=None, _active_org_id=None):
        user = MagicMock()
        user.is_superuser = is_superuser
        user._org_role = _org_role
        user._active_org_id = _active_org_id
        return user

    def test_superuser_passes(self) -> None:
        user = self._make_user(is_superuser=True)
        dep = require_permission("org:delete")
        dep(user)

    def test_viewer_fails_project_write(self) -> None:
        user = self._make_user(_org_role="viewer", _active_org_id=1)
        dep = require_permission("project:write")
        with pytest.raises(PermissionDeniedError, match="权限不足"):
            dep(user)

    def test_admin_passes_project_write(self) -> None:
        user = self._make_user(_org_role="admin", _active_org_id=1)
        dep = require_permission("project:write")
        dep(user)

    def test_no_org_raises(self) -> None:
        user = self._make_user(_org_role=None, _active_org_id=None)
        dep = require_permission("data:read")
        with pytest.raises(PermissionDeniedError, match="未选择活动组织"):
            dep(user)


class TestRequireOrgMember:
    """require_org_member 依赖测试。"""

    def _make_user(self, is_superuser=False, _active_org_id=None):
        user = MagicMock()
        user.is_superuser = is_superuser
        user._active_org_id = _active_org_id
        return user

    def test_superuser_passes(self) -> None:
        dep = require_org_member()
        dep(self._make_user(is_superuser=True))

    def test_has_org_passes(self) -> None:
        dep = require_org_member()
        dep(self._make_user(_active_org_id=1))

    def test_no_org_raises(self) -> None:
        dep = require_org_member()
        with pytest.raises(PermissionDeniedError, match="未选择活动组织"):
            dep(self._make_user(_active_org_id=None))


# 需要导入 PermissionDeniedError
from src.api.exceptions import PermissionDeniedError
