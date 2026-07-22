"""组织与项目相关 Pydantic v2 schema — 请求/响应模型。

涵盖: 组织 CRUD / 成员管理 / 邀请流程 / 组织切换 / 项目 CRUD / 组织级成本汇总
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field

# ═══════════════════════════════════════════════════════════════════════════════
# 组织
# ═══════════════════════════════════════════════════════════════════════════════


class OrganizationCreate(BaseModel):
    """创建组织请求 — 任何认证用户可创建 (取决于 allow_user_creation 配置)。"""

    name: str = Field(
        ..., min_length=2, max_length=200,
        description="组织名称 (2-200 字符, 全局唯一)",
    )
    slug: str = Field(
        ..., min_length=2, max_length=100,
        pattern=r"^[a-z0-9][a-z0-9-]*[a-z0-9]$",
        description="组织唯一标识符 (URL 友好, 小写字母+数字+连字符)",
    )
    description: str | None = Field(
        None, max_length=2000, description="组织描述"
    )


class OrganizationUpdate(BaseModel):
    """更新组织请求 — 仅 admin 可操作。"""

    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=2000)
    is_active: bool | None = None


class OrganizationResponse(BaseModel):
    """组织响应 — 含成员/项目计数和当前用户角色。"""

    id: int
    name: str
    slug: str
    description: str | None = None
    is_active: bool = True
    member_count: int = 0
    project_count: int = 0
    role: str | None = None  # 当前用户在该组织的角色 (非成员为 None)
    created_at: datetime
    updated_at: datetime


# ═══════════════════════════════════════════════════════════════════════════════
# 成员
# ═══════════════════════════════════════════════════════════════════════════════


class OrganizationMemberResponse(BaseModel):
    """组织成员响应 — 含用户信息。"""

    id: int
    user_id: int
    email: str
    username: str
    role: str
    joined_at: datetime
    invited_by_email: str | None = None  # 邀请人邮箱 (通过邀请加入时)


class AddMemberRequest(BaseModel):
    """添加成员请求 — 直接添加已注册用户。

    支持两种方式指定目标用户:
      - user_id: 通过用户 ID 查找
      - email: 通过邮箱查找 (至少提供其一)
    """

    user_id: int | None = Field(None, ge=1, description="目标用户 ID")
    email: str | None = Field(None, description="目标用户邮箱 (与 user_id 二选一)")
    role: str = Field(
        "viewer", pattern=r"^(admin|manager|viewer)$",
        description="分配的角色",
    )

    def model_post_init(self, __context: object) -> None:
        """确保至少提供 user_id 或 email 之一。"""
        if self.user_id is None and not self.email:
            raise ValueError("必须提供 user_id 或 email")


class UpdateMemberRoleRequest(BaseModel):
    """更新成员角色请求。"""

    role: str = Field(
        ..., pattern=r"^(admin|manager|viewer)$",
        description="新角色",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 组织切换
# ═══════════════════════════════════════════════════════════════════════════════


class SwitchOrgRequest(BaseModel):
    """切换组织请求。"""

    org_id: int = Field(..., ge=1, description="要切换到的组织 ID")


class SwitchOrgResponse(BaseModel):
    """切换组织响应 — 返回包含新组织上下文的新 JWT 令牌对。"""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    org_id: int
    org_slug: str
    org_name: str
    role: str


# ═══════════════════════════════════════════════════════════════════════════════
# 邀请
# ═══════════════════════════════════════════════════════════════════════════════


class InvitationCreate(BaseModel):
    """创建邀请请求 — admin/manager 可操作。"""

    email: EmailStr = Field(..., description="被邀请人邮箱")
    role: str = Field(
        "viewer", pattern=r"^(admin|manager|viewer)$",
        description="邀请的角色",
    )


class InvitationAccept(BaseModel):
    """接受邀请请求 — 通过令牌验证。"""

    token: str = Field(
        ..., min_length=32, max_length=128,
        description="邀请令牌 (从邀请链接中获取)",
    )


class InvitationResponse(BaseModel):
    """邀请响应 — 含组织信息、状态和令牌 (仅在创建时返回令牌)。"""

    id: int
    org_id: int
    org_name: str
    email: str
    role: str
    token: str | None = None  # 仅在创建邀请时返回, 列表查询时不返回
    status: str
    invited_by_email: str | None = None
    accepted_by_email: str | None = None
    expires_at: datetime
    accepted_at: datetime | None = None
    created_at: datetime


# ═══════════════════════════════════════════════════════════════════════════════
# 项目
# ═══════════════════════════════════════════════════════════════════════════════


class ProjectCreateRequest(BaseModel):
    """创建项目请求 — admin/manager 可操作。"""

    name: str = Field(..., min_length=2, max_length=200, description="项目名称")
    slug: str = Field(
        ..., min_length=2, max_length=100,
        pattern=r"^[a-z0-9][a-z0-9-]*[a-z0-9]$",
        description="项目唯一标识符 (组织内唯一)",
    )
    description: str | None = Field(None, max_length=2000, description="项目描述")
    path: str | None = Field(None, max_length=500, description="项目文件系统路径")


class ProjectUpdateRequest(BaseModel):
    """更新项目请求。"""

    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=2000)
    path: str | None = Field(None, max_length=500)
    is_active: bool | None = None


class ProjectResponse(BaseModel):
    """项目响应。"""

    id: int
    org_id: int
    org_slug: str = ""
    name: str
    slug: str
    description: str | None = None
    path: str | None = None
    is_active: bool = True
    total_sessions: int = 0
    total_cost_rmb: float = 0.0
    created_by: int
    created_at: datetime
    updated_at: datetime


# ═══════════════════════════════════════════════════════════════════════════════
# 组织级成本汇总
# ═══════════════════════════════════════════════════════════════════════════════


class OrgBudgetSummary(BaseModel):
    """组织级预算汇总 — 包含当前组织的所有预算和总支出。"""

    org_id: int
    total_monthly_limit: float = 0.0
    total_current_spend: float = 0.0
    total_spend_pct: float = 0.0
    active_budget_count: int = 0
    highest_budget_status: str = "ok"  # ok | warning | critical
    budgets: list[dict] = Field(default_factory=list)  # 预算详情列表


class OrgDailySpendItem(BaseModel):
    """组织级每日支出项。"""

    date: date
    total_cost_rmb: float = 0.0
    api_cost_rmb: float = 0.0
    local_cost_rmb: float = 0.0
    session_count: int = 0
    token_count: int = 0


class OrgCostTrend(BaseModel):
    """组织级成本趋势响应。"""

    org_id: int
    days: int
    total_cost: float = 0.0
    avg_daily_cost: float = 0.0
    trend_pct: float = 0.0  # 趋势变化百分比（正数=增长，负数=下降）
    daily_data: list[OrgDailySpendItem] = Field(default_factory=list)
