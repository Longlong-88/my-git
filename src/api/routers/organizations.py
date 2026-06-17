"""组织路由 — 组织的 CRUD 与切换操作。

端点:
  - POST   /api/v1/organizations                    创建组织
  - GET    /api/v1/organizations                    列出用户的组织
  - GET    /api/v1/organizations/{org_id}           获取组织详情
  - PATCH  /api/v1/organizations/{org_id}           更新组织
  - DELETE /api/v1/organizations/{org_id}           删除组织
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user, get_session
from src.core.rate_limiter import rate_limit
from src.data.models.user import UserModel
from src.schemas.organizations import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
)

router = APIRouter(prefix="/organizations")


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=201,
    summary="创建组织",
)
async def api_create_organization(
    body: OrganizationCreate,
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org = org_svc.create_organization(
        session, current_user,
        name=body.name, slug=body.slug, description=body.description,
    )
    return org_svc._build_org_response(session, org, current_user)


@router.get(
    "",
    summary="列出我的组织",
)
async def api_list_organizations(
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> list[dict[str, Any]]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    return org_svc.list_organizations(session, current_user)


@router.get(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="获取组织详情",
)
async def api_get_organization(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org = org_svc.get_organization(session, current_user, org_id)
    return org_svc._build_org_response(session, org, current_user)


@router.patch(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="更新组织",
)
async def api_update_organization(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    body: OrganizationUpdate,
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org = org_svc.update_organization(
        session, current_user, org_id,
        name=body.name,
        description=body.description,
        is_active=body.is_active,
    )
    return org_svc._build_org_response(session, org, current_user)


@router.delete(
    "/{org_id}",
    status_code=204,
    summary="删除组织",
)
async def api_delete_organization(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> None:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org_svc.delete_organization(session, current_user, org_id)
