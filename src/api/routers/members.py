"""组织成员路由 — 成员管理与角色变更。

端点:
  - GET    /api/v1/organizations/{org_id}/members             列出成员
  - POST   /api/v1/organizations/{org_id}/members             添加成员
  - PATCH  /api/v1/organizations/{org_id}/members/{id}/role   更新成员角色
  - DELETE /api/v1/organizations/{org_id}/members/{id}        移除成员
  - POST   /api/v1/organizations/{org_id}/leave              离开组织
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user_with_org, get_session
from src.core.rate_limiter import rate_limit
from src.data.models.user import UserModel
from src.schemas.organizations import (
    AddMemberRequest,
    OrganizationMemberResponse,
    UpdateMemberRoleRequest,
)

router = APIRouter(prefix="/organizations")


@router.get(
    "/{org_id}/members",
    summary="列出组织成员",
)
async def api_list_members(
    org_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("members")),
) ->list[dict[str, Any]]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    return org_svc.list_members(session, current_user, org_id)


@router.post(
    "/{org_id}/members",
    response_model=OrganizationMemberResponse,
    status_code=201,
    summary="添加成员",
)
async def api_add_member(
    org_id: int,
    body: AddMemberRequest,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("members")),
) ->dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    member = org_svc.add_member(
        session, current_user, org_id,
        target_user_id=body.user_id, email=body.email, role=body.role,
    )
    from src.data.models.user import UserModel as UM
    user = session.query(UM).filter(UM.id == member.user_id).first()

    result: dict[str, Any] = {
        "id": member.id,
        "user_id": member.user_id,
        "email": user.email if user else "",
        "username": user.username if user else "",
        "role": member.role,
        "joined_at": member.joined_at,
        "invited_by_email": None,
    }
    return result


@router.patch(
    "/{org_id}/members/{member_id}/role",
    response_model=OrganizationMemberResponse,
    summary="更新成员角色",
)
async def api_update_member_role(
    org_id: int,
    member_id: int,
    body: UpdateMemberRoleRequest,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("members")),
) ->dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    member = org_svc.update_member_role(
        session, current_user, org_id, member_id, body.role,
    )
    from src.data.models.user import UserModel as UM
    user = session.query(UM).filter(UM.id == member.user_id).first()

    return {
        "id": member.id,
        "user_id": member.user_id,
        "email": user.email if user else "",
        "username": user.username if user else "",
        "role": member.role,
        "joined_at": member.joined_at,
        "invited_by_email": None,
    }


@router.delete(
    "/{org_id}/members/{member_id}",
    status_code=204,
    summary="移除成员",
)
async def api_remove_member(
    org_id: int,
    member_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("members")),
) ->None:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org_svc.remove_member(session, current_user, org_id, member_id)


@router.post(
    "/{org_id}/leave",
    status_code=200,
    summary="离开组织",
)
async def api_leave_organization(
    org_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("members")),
) ->dict[str, str]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org_svc.leave_organization(session, current_user, org_id)
    return {"detail": "已成功离开组织"}
