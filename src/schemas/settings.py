"""Settings 管理 API 的 Pydantic v2 请求/响应模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ConfigSectionResponse(BaseModel):
    """Response for GET /api/v1/settings/{section}."""

    section: str
    data: dict
    hash: str = ""


class FullConfigResponse(BaseModel):
    """Response for GET /api/v1/settings — full config (secrets masked)."""

    env: str
    config: dict
    config_hash: str
    loaded_at: str


class ConfigReloadResponse(BaseModel):
    """Response for POST /api/v1/settings/reload."""

    success: bool
    config_hash: str
    changes_detected: bool
    sections_changed: list[str] = Field(default_factory=list)
    message: str = ""


class ConfigSaveVersionRequest(BaseModel):
    """Request body for POST /api/v1/settings/save-version."""

    comment: str = ""
    created_by: str = "api"


class SaveVersionResponse(BaseModel):
    """Response for POST /api/v1/settings/save-version."""

    version_id: int
    config_hash: str
    message: str = ""


class SettingsHistoryItem(BaseModel):
    """A single entry in the settings version history list."""

    id: int
    env: str = "dev"
    config_hash: str
    created_at: str
    created_by: str = ""
    comment: str = ""


class SettingsHistoryResponse(BaseModel):
    """Response for GET /api/v1/settings/history."""

    versions: list[SettingsHistoryItem]
    total: int


class ConfigRollbackRequest(BaseModel):
    """Request body for POST /api/v1/settings/rollback/{version_id}."""

    confirm: bool = True


class ConfigRollbackResponse(BaseModel):
    """Response for POST /api/v1/settings/rollback/{version_id}."""

    success: bool
    version_id: int
    previous_hash: str
    current_hash: str
    sections_changed: list[str] = Field(default_factory=list)
    message: str = ""


class ConfigSectionUpdateRequest(BaseModel):
    """Request body for PATCH /api/v1/settings/{section}."""

    data: dict = Field(..., description="Full section data to save")


class ConfigSectionSaveResponse(BaseModel):
    """Response for PATCH /api/v1/settings/{section}."""

    section: str
    success: bool
    config_hash: str
    message: str = ""
