"""核心应用异常层次结构。

所有领域异常继承自 :class:`AppException`。API 层重导出这些类，以保持现有导入路径有效。
"""

from __future__ import annotations


class AppException(Exception):
    """Base for all application-level exceptions."""

    status_code: int = 500
    code: str = "INTERNAL_ERROR"

    def __init__(self, message: str = "", detail: dict | None = None) -> None:
        super().__init__(message)
        self.message = message or self.__class__.__doc__ or "内部服务器错误"
        self.detail = detail or {}


class AuthenticationError(AppException):
    """Authentication is required but missing or invalid."""

    status_code = 401
    code = "AUTH_REQUIRED"


class PermissionDeniedError(AppException):
    """Authenticated but not authorised for this resource."""

    status_code = 403
    code = "PERMISSION_DENIED"


class ResourceNotFoundError(AppException):
    """Requested resource does not exist."""

    status_code = 404
    code = "NOT_FOUND"


class ValidationError(AppException):
    """Request payload or parameters failed validation."""

    status_code = 422
    code = "VALIDATION_ERROR"


class ConflictError(AppException):
    """Request conflicts with current server state (e.g. duplicate)."""

    status_code = 409
    code = "CONFLICT"


class ServiceUnavailableError(AppException):
    """A downstream dependency is temporarily unavailable."""

    status_code = 503
    code = "SERVICE_UNAVAILABLE"
