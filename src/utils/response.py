"""Unified API response helpers.

Produces a consistent JSON envelope for every response::

    {"code": 200, "message": "success", "data": {...}}

Error responses follow the same shape with a non-2xx *code* and an
explanatory *message*.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class APIResponse(BaseModel):
    """Standard API response envelope."""

    code: int = 200
    message: str = "success"
    data: Any = None


class APIErrorResponse(BaseModel):
    """Standard API error envelope."""

    code: int
    message: str
    detail: dict | None = None


def success(data: Any = None, message: str = "success") -> dict:
    """Build a success (2xx) response dict."""
    return {"code": 200, "message": message, "data": data}


def created(data: Any = None, message: str = "created") -> dict:
    """Build a 201-created response dict."""
    return {"code": 201, "message": message, "data": data}


def error(code: int, message: str, detail: dict | None = None) -> dict:
    """Build an error (4xx/5xx) response dict."""
    body: dict = {"code": code, "message": message}
    if detail:
        body["detail"] = detail
    return body


def paginated(
    items: list, total: int, limit: int, offset: int, message: str = "success"
) -> dict:
    """Build a paginated success response."""
    return {
        "code": 200,
        "message": message,
        "data": {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        },
    }
