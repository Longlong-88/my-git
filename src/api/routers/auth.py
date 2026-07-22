"""认证路由 — 注册 / 登录 / 刷新 / 获取当前用户。

端点:
  - POST /api/v1/auth/register   用户注册
  - POST /api/v1/auth/login      用户登录 (返回 JWT 令牌对)
  - POST /api/v1/auth/refresh    刷新 Access Token (令牌轮换)
  - GET  /api/v1/auth/me         获取当前用户信息 (需认证)
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user, get_session
from src.api.exceptions import AuthenticationError, ConflictError
from src.core.rate_limiter import rate_limit
from src.core.security import (
    get_jwt_handler,
    get_refresh_token_store,
    hash_password,
    verify_password,
)
from src.core.structured_logging import LogContext, get_structured_logger
from src.data.models.organization import OrganizationModel
from src.data.models.user import UserModel
from src.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from src.schemas.organizations import SwitchOrgRequest, SwitchOrgResponse

router = APIRouter(prefix="/auth")

logger = get_structured_logger("auth")

# 密码强度正则: 至少 8 字符, 包含字母和数字
_PASSWORD_PATTERN = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,}$")


def _validate_password_strength(password: str) -> None:
    """验证密码强度 (至少 8 字符 + 包含字母和数字)。"""
    if not _PASSWORD_PATTERN.match(password):
        raise HTTPException(
            status_code=422,
            detail="密码必须至少 8 字符, 且同时包含字母和数字",
        )


def _build_user_response(user: UserModel) -> dict[str, Any]:
    """从 UserModel 构建用户响应字典。"""
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "is_superuser": bool(user.is_superuser),
        "last_login": user.last_login,
        "created_at": user.created_at,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# POST /auth/register
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201,
    summary="用户注册",
    description="创建新用户账户。邮箱和用户名必须唯一。自动创建默认组织。",
)
async def api_register(
    body: RegisterRequest,
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("register")),
) -> dict[str, Any]:
    # 验证密码一致性
    if body.password != body.password_confirm:
        raise HTTPException(status_code=422, detail="两次输入的密码不一致")

    # 验证密码强度
    _validate_password_strength(body.password)

    # 检查邮箱/用户名唯一性
    existing_email = session.query(UserModel).filter(
        UserModel.email == body.email.lower().strip(),
    ).first()
    if existing_email is not None:
        raise ConflictError("该邮箱已被注册")

    existing_username = session.query(UserModel).filter(
        UserModel.username == body.username.strip(),
    ).first()
    if existing_username is not None:
        raise ConflictError("该用户名已被使用")

    # 创建用户
    hashed = hash_password(body.password)
    user = UserModel(
        email=body.email.lower().strip(),
        username=body.username.strip(),
        hashed_password=hashed,
    )
    session.add(user)
    session.flush()  # 获取 user.id 但不提交

    # 自动创建默认组织
    from src.services.organization_service import get_organization_service
    org_svc = get_organization_service()

    org_name = f"{user.username} 的工作区"
    org_slug = f"{user.username}-workspace"

    # 确保 slug 唯一
    counter = 1
    while session.query(OrganizationModel).filter(OrganizationModel.slug == org_slug).first():
        org_slug = f"{user.username}-workspace-{counter}"
        counter += 1

    org = org_svc.create_organization(
        session, user,
        name=org_name,
        slug=org_slug,
        description="默认组织",
    )

    # 设置用户的默认活跃组织
    user.last_active_org_id = org.id
    session.commit()
    session.refresh(user)

    logger.info(
        "用户已注册（id=%d, email=%s, default_org=%d）", user.id, user.email, org.id,
    )
    return _build_user_response(user)


# ═══════════════════════════════════════════════════════════════════════════════
# POST /auth/login
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="用户登录",
    description="验证用户凭据并返回 Access Token + Refresh Token。",
)
async def api_login(
    body: LoginRequest,
    request: Request,
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("login")),
) -> JSONResponse:
    jwt_handler = get_jwt_handler()
    token_store = get_refresh_token_store()

    # 查找用户 (支持邮箱或用户名)
    login_value = body.email.lower().strip()
    user = (
        session.query(UserModel)
        .filter(
            (UserModel.email == login_value) | (UserModel.username == login_value),
        )
        .first()
    )

    if user is None:
        raise AuthenticationError("邮箱/用户名或密码错误")

    # 检查账户锁定状态
    if user.locked_until is not None and user.locked_until > datetime.now(UTC):
        remaining = int((user.locked_until - datetime.now(UTC)).total_seconds() / 60)
        raise AuthenticationError(
            f"账户已被锁定, 请在 {remaining} 分钟后重试",
        )

    # 验证密码
    if not verify_password(body.password, user.hashed_password):
        # 递增失败计数
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.locked_until = datetime.now(UTC) + timedelta(minutes=15)
            logger.warning(
                "账户已锁定（user_id=%d, attempts=%d）",
                user.id, user.failed_login_attempts,
            )
        session.commit()
        raise AuthenticationError("邮箱/用户名或密码错误")

    # 检查账户是否启用
    if not user.is_active:
        raise AuthenticationError("账户已被禁用, 请联系管理员")

    # 登录成功 — 重置失败计数, 更新最后登录时间
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login = datetime.now(UTC)
    session.commit()

    # 生成令牌 — 携带组织上下文
    extra_claims = _build_org_extra_claims(session, user)
    access_token = jwt_handler.create_access_token(
        user_id=user.id,
        extra_claims=extra_claims,
    )
    refresh_token = jwt_handler.create_refresh_token(user_id=user.id)

    # 持久化 Refresh Token
    refresh_payload = jwt_handler.decode_token(refresh_token, token_type="refresh")
    refresh_jti = refresh_payload["jti"]
    refresh_exp = datetime.fromtimestamp(refresh_payload["exp"], tz=UTC)

    token_store.save(
        user_id=user.id,
        raw_token=refresh_token,
        jti=refresh_jti,
        expires_at=refresh_exp,
    )

    # 日志 (含请求追踪)
    with LogContext(request_id=request.headers.get("X-Request-ID", "")):
        logger.info("用户已登录（user_id=%d）", user.id)

    token_data = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": jwt_handler._access_expire * 60,  # 转换为秒
    }
    response = JSONResponse(content=token_data)
    _set_auth_cookies(response, access_token, refresh_token, request)
    return response


# ═══════════════════════════════════════════════════════════════════════════════
# POST /auth/refresh
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="刷新令牌",
    description="使用 Refresh Token 刷新 Access Token (令牌轮换)。",
)
async def api_refresh(
    body: RefreshRequest,
    request: Request,
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("refresh")),
) -> JSONResponse:
    jwt_handler = get_jwt_handler()
    token_store = get_refresh_token_store()

    # 验证 Refresh Token
    try:
        payload = jwt_handler.decode_token(body.refresh_token, token_type="refresh")
    except Exception as e:
        raise AuthenticationError("Refresh Token 无效或已过期") from e

    # 检查 Refresh Token 是否被吊销
    if token_store.is_revoked(body.refresh_token):
        raise AuthenticationError("Refresh Token 已被吊销")

    user_id = int(payload["sub"])
    old_jti = payload["jti"]

    # 验证用户存在且启用
    user = session.query(UserModel).filter(UserModel.id == user_id).first()
    if user is None or not user.is_active:
        raise AuthenticationError("用户不存在或已被禁用")

    # 签发新令牌对 — 恢复组织上下文
    extra_claims = _build_org_extra_claims(session, user)
    access_token = jwt_handler.create_access_token(
        user_id=user_id,
        extra_claims=extra_claims,
    )
    new_refresh_token = jwt_handler.create_refresh_token(user_id=user_id)

    # 令牌轮换: 吊销旧令牌并持久化新令牌 (防 Refresh Token 重放攻击)
    new_payload = jwt_handler.decode_token(new_refresh_token, token_type="refresh")
    new_jti = new_payload["jti"]
    new_exp = datetime.fromtimestamp(new_payload["exp"], tz=UTC)

    token_store.rotate(
        old_jti=old_jti,
        raw_token=new_refresh_token,
        jti=new_jti,
        user_id=user_id,
        expires_at=new_exp,
    )

    logger.info("Token 已刷新（user_id=%d）", user_id)

    token_data = {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
        "expires_in": jwt_handler._access_expire * 60,
    }
    response = JSONResponse(content=token_data)
    _set_auth_cookies(response, access_token, new_refresh_token, request)
    return response


# ═══════════════════════════════════════════════════════════════════════════════
# GET /auth/me
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/me",
    response_model=UserResponse,
    summary="获取当前用户信息",
    description="返回当前认证用户的个人信息 (通过 Bearer Token 识别)。",
)
async def api_me(
    current_user: UserModel = Depends(get_current_user),
    _rate: None = Depends(rate_limit("me")),
) -> dict[str, Any]:
    return _build_user_response(current_user)


# ═══════════════════════════════════════════════════════════════════════════════
# POST /auth/switch-org
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/switch-org",
    response_model=SwitchOrgResponse,
    summary="切换组织",
    description="切换到指定组织并返回包含新组织上下文的 JWT 令牌对。",
)
async def api_switch_org(
    body: SwitchOrgRequest,
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    from src.services.organization_service import get_organization_service

    jwt_handler = get_jwt_handler()
    token_store = get_refresh_token_store()
    org_svc = get_organization_service()

    # 验证成员身份并获取角色
    switch_result = org_svc.switch_organization(session, current_user, body.org_id)

    # 签发新令牌对 (带新组织上下文)
    extra_claims = {
        "role": switch_result["role"],
        "org_id": switch_result["org_id"],
    }
    if current_user.is_superuser:
        extra_claims = {"role": "admin"}

    access_token = jwt_handler.create_access_token(
        user_id=current_user.id,
        extra_claims=extra_claims,
    )
    refresh_token = jwt_handler.create_refresh_token(user_id=current_user.id)

    # 持久化 Refresh Token
    refresh_payload = jwt_handler.decode_token(refresh_token, token_type="refresh")
    refresh_jti = refresh_payload["jti"]
    refresh_exp = datetime.fromtimestamp(refresh_payload["exp"], tz=UTC)

    token_store.save(
        user_id=current_user.id,
        raw_token=refresh_token,
        jti=refresh_jti,
        expires_at=refresh_exp,
    )

    logger.info(
        "用户已切换组织（user_id=%d, org_id=%d, role=%s）",
        current_user.id, switch_result["org_id"], switch_result["role"],
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": jwt_handler._access_expire * 60,
        "org_id": switch_result["org_id"],
        "org_slug": switch_result["org_slug"],
        "org_name": switch_result["org_name"],
        "role": switch_result["role"],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# GET /auth/my-organizations
# ═══════════════════════════════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════════════════════════════
# POST /auth/logout
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/logout",
    summary="登出",
    description="清除认证 Cookie。可选: 传入 refresh_token 以吊销 Refresh Token。",
)
def api_logout(
    request: Request,
) -> JSONResponse:
    """登出 — 清除 HttpOnly Cookie 并吊销 Refresh Token。

    从 Cookie 中读取 refresh_token, 解码后吊销 JTI, 然后清除所有认证 Cookie。
    即使无 Cookie 也正常返回 (幂等操作)。
    """
    jwt_handler = get_jwt_handler()
    token_store = get_refresh_token_store()

    # 从 Cookie 获取 refresh_token, 解码并吊销 (best-effort)
    cookie_refresh = request.cookies.get("refresh_token")
    if cookie_refresh:
        try:
            payload = jwt_handler.decode_token(cookie_refresh, token_type="refresh")
            jti = payload.get("jti")
            if jti:
                token_store.revoke_by_jti(jti)
        except Exception:
            pass  # Token 无效或已过期 — 忽略

    response = JSONResponse(content={"detail": "Logged out"})
    _clear_auth_cookies(response)
    return response


@router.get(
    "/my-organizations",
    summary="列出当前用户的组织",
    description="返回当前用户所属的所有组织列表 (含角色信息)。",
)
async def api_my_organizations(
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    return org_svc.get_user_organizations(session, current_user)


# ── 辅助函数 ────────────────────────────────────────────────────────────────


def _build_org_extra_claims(
    session: Session, user: UserModel,
) -> dict[str, Any]:
    """根据用户状态构建 JWT extra_claims (含组织上下文)。

    - superuser: 返回 {"role": "admin"}
    - 普通用户有 last_active_org_id: 验证成员身份后返回 {"role": X, "org_id": Y}
    - 普通用户无组织: 返回 {"role": "user"}
    """
    if user.is_superuser:
        return {"role": "admin"}

    if user.last_active_org_id is not None:
        try:
            from src.services.organization_service import get_organization_service
            org_svc = get_organization_service()
            org_role = org_svc.get_user_org_role(
                session, user, user.last_active_org_id,
            )
            if org_role:
                return {"role": org_role, "org_id": user.last_active_org_id}
        except Exception as exc:
            import logging
            _log = logging.getLogger(__name__)
            _log.warning(
                "获取用户组织角色失败 — user=%s org_id=%s: %s",
                user.id, user.last_active_org_id, exc,
            )

    return {"role": "user"}


# ── HttpOnly Cookie 辅助函数 ────────────────────────────────────────────────

_COOKIE_SAMESITE: Literal["lax", "strict", "none"] | None = "lax"
_COOKIE_SECURE = True   # 生产环境 HTTPS only
_COOKIE_PATH = "/api/v1"


def _set_auth_cookies(
    response: JSONResponse, access_token: str, refresh_token: str, request: Request,
) -> None:
    """在响应中设置 access_token 和 refresh_token 为 HttpOnly Cookie。

    - access_token: 短期 (浏览器会话级, 实际过期由 JWT exp 控制)
    - refresh_token: 长期 (7 天, 用于令牌轮换)
    - SameSite=Lax: 允许同站导航携带, 阻止 CSRF 跨站请求
    - Secure: 根据实际请求协议动态判断 (HTTPS → True, HTTP → False)
    """
    secure = request.url.scheme == "https"

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=_COOKIE_SAMESITE,
        path=_COOKIE_PATH,
        max_age=None,  # 会话级 — 浏览器关闭即清除
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=_COOKIE_SAMESITE,
        path=_COOKIE_PATH,
        max_age=60 * 60 * 24 * 7,  # 7 天
    )


def _clear_auth_cookies(response: JSONResponse) -> None:
    """清除认证 Cookie (登出时调用)。"""
    response.delete_cookie(key="access_token", path=_COOKIE_PATH)
    response.delete_cookie(key="refresh_token", path=_COOKIE_PATH)
