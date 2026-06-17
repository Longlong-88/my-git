"""API 层异常重导出 — 所有领域异常定义在 ``src.core.exceptions`` 中。

从 ``src.api.exceptions`` 的现有导入保持兼容，无需修改。
"""

from __future__ import annotations

from src.core.exceptions import (  # noqa: F401  — re-export for backward compatibility
    AppException,
    AuthenticationError,
    ConflictError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ServiceUnavailableError,
    ValidationError,
)
