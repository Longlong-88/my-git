"""许可证服务 — License Key 生成、验证和吊销。

用于私有化部署场景 (方案 B):
    许可证采用 JWT (RS256) 签名，包含以下声明:
        - sub: 客户标识 (customer_name@customer_email)
        - iat: 颁发时间
        - exp: 过期时间
        - limits: {max_projects, max_models, max_users}
        - features: {rbac, sso, advanced_analytics, ...}
        - bindings: {domains: [...], ips: [...], max_installations: N}
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.data.models.license_key import LicenseKeyModel

if TYPE_CHECKING:
    pass


# KSV (Key-Sign-Verify) — 使用 JWT RS256 算法
_DEFAULT_ALGORITHM = "RS256"


class LicenseValidationError(Exception):
    """许可证验证失败 — 包含具体失败原因。"""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"许可证无效: {reason}")


# ── License Key 生成 ──────────────────────────────────────────────────────────


def generate_license_key(
    private_key_pem: str,
    customer_name: str,
    customer_email: str,
    expires_at: datetime,
    max_projects: int = -1,
    max_models: int = -1,
    max_users: int = -1,
    bound_domains: list[str] | None = None,
    bound_ips: list[str] | None = None,
    max_installations: int = 1,
    features: dict[str, bool] | None = None,
) -> str:
    """生成 JWT 格式的 License Key。

    Args:
        private_key_pem: RS256 私钥 (PEM 格式)
        customer_name: 客户名称
        customer_email: 客户邮箱
        expires_at: 过期时间
        max_projects: 最大项目数 (-1=无限制)
        max_models: 最大模型数
        max_users: 最大用户数
        bound_domains: 允许绑定的域名列表
        bound_ips: 允许绑定的 IP/CIDR 列表
        max_installations: 最大安装实例数
        features: 功能开关字典

    Returns:
        JWT 字符串 (可作为 License Key)
    """
    if features is None:
        features = {
            "rbac": True,
            "sso": False,
            "advanced_analytics": True,
            "auto_optimization": True,
            "api_access": True,
        }

    now = datetime.now(timezone.utc)
    payload = {
        "sub": f"{customer_name} <{customer_email}>",
        "iat": now,
        "exp": expires_at,
        "limits": {
            "max_projects": max_projects,
            "max_models": max_models,
            "max_users": max_users,
            "max_installations": max_installations,
        },
        "features": features,
        "bindings": {
            "domains": bound_domains or [],
            "ips": bound_ips or [],
        },
    }
    return jwt.encode(payload, private_key_pem, algorithm=_DEFAULT_ALGORITHM)


def store_license_key(
    db: Session,
    license_key: str,
    customer_name: str,
    customer_email: str,
    customer_company: str | None,
    expires_at: datetime,
    max_projects: int = -1,
    max_models: int = -1,
    max_users: int = -1,
    bound_domains: list[str] | None = None,
    bound_ips: list[str] | None = None,
    max_installations: int = 1,
    features: dict[str, bool] | None = None,
) -> LicenseKeyModel:
    """将 License Key 存储到数据库。

    同时解析 JWT payload 中的 features 用于数据库查询过滤。
    """
    if features is None:
        features = {}

    record = LicenseKeyModel(
        license_key=license_key,
        customer_name=customer_name,
        customer_email=customer_email,
        customer_company=customer_company,
        expires_at=expires_at,
        max_projects=max_projects,
        max_models=max_models,
        max_users=max_users,
        bound_domains=json.dumps(bound_domains) if bound_domains else None,
        bound_ips=json.dumps(bound_ips) if bound_ips else None,
        max_installations=max_installations,
        has_advanced_analytics=features.get("advanced_analytics", True),
        has_auto_optimization=features.get("auto_optimization", True),
        has_rbac=features.get("rbac", True),
        has_sso=features.get("sso", False),
        has_api_access=features.get("api_access", True),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


# ── License Key 验证 ──────────────────────────────────────────────────────────


def verify_license_key(
    public_key_pem: str,
    license_key: str,
    current_domain: str | None = None,
    current_ip: str | None = None,
) -> dict:
    """验证 License Key 的有效性。

    验证步骤:
        1. JWT 签名验证 (RS256)
        2. 过期时间检查
        3. 域名/IP 绑定检查 (如配置)
        4. 数据库吊销状态检查 (如传入 db)

    Args:
        public_key_pem: RS256 公钥 (PEM 格式)
        license_key: JWT License Key 字符串
        current_domain: 当前部署域名 (用于绑定检查)
        current_ip: 当前服务器 IP (用于绑定检查)

    Returns:
        解析后的 payload 字典 (含 limits/features/bindings)

    Raises:
        LicenseValidationError: 验证失败
    """
    try:
        payload = jwt.decode(license_key, public_key_pem, algorithms=[_DEFAULT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise LicenseValidationError("许可证已过期") from None
    except jwt.InvalidSignatureError:
        raise LicenseValidationError("许可证签名无效 — 密钥被篡改") from None
    except jwt.InvalidTokenError as e:
        raise LicenseValidationError(f"许可证格式无效: {e}") from None

    # 检查域名绑定
    bound_domains: list[str] = payload.get("bindings", {}).get("domains", [])
    if bound_domains and current_domain:
        if current_domain not in bound_domains:
            raise LicenseValidationError(
                f"域名 '{current_domain}' 未在许可证绑定列表中"
            )

    # 检查 IP 绑定
    bound_ips: list[str] = payload.get("bindings", {}).get("ips", [])
    if bound_ips and current_ip:
        if not _ip_in_cidr_list(current_ip, bound_ips):
            raise LicenseValidationError(
                f"IP '{current_ip}' 未在许可证绑定范围内"
            )

    return payload


def verify_license_from_db(
    db: Session,
    public_key_pem: str,
    license_key: str,
    current_domain: str | None = None,
    current_ip: str | None = None,
) -> LicenseKeyModel:
    """从数据库验证 License Key — 额外检查吊销状态。"""
    # 先验证 JWT
    payload = verify_license_key(public_key_pem, license_key, current_domain, current_ip)

    # 检查数据库记录
    record = db.scalar(
        select(LicenseKeyModel).where(
            LicenseKeyModel.license_key == license_key,
            LicenseKeyModel.is_active == True,
        )
    )

    if not record:
        raise LicenseValidationError("许可证未在数据库中注册或已被吊销")

    return record


def revoke_license_key(db: Session, license_key: str, reason: str = "") -> bool:
    """吊销许可证 — 设置 is_active=False 并记录原因。"""
    record = db.scalar(
        select(LicenseKeyModel).where(
            LicenseKeyModel.license_key == license_key
        )
    )
    if not record:
        return False

    record.is_active = False
    record.revoked_at = datetime.now(timezone.utc)
    record.revoke_reason = reason or "手动吊销"
    db.commit()
    return True


def list_active_licenses(db: Session) -> list[LicenseKeyModel]:
    """列出所有有效许可证。"""
    return list(
        db.scalars(
            select(LicenseKeyModel)
            .where(LicenseKeyModel.is_active == True)
            .order_by(LicenseKeyModel.expires_at.desc())
        ).all()
    )


# ── 内部辅助 ──────────────────────────────────────────────────────────────────


def _ip_in_cidr_list(ip: str, cidrs: list[str]) -> bool:
    """检查 IP 是否在 CIDR 列表中。"""
    import ipaddress

    try:
        addr = ipaddress.ip_address(ip)
        for cidr in cidrs:
            if addr in ipaddress.ip_network(cidr, strict=False):
                return True
    except ValueError:
        return False
    return False
