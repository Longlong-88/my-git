"""订阅相关 Pydantic Schema — 计划响应、订阅状态和许可证信息。"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PlanResponse(BaseModel):
    """订阅计划响应 — 公开的定价页信息。"""

    plan_id: str = Field(..., description="计划标识符 (free/pro/team/enterprise)")
    name: str = Field(..., description="计划名称 (中文)")
    name_en: str = Field(..., description="计划名称 (英文)")
    description: Optional[str] = Field(None, description="计划描述")
    monthly_price_rmb: float = Field(..., description="月付价格 (人民币)")
    annual_price_rmb: Optional[float] = Field(None, description="年付价格 (人民币)")
    currency: str = Field("CNY", description="货币代码")

    # 使用限制
    max_projects: int = Field(1, description="最大项目数 (-1=无限制)")
    max_models: int = Field(3, description="最大模型数")
    data_retention_days: int = Field(7, description="数据保留天数")
    max_members: int = Field(1, description="最大成员数")

    # 功能开关
    has_rbac: bool = False
    has_budget_approval: bool = False
    has_sso: bool = False
    has_private_deploy: bool = False
    has_sla: bool = False
    has_priority_support: bool = False
    has_advanced_reports: bool = False

    model_config = ConfigDict(from_attributes=True)


class SubscriptionResponse(BaseModel):
    """用户订阅响应。"""

    id: int
    plan_id: str
    plan_name: str = Field("", description="计划名称 (中文)")
    status: str = Field(..., description="active/past_due/canceled/expired/trialing")
    started_at: datetime
    current_period_start: datetime
    current_period_end: datetime
    trial_end: Optional[datetime] = None
    canceled_at: Optional[datetime] = None
    auto_renew: bool = True
    payment_provider: Optional[str] = None

    # 用量
    project_count: int = 0
    model_count: int = 0

    # 限额
    max_projects: int = 1
    max_models: int = 3
    data_retention_days: int = 7

    model_config = ConfigDict(from_attributes=True)


class LicenseGenerateRequest(BaseModel):
    """生成 License Key 请求。"""

    customer_name: str = Field(..., min_length=1, max_length=200)
    customer_email: str = Field(..., min_length=1, max_length=255)
    customer_company: Optional[str] = Field(None, max_length=200)
    expires_at: datetime = Field(..., description="过期时间 (UTC)")
    max_projects: int = Field(-1, description="最大项目数 (-1=无限制)")
    max_models: int = Field(-1)
    max_users: int = Field(-1)
    bound_domains: Optional[list[str]] = Field(None, description="允许绑定的域名")
    bound_ips: Optional[list[str]] = Field(None, description="允许的 IP/CIDR")
    max_installations: int = Field(1, ge=1)
    features: dict[str, bool] = Field(
        default_factory=lambda: {
            "rbac": True, "sso": False, "advanced_analytics": True,
            "auto_optimization": True, "api_access": True,
        }
    )


class LicenseVerifyRequest(BaseModel):
    """验证 License Key 请求。"""

    license_key: str = Field(..., min_length=1)
    current_domain: Optional[str] = None
    current_ip: Optional[str] = None


class LicenseResponse(BaseModel):
    """License Key 响应。"""

    id: int
    license_key: str = Field(..., description="JWT 许可证 (敏感，仅生成时返回完整)")
    license_key_masked: str = Field("", description="脱敏显示 (展示用)")
    customer_name: str
    customer_email: str
    customer_company: Optional[str] = None
    issued_at: datetime
    expires_at: datetime
    is_active: bool
    revoked_at: Optional[datetime] = None
    max_projects: int
    max_models: int
    max_users: int
    max_installations: int
    bound_domains: Optional[str] = None
    bound_ips: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class LicenseVerifyResponse(BaseModel):
    """License Key 验证结果。"""

    valid: bool
    reason: Optional[str] = Field(None, description="失败原因 (仅 valid=false 时)")
    customer_name: Optional[str] = None
    expires_at: Optional[datetime] = None
    limits: Optional[dict] = None
    features: Optional[dict] = None
