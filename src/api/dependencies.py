"""FastAPI 依赖注入 — 数据库、服务、配置单例和认证。"""

import jwt
from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from src.core.database import Database
from src.core.security import get_jwt_handler
from src.data.engine import get_session as _data_get_session_rw
from src.data.models.user import UserModel


def get_db() -> Database:
    """Return the singleton Database instance (created if needed)."""
    from src.core.database import get_db as _core_get_db
    return _core_get_db()


def get_session() -> Session:  # type: ignore[misc]
    """Return a SQLAlchemy Session (per-request lifecycle)."""
    session = _data_get_session_rw()
    try:
        yield session
    finally:
        session.close()


def get_model_router_service():
    """Return a ModelRouterService backed by the singleton database."""
    from src.services.model_router_service import ModelRouterService

    return ModelRouterService(get_db())


def get_optimization_service():
    """Return an OptimizationService backed by the singleton database."""
    from src.services.optimization_service import OptimizationService
    return OptimizationService(get_db())


def get_analytics_service():
    """Return an AnalyticsService backed by the singleton database."""
    from src.services.analytics_service import AnalyticsService
    return AnalyticsService(get_db())


def get_root_cause_service():
    """Return a RootCauseService backed by the singleton database."""
    from src.services.root_cause_service import RootCauseService
    return RootCauseService(get_db())


def get_agent_service():
    """Return an AgentService backed by the singleton database."""
    from src.services.agent_service import AgentService
    return AgentService(get_db())


def get_settings():
    """Return the module-level SettingsService singleton."""
    from src.core.settings_service import get_settings_service
    return get_settings_service()


# ── Auth Dependencies ──────────────────────────────────────────────────────


def get_current_user(
    request: Request,
    authorization: str | None = Header(None, description="Bearer <access_token>"),
    session: Session = Depends(get_session),
):
    """FastAPI 认证依赖 — 从 Cookie (优先) 或 Authorization header 提取并验证 JWT。

    认证方式优先级:
      1. HttpOnly Cookie ``access_token`` (XSS 防护)
      2. Authorization: Bearer <token> header (向后兼容)

    用法::

        @router.get("/protected")
        async def protected_route(user: UserModel = Depends(get_current_user)):
            ...

    Raises:
        AuthenticationError: 令牌缺失 / 无效 / 过期 / 已被吊销
    """
    from src.api.exceptions import AuthenticationError
    from src.data.models.user import UserModel

    # 提取 Token: Cookie 优先, Header 回退
    token = request.cookies.get("access_token")
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization[7:]  # 去掉 "Bearer " 前缀

    if not token:
        raise AuthenticationError("Access Token 缺失 (提供 Cookie 或 Authorization header)")

    # 解码并验证
    jwt_handler = get_jwt_handler()
    try:
        payload = jwt_handler.decode_token(token, token_type="access")
    except (jwt.InvalidTokenError, jwt.ExpiredSignatureError, ValueError, RuntimeError) as e:
        raise AuthenticationError(f"Access Token 无效: {e}") from e

    user_id = int(payload["sub"])

    # 加载用户
    user = session.query(UserModel).filter(UserModel.id == user_id).first()
    if user is None:
        raise AuthenticationError("用户不存在")

    if not user.is_active:
        raise AuthenticationError("账户已被禁用")

    return user


def get_current_active_user(
    user: UserModel = Depends(get_current_user),
) -> UserModel:
    """验证用户已激活 (get_current_user 已包含此检查, 此处为语义化别名)。"""
    return user


def get_current_superuser(
    user: UserModel = Depends(get_current_user),
) -> UserModel:
    """验证当前用户为超级管理员。

    Raises:
        PermissionDeniedError: 当前用户非超级管理员
    """
    from src.api.exceptions import PermissionDeniedError

    if not user.is_superuser:
        raise PermissionDeniedError("此操作需要管理员权限")
    return user


# ── Org-Aware Auth Dependencies ──────────────────────────────────────────


def get_current_user_with_org(
    request: Request,
    authorization: str | None = Header(None, description="Bearer <access_token>"),
    session: Session = Depends(get_session),
):
    """FastAPI 认证依赖 — 从 JWT 提取用户和组织上下文。

    认证方式优先级:
      1. HttpOnly Cookie ``access_token`` (XSS 防护)
      2. Authorization: Bearer <token> header (向后兼容)

    与 get_current_user 的区别:
      - 解析 JWT extra_claims 中的 org_id 和 role
      - 将 _active_org_id 和 _org_role 动态附加到 user 对象上
      - superuser 不强制要求 org_id (返回 None 表示无组织限制)

    用法::

        @router.get("/protected")
        async def route(user = Depends(get_current_user_with_org)):
            org_id = user._active_org_id   # 当前活跃组织 ID (superuser 时为 None)
            role = user._org_role           # 组织内角色 (superuser 时为 None)
    """
    from src.api.exceptions import AuthenticationError
    from src.data.models.user import UserModel

    # 提取 Token: Cookie 优先, Header 回退
    token = request.cookies.get("access_token")
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization[7:]  # 去掉 "Bearer " 前缀

    if not token:
        raise AuthenticationError("Access Token 缺失 (提供 Cookie 或 Authorization header)")

    # 解码并验证
    jwt_handler = get_jwt_handler()
    try:
        payload = jwt_handler.decode_token(token, token_type="access")
    except (jwt.InvalidTokenError, jwt.ExpiredSignatureError, ValueError, RuntimeError) as e:
        raise AuthenticationError(f"Access Token 无效: {e}") from e

    user_id = int(payload["sub"])
    org_id = payload.get("org_id")
    org_role = payload.get("role")

    # 加载用户
    user = session.query(UserModel).filter(UserModel.id == user_id).first()
    if user is None:
        raise AuthenticationError("用户不存在")

    if not user.is_active:
        raise AuthenticationError("账户已被禁用")

    # 动态附加组织上下文 (不修改模型, 仅在此请求生命周期内有效)
    # superuser 时 org_id/org_role 均为 None, 表示绕过所有组织检查
    if user.is_superuser:
        user._active_org_id = None  # type: ignore[attr-defined]
        user._org_role = None  # type: ignore[attr-defined]
    else:
        user._active_org_id = org_id  # type: ignore[attr-defined]
        user._org_role = org_role  # type: ignore[attr-defined]

    return user


def get_org_context(
    user=Depends(get_current_user_with_org),
) -> dict:
    """提取当前请求的组织上下文为字典。

    返回 ``{"org_id": int | None, "role": str | None}``。
    superuser 时两个值均为 None, 表示无组织限制。

    用法::

        @router.get("/data")
        async def data(ctx: dict = Depends(get_org_context)):
            if ctx["org_id"] is None:
                # superuser — 无隔离
                ...
    """
    return {
        "org_id": getattr(user, "_active_org_id", None),
        "role": getattr(user, "_org_role", None),
    }


def get_org_filter(
    user=Depends(get_current_user_with_org),
) -> dict[str, int] | None:
    """FastAPI 依赖 — 返回数据隔离过滤条件。

    用法::

        @router.get("/sessions")
        async def list_sessions(
            session: Session = Depends(get_session),
            org_filter: dict | None = Depends(get_org_filter),
        ):
            query = session.query(CostSummaryModel)
            if org_filter is not None:
                query = query.filter(CostSummaryModel.org_id == org_filter["org_id"])
            ...

    Returns:
        ``{"org_id": int}`` 用于 WHERE 过滤, superuser 或无 org 时返回 None。
    """
    org_id = getattr(user, "_active_org_id", None)
    if org_id is None:
        return None
    return {"org_id": org_id}


# ── Project API Key Auth (数据采集专用) ─────────────────────────────────


def resolve_project_from_api_key(
    authorization: str | None = Header(None, description="Bearer <project_api_key>"),
    session: Session = Depends(get_session),
) -> str:
    """从 Project API Key 解析项目名称 — 用于数据采集端点认证。

    认证方式: Authorization: Bearer cc_pk_<key>

    与 get_current_user 的区别:
      - 验证的是项目级 API Key 而非用户 JWT
      - 返回项目名称 (str) 而非用户对象
      - 仅用于 /ingest/* 端点

    Raises:
        AuthenticationError: Key 缺失 / 无效 / 已吊销 / 项目不存在
    """
    from src.api.exceptions import AuthenticationError
    from src.data.models.project_api_key import ProjectApiKeyModel, verify_api_key

    if not authorization or not authorization.startswith("Bearer "):
        raise AuthenticationError("API Key 缺失 (提供 Authorization: Bearer cc_pk_xxx)")

    raw_key = authorization[7:]  # 去掉 "Bearer " 前缀

    if not raw_key.startswith("cc_pk_"):
        raise AuthenticationError("无效的 API Key 格式 (应以 cc_pk_ 开头)")

    # 验证 Key
    all_keys = session.query(ProjectApiKeyModel).filter(
        ProjectApiKeyModel.is_active == True  # noqa: E712
    ).all()

    matched_key = None
    for k in all_keys:
        if verify_api_key(raw_key, k.key_hash):
            matched_key = k
            break

    if matched_key is None:
        raise AuthenticationError("API Key 无效或已被吊销")

    # 更新最后使用时间
    from datetime import UTC, datetime
    matched_key.last_used_at = datetime.now(UTC)
    session.commit()

    # 获取项目名称
    from sqlalchemy import text
    row = session.execute(
        text("SELECT name FROM projects WHERE id = :pid"),
        {"pid": matched_key.project_id},
    ).fetchone()
    if row is None:
        raise AuthenticationError("关联项目不存在")

    return row[0]
