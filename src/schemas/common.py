"""共享 Pydantic 模型：分页、通用消息、基础类型。"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Query
from pydantic import BaseModel, Field


@dataclass
class PaginationParams:
    """Reusable pagination dependency for query parameters."""

    limit: int = Query(50, ge=1, le=500, description="Maximum items per page")
    offset: int = Query(0, ge=0, description="Number of items to skip")


@dataclass
class PaginatedResponse[T]:
    """Generic paginated wrapper (used as a type annotation, not for FastAPI)."""

    items: list[T]
    total: int
    limit: int
    offset: int


class MessageResponse(BaseModel):
    """Simple message-only response body."""

    detail: str = Field(..., min_length=1, description="Response message text")
