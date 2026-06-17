"""认证相关 Pydantic v2 模型 — 请求/响应 schema 定义。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """注册请求 — 邮箱/用户名/密码+确认密码。"""

    email: EmailStr = Field(
        ..., description="用户邮箱 (唯一标识, 用于登录)"
    )
    username: str = Field(
        ..., min_length=3, max_length=50,
        description="用户名 (3-50 字符, 唯一)",
    )
    password: str = Field(
        ..., min_length=8, max_length=128,
        description="密码 (8-128 字符, 必须包含字母和数字)",
    )
    password_confirm: str = Field(
        ..., min_length=8, max_length=128,
        description="确认密码 (必须与 password 一致)",
    )


class LoginRequest(BaseModel):
    """登录请求 — 支持邮箱或用户名登录。"""

    email: str = Field(
        ..., min_length=1, max_length=255,
        description="邮箱地址或用户名",
    )
    password: str = Field(
        ..., min_length=1, max_length=128,
        description="密码",
    )


class RefreshRequest(BaseModel):
    """刷新令牌请求。"""

    refresh_token: str = Field(
        ..., min_length=1,
        description="有效的 Refresh Token",
    )


class TokenResponse(BaseModel):
    """令牌响应 — 登录和刷新端点返回。"""

    access_token: str = Field(..., description="JWT Access Token")
    refresh_token: str = Field(..., description="JWT Refresh Token")
    token_type: str = Field("bearer", description="令牌类型 (固定为 bearer)")
    expires_in: int = Field(..., description="Access Token 有效期 (秒)")


class UserResponse(BaseModel):
    """用户信息响应 — 脱敏后的用户数据 (不含密码)。"""

    id: int = Field(..., ge=1)
    email: str
    username: str
    is_superuser: bool = False
    last_login: datetime | None = None
    created_at: datetime
