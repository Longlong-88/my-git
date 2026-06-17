"""数据访问层 — ORM 模型、引擎和仓库类。

导入此包以将所有 SQLAlchemy 模型注册到 Base.metadata。
"""

from src.data.base import Base
from src.data.engine import (
    create_engine_from_config,
    get_dialect_name,
    get_engine,
    get_session,
    reset_engine,
)
from src.data.models import *  # noqa: F401, F403 — register all models

__all__ = [
    "Base",
    "create_engine_from_config",
    "get_dialect_name",
    "get_engine",
    "get_session",
    "reset_engine",
]
