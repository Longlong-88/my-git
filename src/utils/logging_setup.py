"""配置日志系统 — 向后兼容包装器。

优先使用企业级结构化日志 (src.core.structured_logging),
当不可用时降级到标准 logging 实现。

调用顺序:
  - ``setup_logging()``: 应用启动时调用一次
  - ``get_logger(name)``: 获取命名日志记录器
"""

import logging
import os
from logging.handlers import RotatingFileHandler


def _get_logging_config():
    """从 settings.yaml 读取日志配置 (降级路径)。"""
    try:
        from src.analysis.settings_loader import load_settings
        settings = load_settings()
        return settings.get("logging", {})
    except Exception:
        return {}


def setup_logging():
    """配置日志系统 — 优先使用结构化日志, 降级到标准日志。

    此函数被 dashboard 和 hook 入口点调用。
    当 API 通过 create_app() 启动时, 结构化日志已在 lifespan 中配置,
    此函数作为降级路径处理非 API 入口点 (Streamlit dashboard, CLI hooks)。
    """
    # 尝试使用企业级结构化日志
    try:
        from src.core.structured_logging import configure_structured_logging
        config = _get_logging_config()
        level = os.environ.get("COST_CONTROL_LOG_LEVEL", config.get("level", "INFO"))
        log_file = os.environ.get("COST_CONTROL_LOG_FILE", config.get("file", ""))
        if log_file:
            configure_structured_logging(level=level, output="both", log_file=log_file)
        else:
            configure_structured_logging(level=level, output="console")
        return
    except ImportError:
        pass  # 降级到标准日志

    # ── 降级路径: 标准 Python logging ─────────────────────────────────
    config = _get_logging_config()
    level_name = config.get("level", "INFO").upper()
    log_file = config.get("file", "data/cost_control.log")
    max_size_mb = config.get("max_size_mb", 10)
    backup_count = config.get("backup_count", 3)

    level = getattr(logging, level_name, logging.INFO)

    os.makedirs(os.path.dirname(log_file) or ".", exist_ok=True)

    root_logger = logging.getLogger("cost_control")
    root_logger.setLevel(level)

    if root_logger.handlers:
        return

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handler = RotatingFileHandler(
        log_file, maxBytes=max_size_mb * 1024 * 1024,
        backupCount=backup_count, encoding="utf-8",
    )
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.setLevel(logging.WARNING)
    root_logger.addHandler(console)

    root_logger.info("日志系统已初始化（级别=%s, 文件=%s）", level_name, log_file)


def get_logger(name: str) -> logging.Logger:
    """获取日志记录器 — 优先返回结构化日志器, 降级到标准日志。

    返回的对象始终是标准库 ``logging.Logger`` 实例。
    若结构化日志已配置, 则会包含 ``.audit()`` 方法。
    """
    # 尝试返回结构化日志器 (含 .audit() 方法)
    try:
        from src.core.structured_logging import get_structured_logger
        return get_structured_logger(name)
    except ImportError:
        pass

    # 降级: 标准 Logger
    if name.startswith("cost_control."):
        return logging.getLogger(name)
    return logging.getLogger(f"cost_control.{name}")
