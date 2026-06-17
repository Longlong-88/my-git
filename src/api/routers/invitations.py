"""邀请路由 — 组织邀请的创建、接受与撤销。

端点:
  - GET    /api/v1/organizations/{org_id}/invitations    列出组织邀请
  - POST   /api/v1/organizations/{org_id}/invitations    创建邀请
  - DELETE /api/v1/organizations/{org_id}/invitations/{id}  撤销邀请
  - POST   /api/v1/invitations/accept                    接受邀请
  - GET    /api/v1/invitations/pending                   当前用户待处理邀请
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user, get_current_user_with_org, get_session
from src.core.rate_limiter import rate_limit
from src.data.models.user import UserModel
from src.schemas.organizations import (
    InvitationAccept,
    InvitationCreate,
    InvitationResponse,
)

router = APIRouter()


def _build_invitation_response(inv, session: Session) -> dict[str, Any]:
    """构建邀请响应字典。"""
    from src.data.models.user import UserModel as UM

    inviter = session.query(UM).filter(UM.id == inv.invited_by).first()
    acceptor = None
    if inv.accepted_by:
        acceptor = session.query(UM).filter(UM.id == inv.accepted_by).first()

    return {
        "id": inv.id,
        "org_id": inv.org_id,
        "org_name": "",
        "email": inv.email,
        "role": inv.role,
        "token": getattr(inv, "token", None),
        "status": inv.status,
        "invited_by_email": inviter.email if inviter else None,
        "accepted_by_email": acceptor.email if acceptor else None,
        "expires_at": inv.expires_at,
        "accepted_at": inv.accepted_at,
        "created_at": inv.created_at,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# 组织邀请管理
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/organizations/{org_id}/invitations",
    summary="列出组织邀请",
)
async def api_list_invitations(
    org_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("invitations")),
) ->list[dict[str, Any]]:
    from src.data.models.organization import OrganizationModel
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org = session.query(OrganizationModel).filter(
        OrganizationModel.id == org_id,
    ).first()

    invitations = org_svc.list_invitations(session, current_user, org_id)
    result = []
    for inv in invitations:
        d = _build_invitation_response(inv, session)
        d["org_name"] = org.name if org else ""
        d["token"] = None  # 列表查询不返回令牌
        result.append(d)
    return result


@router.post(
    "/organizations/{org_id}/invitations",
    response_model=InvitationResponse,
    status_code=201,
    summary="创建邀请",
)
async def api_create_invitation(
    org_id: int,
    body: InvitationCreate,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("invitations")),
) ->dict[str, Any]:
    from src.data.models.organization import OrganizationModel
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    inv = org_svc.create_invitation(
        session, current_user, org_id,
        email=body.email, role=body.role,
    )
    org = session.query(OrganizationModel).filter(
        OrganizationModel.id == org_id,
    ).first()
    d = _build_invitation_response(inv, session)
    d["org_name"] = org.name if org else ""
    return d


@router.delete(
    "/organizations/{org_id}/invitations/{invitation_id}",
    status_code=204,
    summary="撤销邀请",
)
async def api_revoke_invitation(
    org_id: int,
    invitation_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("invitations")),
) ->None:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org_svc.revoke_invitation(session, current_user, org_id, invitation_id)


# ═══════════════════════════════════════════════════════════════════════════════
# 邀请接受 (非组织特定)
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/invitations/accept",
    status_code=200,
    summary="接受邀请",
    description="通过邀请令牌加入组织。令牌从邀请邮件/链接中获取。",
)
async def api_accept_invitation(
    body: InvitationAccept,
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("invitations")),
) ->dict[str, str]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org_svc.accept_invitation(session, current_user, body.token)
    return {"detail": "已成功加入组织"}


@router.get(
    "/invitations/pending",
    summary="待处理邀请",
    description="列出当前用户收到的所有待处理邀请。",
)
async def api_pending_invitations(
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("invitations")),
) ->list[dict[str, Any]]:
    from src.data.models.organization import OrganizationModel
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    invitations = org_svc.list_pending_invitations(session, current_user)

    result = []
    for inv in invitations:
        d = _build_invitation_response(inv, session)
        org = session.query(OrganizationModel).filter(
            OrganizationModel.id == inv.org_id,
        ).first()
        d["org_name"] = org.name if org else ""
        result.append(d)
    return result
