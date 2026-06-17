"""组织项目路由 — 组织级别的项目 CRUD。

端点:
  - POST   /api/v1/organizations/{org_id}/projects             创建项目
  - GET    /api/v1/organizations/{org_id}/projects             列出项目
  - GET    /api/v1/organizations/{org_id}/projects/{proj_id}   获取项目
  - PATCH  /api/v1/organizations/{org_id}/projects/{proj_id}   更新项目
  - DELETE /api/v1/organizations/{org_id}/projects/{proj_id}   删除项目
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user_with_org, get_session
from src.core.rate_limiter import rate_limit
from src.data.models.user import UserModel
from src.schemas.organizations import (
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)

router = APIRouter(prefix="/organizations")


def _build_project_response(project, org_slug: str = "") -> dict[str, Any]:
    """构建项目响应字典。"""
    return {
        "id": project.id,
        "org_id": project.org_id,
        "org_slug": org_slug,
        "name": project.name,
        "slug": project.slug,
        "description": project.description,
        "path": project.path,
        "is_active": project.is_active,
        "total_sessions": project.total_sessions,
        "total_cost_rmb": project.total_cost_rmb,
        "created_by": project.created_by,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }


@router.post(
    "/{org_id}/projects",
    response_model=ProjectResponse,
    status_code=201,
    summary="创建项目",
)
async def api_create_project(
    org_id: int,
    body: ProjectCreateRequest,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) ->dict[str, Any]:
    from src.data.models.organization import OrganizationModel
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    project = org_svc.create_project(
        session, current_user, org_id,
        name=body.name, slug=body.slug,
        description=body.description, path=body.path,
    )
    org = session.query(OrganizationModel).filter(
        OrganizationModel.id == org_id,
    ).first()
    return _build_project_response(project, org.slug if org else "")


@router.get(
    "/{org_id}/projects",
    summary="列出项目",
)
async def api_list_projects(
    org_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) ->list[dict[str, Any]]:
    from src.data.models.organization import OrganizationModel
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    projects = org_svc.list_projects(session, current_user, org_id)

    org = session.query(OrganizationModel).filter(
        OrganizationModel.id == org_id,
    ).first()
    org_slug = org.slug if org else ""

    return [_build_project_response(p, org_slug) for p in projects]


@router.get(
    "/{org_id}/projects/{project_id}",
    response_model=ProjectResponse,
    summary="获取项目详情",
)
async def api_get_project(
    org_id: int,
    project_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) ->dict[str, Any]:
    from src.data.models.organization import OrganizationModel
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    project = org_svc.get_project(session, current_user, org_id, project_id)

    org = session.query(OrganizationModel).filter(
        OrganizationModel.id == org_id,
    ).first()
    return _build_project_response(project, org.slug if org else "")


@router.patch(
    "/{org_id}/projects/{project_id}",
    response_model=ProjectResponse,
    summary="更新项目",
)
async def api_update_project(
    org_id: int,
    project_id: int,
    body: ProjectUpdateRequest,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) ->dict[str, Any]:
    from src.data.models.organization import OrganizationModel
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    project = org_svc.update_project(
        session, current_user, org_id, project_id,
        name=body.name,
        description=body.description,
        path=body.path,
        is_active=body.is_active,
    )
    org = session.query(OrganizationModel).filter(
        OrganizationModel.id == org_id,
    ).first()
    return _build_project_response(project, org.slug if org else "")


@router.delete(
    "/{org_id}/projects/{project_id}",
    status_code=204,
    summary="删除项目",
)
async def api_delete_project(
    org_id: int,
    project_id: int,
    current_user: UserModel = Depends(get_current_user_with_org),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) ->None:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org_svc.delete_project(session, current_user, org_id, project_id)
