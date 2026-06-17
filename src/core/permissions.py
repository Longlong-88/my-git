"""RBAC 权限引擎 — 角色层次 / 权限矩阵 / FastAPI 依赖工厂。

角色层次 (由高到低):
    admin > manager > viewer

superuser 绕过所有组织级别的权限检查, 拥有全局权限。

用法::

    from src.core.permissions import require_role, require_permission

    @router.post("/projects")
    async def create_project(
        user: UserModel = Depends(get_current_user_with_org),
        _perm: None = Depends(require_role("manager")),
    ):
        ...
"""

from __future__ import annotations

from enum import StrEnum


class OrgRole(StrEnum):
    """组织内角色枚举 — 对应 organization_members.role 字段值。"""

    ADMIN = "admin"
    MANAGER = "manager"
    VIEWER = "viewer"


# ── 角色权重 — 数值越大权限越高 ──────────────────────────────────────────────

_ROLE_WEIGHT: dict[str, int] = {
    OrgRole.ADMIN: 100,
    OrgRole.MANAGER: 50,
    OrgRole.VIEWER: 10,
}

# ── 细粒度权限矩阵 — 每个角色可执行的操作 ─────────────────────────────────

_ROLE_PERMISSIONS: dict[str, dict[str, bool]] = {
    OrgRole.ADMIN: {
        "org:read": True,
        "org:write": True,
        "org:delete": True,
        "member:read": True,
        "member:invite": True,
        "member:remove": True,
        "member:change_role": True,
        "project:read": True,
        "project:write": True,
        "project:delete": True,
        "data:read": True,
        "data:write": True,
    },
    OrgRole.MANAGER: {
        "org:read": True,
        "org:write": False,
        "org:delete": False,
        "member:read": True,
        "member:invite": True,
        "member:remove": False,
        "member:change_role": False,
        "project:read": True,
        "project:write": True,
        "project:delete": True,
        "data:read": True,
        "data:write": True,
    },
    OrgRole.VIEWER: {
        "org:read": True,
        "org:write": False,
        "org:delete": False,
        "member:read": True,
        "member:invite": False,
        "member:remove": False,
        "member:change_role": False,
        "project:read": True,
        "project:write": False,
        "project:delete": False,
        "data:read": True,
        "data:write": False,
    },
}


def has_role(user_role: str | None, required_role: str) -> bool:
    """检查 user_role 是否满足 required_role 的最低权限级别。

    Args:
        user_role:     用户当前角色 (admin/manager/viewer), None 表示未分配角色
        required_role: 要求的最低角色

    Returns:
        True 表示角色等级足够
    """
    if user_role is None:
        return False
    return _ROLE_WEIGHT.get(user_role, 0) >= _ROLE_WEIGHT.get(required_role, 0)


def check_permission(role: str | None, permission: str) -> bool:
    """检查指定角色是否拥有某项细粒度权限。

    Args:
        role:       角色名称 (None 视为无权限)
        permission: 权限标识符 (如 "project:write")
    """
    if role is None:
        return False
    return _ROLE_PERMISSIONS.get(role, {}).get(permission, False)


def get_allowed_roles(role: str) -> list[str]:
    """返回指定角色可以分配的角色列表 (不能分配同级或更高级角色)。

    admin 可以分配 manager/viewer, manager 只能分配 viewer。
    """
    weight = _ROLE_WEIGHT.get(role, 0)
    return [r for r, w in _ROLE_WEIGHT.items() if w < weight]


# ── FastAPI 依赖工厂 ────────────────────────────────────────────────────────


def _get_org_context_from_user(user):
    """从 user 对象提取组织上下文 — 由 get_current_user_with_org 动态附加。"""
    from src.core.exceptions import PermissionDeniedError

    # superuser 无条件通过所有权限检查
    if getattr(user, "is_superuser", False):
        return None, None  # None = 绕过

    org_id = getattr(user, "_active_org_id", None)
    org_role = getattr(user, "_org_role", None)

    if org_id is None:
        raise PermissionDeniedError("未选择活动组织, 请先切换组织")

    return org_id, org_role


def require_role(minimum_role: str):
    """FastAPI 依赖 — 验证当前用户在组织中的角色不低于 minimum_role。

    用法::

        @router.post("/projects")
        async def create(
            user = Depends(get_current_user_with_org),
            _perm: None = Depends(require_role("manager")),
        ):
            ...

    Args:
        minimum_role: 最低要求的角色 (admin / manager / viewer)

    Raises:
        PermissionDeniedError: 角色不足或未选择活动组织
    """

    def _dependency(
        current_user=__import__("fastapi").Depends(
            __import__("src.api.dependencies", fromlist=[""]).get_current_user_with_org
        ),
    ) -> None:
        from src.core.exceptions import PermissionDeniedError

        if current_user.is_superuser:
            return

        org_role = getattr(current_user, "_org_role", None)
        if org_role is None:
            raise PermissionDeniedError("未选择活动组织, 请先切换组织")

        if not has_role(org_role, minimum_role):
            raise PermissionDeniedError(
                f"权限不足: 需要 '{minimum_role}' 角色, 当前为 '{org_role}'"
            )

    return _dependency


def require_permission(permission: str):
    """FastAPI 依赖 — 验证细粒度权限 (如 "project:write")。

    用法::

        @router.delete("/projects/{id}")
        async def delete(
            user = Depends(get_current_user_with_org),
            _perm: None = Depends(require_permission("project:delete")),
        ):
            ...

    Args:
        permission: 权限标识符 (格式: "resource:action")

    Raises:
        PermissionDeniedError: 缺少指定权限
    """

    def _dependency(
        current_user=__import__("fastapi").Depends(
            __import__("src.api.dependencies", fromlist=[""]).get_current_user_with_org
        ),
    ) -> None:
        from src.core.exceptions import PermissionDeniedError

        if current_user.is_superuser:
            return

        org_role = getattr(current_user, "_org_role", None)
        if org_role is None:
            raise PermissionDeniedError("未选择活动组织")

        if not check_permission(org_role, permission):
            raise PermissionDeniedError(
                f"权限不足: 缺少 '{permission}' 权限"
            )

    return _dependency


def require_org_member():
    """FastAPI 依赖 — 验证当前用户是任何组织的成员 (至少 viewer)。

    比 require_role 更宽松, 仅验证用户已选择活动组织。
    适用于无需特定操作权限的端点 (如查看自己的成员信息)。

    Raises:
        PermissionDeniedError: 未选择活动组织
    """

    def _dependency(
        current_user=__import__("fastapi").Depends(
            __import__("src.api.dependencies", fromlist=[""]).get_current_user_with_org
        ),
    ) -> None:
        from src.core.exceptions import PermissionDeniedError

        if current_user.is_superuser:
            return

        org_id = getattr(current_user, "_active_org_id", None)
        if org_id is None:
            raise PermissionDeniedError("未选择活动组织")

    return _dependency
