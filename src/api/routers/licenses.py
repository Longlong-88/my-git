"""许可证管理路由 — License Key 生成、验证和吊销 (管理员专用)。

端点:
    - POST /api/v1/admin/licenses/generate   生成 License Key (需 superuser)
    - POST /api/v1/admin/licenses/verify     验证 License Key (需 superuser)
    - GET  /api/v1/admin/licenses           列出所有有效许可证 (需 superuser)
    - POST /api/v1/admin/licenses/revoke    吊销许可证 (需 superuser)
"""

from __future__ import annotations

import os
from datetime import UTC

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user, get_session
from src.data.models.user import UserModel
from src.schemas.subscription import (
    LicenseGenerateRequest,
    LicenseResponse,
    LicenseVerifyRequest,
    LicenseVerifyResponse,
)
from src.services.license_service import (
    LicenseValidationError,
    generate_license_key,
    list_active_licenses,
    revoke_license_key,
    store_license_key,
    verify_license_from_db,
)

router = APIRouter(prefix="/admin/licenses")


def _get_private_key() -> str:
    """获取 RS256 私钥 — 从配置文件或环境变量读取。"""
    key_path = os.environ.get("COST_CONTROL_LICENSE_PRIVATE_KEY", "config/auth/license_private.pem")
    if os.path.isfile(key_path):
        with open(key_path) as f:
            return f.read()
    # 回退: 环境变量直接提供
    env_key = os.environ.get("COST_CONTROL_LICENSE_PRIVATE_KEY_PEM", "")
    if env_key:
        return env_key
    raise HTTPException(status_code=500, detail="License 私钥未配置")


def _get_public_key() -> str:
    """获取 RS256 公钥 — 验证用。"""
    key_path = os.environ.get("COST_CONTROL_LICENSE_PUBLIC_KEY", "config/auth/license_public.pem")
    if os.path.isfile(key_path):
        with open(key_path) as f:
            return f.read()
    env_key = os.environ.get("COST_CONTROL_LICENSE_PUBLIC_KEY_PEM", "")
    if env_key:
        return env_key
    raise HTTPException(status_code=500, detail="License 公钥未配置")


def _require_superuser(current_user: UserModel) -> None:
    """验证当前用户是 superuser。"""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="需要管理员权限 (superuser)")


@router.post("/generate", response_model=LicenseResponse)
async def generate_license(
    req: LicenseGenerateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    """生成新的 License Key — 仅 superuser 可操作。"""
    _require_superuser(current_user)

    try:
        private_key = _get_private_key()
    except HTTPException:
        raise

    # 确保过期时间是 timezone-aware
    expires_at = req.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    license_key = generate_license_key(
        private_key_pem=private_key,
        customer_name=req.customer_name,
        customer_email=req.customer_email,
        expires_at=expires_at,
        max_projects=req.max_projects,
        max_models=req.max_models,
        max_users=req.max_users,
        bound_domains=req.bound_domains,
        bound_ips=req.bound_ips,
        max_installations=req.max_installations,
        features=req.features,
    )

    record = store_license_key(
        db=db,
        license_key=license_key,
        customer_name=req.customer_name,
        customer_email=req.customer_email,
        customer_company=req.customer_company,
        expires_at=expires_at,
        max_projects=req.max_projects,
        max_models=req.max_models,
        max_users=req.max_users,
        bound_domains=req.bound_domains,
        bound_ips=req.bound_ips,
        max_installations=req.max_installations,
        features=req.features,
    )

    # 脱敏显示
    masked = license_key[:20] + "..." + license_key[-10:] if len(license_key) > 30 else "***"
    return LicenseResponse(
        id=record.id,
        license_key=license_key,
        license_key_masked=masked,
        customer_name=record.customer_name,
        customer_email=record.customer_email,
        customer_company=record.customer_company,
        issued_at=record.issued_at,
        expires_at=record.expires_at,
        is_active=record.is_active,
        max_projects=record.max_projects,
        max_models=record.max_models,
        max_users=record.max_users,
        max_installations=record.max_installations,
        bound_domains=record.bound_domains,
        bound_ips=record.bound_ips,
    )


@router.post("/verify", response_model=LicenseVerifyResponse)
async def verify_license(
    req: LicenseVerifyRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    """验证 License Key 有效性。"""
    _require_superuser(current_user)

    try:
        public_key = _get_public_key()
    except HTTPException:
        raise

    try:
        record = verify_license_from_db(
            db=db,
            public_key_pem=public_key,
            license_key=req.license_key,
            current_domain=req.current_domain,
            current_ip=req.current_ip,
        )
        import jwt
        payload = jwt.decode(req.license_key, public_key, algorithms=["RS256"])
        return LicenseVerifyResponse(
            valid=True,
            reason=None,
            customer_name=record.customer_name,
            expires_at=record.expires_at,
            limits=payload.get("limits"),
            features=payload.get("features"),
        )
    except LicenseValidationError as e:
        return LicenseVerifyResponse(valid=False, reason=e.reason)


@router.get("", response_model=list[LicenseResponse])
async def list_licenses(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    """列出所有有效许可证。"""
    _require_superuser(current_user)

    records = list_active_licenses(db)
    return [
        LicenseResponse(
            id=r.id,
            license_key="",
            license_key_masked=r.license_key[:20] + "..." + r.license_key[-10:] if len(r.license_key) > 30 else "***",
            customer_name=r.customer_name,
            customer_email=r.customer_email,
            customer_company=r.customer_company,
            issued_at=r.issued_at,
            expires_at=r.expires_at,
            is_active=r.is_active,
            revoked_at=r.revoked_at,
            max_projects=r.max_projects,
            max_models=r.max_models,
            max_users=r.max_users,
            max_installations=r.max_installations,
            bound_domains=r.bound_domains,
            bound_ips=r.bound_ips,
        )
        for r in records
    ]


@router.post("/revoke")
async def revoke_license(
    license_key: str,
    reason: str = "",
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    """吊销许可证。"""
    _require_superuser(current_user)

    ok = revoke_license_key(db, license_key, reason)
    if not ok:
        raise HTTPException(status_code=404, detail="许可证未找到")
    return {"success": True, "message": "许可证已吊销"}
