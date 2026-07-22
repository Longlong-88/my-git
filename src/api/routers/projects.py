"""项目端点：汇总、详情和 CRUD。"""

import math

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError

from src.api.dependencies import get_db
from src.core.cache import get_cache_manager
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.data.queries import get_distinct_projects, get_project_summaries
from src.schemas import ProjectCreate, ProjectItem, ProjectUpdate

router = APIRouter()
logger = get_structured_logger("projects")


def _invalidate_project_cache() -> None:
    """Invalidate the project list cache so the next read picks up changes."""
    get_cache_manager().delete("projects:list")


@router.get("/projects", response_model=list[ProjectItem])
def api_projects(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("projects"))):
    def _compute():
        df = get_project_summaries(db)
        if df.empty:
            return []
        # Pandas stores SQL NULL as NaN; replace with None for Pydantic validation.
        return [
            ProjectItem(**{k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in row.items()})  # type: ignore[arg-type]
            for row in df.to_dict("records")
        ]

    return get_cache_manager().get_or_set("projects:list", _compute, ttl=120)


@router.get("/projects/names", response_model=list[str])
def api_project_names(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("projects"))):
    """Return distinct project names for dropdown filters."""
    return get_distinct_projects(db)


@router.get("/projects/{name}", response_model=ProjectItem)
def api_project_detail(name: str, db: Database = Depends(get_db), _rate: None = Depends(rate_limit("projects"))):
    row = db.fetch_one(
        "SELECT * FROM project_tracking WHERE project_name = ?", (name,)
    )
    if row is None:
        logger.warning("项目未找到（name=%s）", name)
        raise HTTPException(status_code=404, detail=f"项目 '{name}' 未找到")
    return ProjectItem(
        project=row["project_name"],
        path=row["project_path"],
        first_session=row["first_session"],
        last_session=row["last_session"],
        sessions=row["total_sessions"],
        total_cost=row["total_cost_rmb"] or 0.0,
        cost_saved=row["estimated_cost_saved_rmb"] or 0.0,
    )


@router.post("/projects", response_model=ProjectItem, status_code=201)
def api_project_create(body: ProjectCreate, db: Database = Depends(get_db),
                        _rate: None = Depends(rate_limit("projects"))):
    """手动创建项目。"""
    ok = db.insert_project(body.project, body.path)
    if not ok:
        raise HTTPException(status_code=409, detail=f"项目 '{body.project}' 已存在")
    _invalidate_project_cache()
    logger.info("项目已创建（name=%s）", body.project)
    return ProjectItem(
        project=body.project, path=body.path,
        first_session=None, last_session=None,
        sessions=0, total_cost=0.0, cost_saved=0.0,
    )


@router.put("/projects/{name}", response_model=ProjectItem)
def api_project_update(name: str, body: ProjectUpdate,
                        db: Database = Depends(get_db),
                        _rate: None = Depends(rate_limit("projects"))):
    """更新项目名称或路径。"""
    try:
        ok = db.update_project(name, new_name=body.project, new_path=body.path)
    except IntegrityError:
        raise HTTPException(
            status_code=409,
            detail=f"项目名称 '{body.project}' 已存在",
        ) from None
    if not ok:
        raise HTTPException(status_code=404, detail=f"项目 '{name}' 未找到")
    _invalidate_project_cache()
    logger.info("项目已更新（name=%s -> %s）", name, body.project or name)
    new_name = body.project or name
    return api_project_detail(new_name, db)


@router.delete("/projects/{name}", status_code=200)
def api_project_delete(name: str, db: Database = Depends(get_db),
                        _rate: None = Depends(rate_limit("projects"))):
    """删除项目（不删除关联会话数据）。"""
    ok = db.delete_project(name)
    if not ok:
        raise HTTPException(status_code=404, detail=f"项目 '{name}' 未找到")
    _invalidate_project_cache()
    logger.info("项目已删除（name=%s）", name)
    return {"message": f"Project '{name}' deleted"}
