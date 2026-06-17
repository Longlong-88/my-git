"""项目相关 Pydantic 模型。"""

from pydantic import BaseModel, Field


class ProjectItem(BaseModel):
    """Summary row for a tracked project."""

    project: str = Field(..., min_length=1, max_length=200, description="Project name")
    path: str | None = Field(None, max_length=500, description="Project root directory path")
    first_session: str | None = Field(None, description="ISO timestamp of first session")
    last_session: str | None = Field(None, description="ISO timestamp of most recent session")
    sessions: int = Field(0, ge=0, description="Total number of sessions")
    total_cost: float = Field(0.0, ge=0, description="Total cost in RMB")
    cost_saved: float = Field(0.0, ge=0, description="Estimated cost saved via optimizations")


class ProjectCreate(BaseModel):
    """Payload for creating a new project."""

    project: str = Field(..., min_length=1, max_length=200, description="Project name")
    path: str = Field("", max_length=500, description="Project root directory path")


class ProjectUpdate(BaseModel):
    """Payload for updating an existing project. All fields optional."""

    project: str | None = Field(None, min_length=1, max_length=200, description="New project name")
    path: str | None = Field(None, max_length=500, description="New project path")
