"""配置管理 API — 热重载、版本历史和回滚。

端点（顺序重要：具体路由在前，通配符 ``{section}`` 在后）：
  GET    /settings                — 完整配置（敏感信息已脱敏）
  GET    /settings/history        — 列出版本历史
  POST   /settings/reload         — 强制从磁盘重新加载
  POST   /settings/save-version   — 持久化版本快照
  POST   /settings/rollback/{id}  — 恢复到指定版本
  GET    /settings/{section}      — 单个配置节（通配符 — 放在最后）
"""

from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Depends, Path, Query

from src.api.dependencies import get_current_user, get_settings
from src.core.permissions import require_role
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.schemas.settings import (
    ConfigReloadResponse,
    ConfigRollbackRequest,
    ConfigRollbackResponse,
    ConfigSaveVersionRequest,
    ConfigSectionResponse,
    ConfigSectionSaveResponse,
    ConfigSectionUpdateRequest,
    FullConfigResponse,
    SaveVersionResponse,
    SettingsHistoryItem,
    SettingsHistoryResponse,
)

router = APIRouter()
logger = get_structured_logger("settings")


# ── Full config ──────────────────────────────────────────────────────────────


@router.get("/settings", response_model=FullConfigResponse, summary="Full config (secrets masked)")
async def get_full_config(service=Depends(get_settings), _user=Depends(get_current_user), _rate: None = Depends(rate_limit("settings_read"))):
    return FullConfigResponse(
        env=service.env,
        config=service.get_masked(),
        config_hash=service.config_hash,
        loaded_at=service.loaded_at,
    )


# ── History (MUST be before /{section} wildcard) ──────────────────────────────


@router.get(
    "/settings/history",
    response_model=SettingsHistoryResponse,
    summary="Config version history",
)
async def get_settings_history(limit: int = Query(20, ge=1, le=500), service=Depends(get_settings), _user=Depends(get_current_user), _rate: None = Depends(rate_limit("settings_read"))):
    versions = await service.list_versions(limit=limit)
    items = [
        SettingsHistoryItem(
            id=v.id,
            env=v.env,
            config_hash=v.config_hash or "",
            created_at=v.created_at,
            created_by=v.created_by,
            comment=v.comment,
        )
        for v in versions
    ]
    return SettingsHistoryResponse(versions=items, total=len(items))


# ── Reload ───────────────────────────────────────────────────────────────────


@router.post(
    "/settings/reload",
    response_model=ConfigReloadResponse,
    summary="Force config reload from disk",
)
async def reload_config(service=Depends(get_settings), _perm: None = Depends(require_role("admin")), _rate: None = Depends(rate_limit("settings_write"))):
    summary = await service.reload()
    logger.info("配置已重新加载（changes=%s, hash=%s）", summary["changes_detected"], service.config_hash)
    return ConfigReloadResponse(
        success=True,
        config_hash=service.config_hash,
        changes_detected=summary["changes_detected"],
        sections_changed=summary.get("sections_changed", []),
        message=(
            "Config reloaded successfully"
            if summary["changes_detected"]
            else "No changes detected"
        ),
    )


# ── Save version ─────────────────────────────────────────────────────────────


@router.post(
    "/settings/save-version",
    response_model=SaveVersionResponse,
    summary="Save config version snapshot",
)
async def save_settings_version(
    body: ConfigSaveVersionRequest = ConfigSaveVersionRequest(),
    service=Depends(get_settings),
    _perm: None = Depends(require_role("admin")),
    _rate: None = Depends(rate_limit("settings_write")),
):
    version_id = await service.save_version(comment=body.comment, created_by=body.created_by)
    if version_id < 0:
        return SaveVersionResponse(
            version_id=-1,
            config_hash="",
            message="Failed to save version (no database configured)",
        )
    return SaveVersionResponse(
        version_id=version_id,
        config_hash=service.config_hash,
        message=f"Version {version_id} saved",
    )


# ── Rollback ─────────────────────────────────────────────────────────────────


@router.post(
    "/settings/rollback/{version_id}",
    response_model=ConfigRollbackResponse,
    summary="Rollback to a specific version",
)
async def rollback_settings(
    version_id: int = Path(..., ge=1, le=2_147_483_647),
    body: ConfigRollbackRequest = ConfigRollbackRequest(),
    service=Depends(get_settings),
    _perm: None = Depends(require_role("admin")),
    _rate: None = Depends(rate_limit("settings_write")),
):
    # confirm 默认为 True（前端直接调用 POST 时无需显式确认）
    if not body.confirm:
        return ConfigRollbackResponse(
            success=False,
            version_id=version_id,
            previous_hash="",
            current_hash=service.config_hash,
            sections_changed=[],
            message="Set confirm=true to proceed with rollback",
        )
    result = await service.rollback(version_id)
    return ConfigRollbackResponse(
        success=result["success"],
        version_id=version_id,
        previous_hash=result.get("previous_hash", ""),
        current_hash=result.get("current_hash", service.config_hash),
        sections_changed=result.get("sections_changed", []),
        message=result.get("message", ""),
    )


# ── Update section ───────────────────────────────────────────────────────────


@router.patch(
    "/settings/{section}",
    response_model=ConfigSectionSaveResponse,
    summary="Update a single config section and persist to env YAML",
)
async def update_config_section(
    section: str,
    body: ConfigSectionUpdateRequest,
    service=Depends(get_settings),
    _perm: None = Depends(require_role("admin")),
    _rate: None = Depends(rate_limit("settings_write")),
):
    """Deep-merge *body.data* into *section*, write to env YAML, reload."""
    result = await service.update_section(section, body.data)
    logger.info("配置段已更新（section=%s, success=%s）", section, result["success"])
    return ConfigSectionSaveResponse(
        section=section,
        success=result["success"],
        config_hash=result["config_hash"],
        message=result["message"],
    )


# ── Section wildcard (KEEP LAST — catches all /settings/{section}) ───────────


@router.get(
    "/settings/{section}",
    response_model=ConfigSectionResponse,
    summary="Single config section",
)
async def get_config_section(section: str, service=Depends(get_settings), _user=Depends(get_current_user), _rate: None = Depends(rate_limit("settings_read"))):
    data = service.get(section)
    h = hashlib.sha256(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()[:12]
    return ConfigSectionResponse(section=section, data=data, hash=h)
