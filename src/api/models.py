"""重导出桥接模块 — 规范 schema 定义位于 ``src.schemas``。

从 ``src.api.models`` 的现有导入保持兼容，新代码应直接从 ``src.schemas`` 导入。
"""

from src.schemas import *  # noqa: F401, F403
