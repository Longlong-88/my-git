"""企业级结构化日志系统 — JSON 格式输出, 全链路追踪, 审计日志。

特性:
  - AUDIT 审计日志级别 (25, 介于 INFO 和 WARNING 之间)
  - JSON 结构化输出, 兼容 Loki / ELK / Datadog
  - contextvars 驱动的请求链路上下文 (request_id / trace_id / span_id)
  - 异步安全, 线程安全, 零侵入
  - 生产级性能 (惰性序列化, 避免热路径开销)

典型用法::

    from src.core.structured_logging import get_structured_logger, LogContext

    logger = get_structured_logger("api")
    logger.info("Request started", extra={"method": "GET", "path": "/api/v1/settings"})
    logger.audit("User deleted budget", extra={"budget_id": 42, "user": "admin"})

    with LogContext(trace_id="abc123", span_id="def456"):
        logger.info("This log inherits the trace/span context")
"""

from __future__ import annotations

import contextvars
import gzip
import json
import logging
import os
import random
import shutil
import time
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from typing import Any

# ── 自定义 AUDIT 审计日志级别 ──────────────────────────────────────────────────

AUDIT_LEVEL = 25
logging.addLevelName(AUDIT_LEVEL, "AUDIT")


def _audit_method(self: logging.Logger, message: str, *args: Any, **kwargs: Any) -> None:
    """Logger.audit() — 审计日志方法, 级别介于 INFO(20) 和 WARNING(30) 之间。

    审计日志用于记录合规/安全相关的关键操作:
      - 配置变更 / 版本回滚
      - 预算创建 / 删除 / 修改
      - 用户权限变更
      - 敏感数据访问
    """
    if self.isEnabledFor(AUDIT_LEVEL):
        self._log(AUDIT_LEVEL, message, args, **kwargs)


logging.Logger.audit = _audit_method  # type: ignore[attr-defined]
# ── 全局上下文 (contextvars — async/线程安全) ──────────────────────────────────

_request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default=""
)
_trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "trace_id", default=""
)
_span_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "span_id", default=""
)

_SENSITIVE_HEADERS = frozenset({
    "authorization", "cookie", "set-cookie", "x-api-key",
    "x-auth-token", "x-csrf-token", "proxy-authorization",
})


# ── 请求 ID / 追踪 ID 工具 ────────────────────────────────────────────────────


def generate_request_id() -> str:
    """生成时间排序的 UUID7 风格请求 ID。

    UUID7 格式 (RFC 9562):
      48 bits: Unix 毫秒时间戳
       4 bits: 版本号 (0x7)
      12 bits: 随机数
       2 bits: 变体 (0b10)
      62 bits: 随机数

    返回 36 字符的 RFC 格式 UUID 字符串。
    """
    timestamp_ms = int(time.time() * 1000)
    rand_bytes = random.randbytes(10)

    # 构造 16 字节 UUID
    uuid_bytes = bytearray(16)
    # 前 6 字节: 时间戳高 48 位
    uuid_bytes[0:6] = timestamp_ms.to_bytes(6, "big")
    # 字节 6-7: 版本 7 + 随机
    uuid_bytes[6] = 0x70 | (rand_bytes[0] & 0x0F)
    uuid_bytes[7] = rand_bytes[1]
    # 字节 8: 变体 0b10 + 随机
    uuid_bytes[8] = 0x80 | (rand_bytes[2] & 0x3F)
    # 字节 9-15: 剩余随机
    uuid_bytes[9:16] = rand_bytes[3:10]

    # RFC 格式: 00000000-0000-7000-8000-000000000000
    return (
        f"{uuid_bytes[0:4].hex()}-{uuid_bytes[4:6].hex()}"
        f"-{uuid_bytes[6:8].hex()}-{uuid_bytes[8:10].hex()}"
        f"-{uuid_bytes[10:16].hex()}"
    )


def generate_span_id() -> str:
    """生成 16 字符十六进制 Span ID (8 字节随机)。"""
    return random.randbytes(8).hex()


def generate_trace_id() -> str:
    """生成 32 字符十六进制 Trace ID (16 字节随机), 兼容 W3C Trace Context。"""
    return random.randbytes(16).hex()


# ── 上下文 getter / setter ────────────────────────────────────────────────────


def get_request_id() -> str:
    """获取当前协程/线程的请求 ID。未设置时返回空字符串。"""
    return _request_id_var.get()


def set_request_id(request_id: str) -> None:
    """设置当前协程的请求 ID。"""
    _request_id_var.set(request_id)


def get_trace_id() -> str:
    """获取当前协程的 Trace ID。"""
    return _trace_id_var.get()


def set_trace_id(trace_id: str) -> None:
    """设置当前协程的 Trace ID。"""
    _trace_id_var.set(trace_id)


def get_span_id() -> str:
    """获取当前协程的 Span ID。"""
    return _span_id_var.get()


def set_span_id(span_id: str) -> None:
    """设置当前协程的 Span ID。"""
    _span_id_var.set(span_id)


# ── 上下文管理器 ─────────────────────────────────────────────────────────────


class LogContext:
    """日志链路上下文管理器 — 注入 trace_id / span_id。

    用法::

        with LogContext(trace_id="abc", span_id="xyz"):
            logger.info("在追踪链路中记录日志")

    退出时自动恢复之前的上下文值。
    """

    def __init__(
        self,
        request_id: str | None = None,
        trace_id: str | None = None,
        span_id: str | None = None,
    ) -> None:
        self._new_request_id = request_id
        self._new_trace_id = trace_id
        self._new_span_id = span_id

        # 保存旧值用于退出时恢复
        self._old_request_id: str | None = None
        self._old_trace_id: str | None = None
        self._old_span_id: str | None = None

        # 记录哪些字段需要恢复
        self._tokens: dict[str, contextvars.Token[str]] = {}

    def __enter__(self) -> LogContext:
        if self._new_request_id is not None:
            self._tokens["request_id"] = _request_id_var.set(self._new_request_id)
        if self._new_trace_id is not None:
            self._tokens["trace_id"] = _trace_id_var.set(self._new_trace_id)
        if self._new_span_id is not None:
            self._tokens["span_id"] = _span_id_var.set(self._new_span_id)
        return self

    def __exit__(self, *args: Any) -> None:
        for var_name, token in self._tokens.items():
            if var_name == "request_id":
                _request_id_var.reset(token)
            elif var_name == "trace_id":
                _trace_id_var.reset(token)
            elif var_name == "span_id":
                _span_id_var.reset(token)


# ── JSON 结构化格式化器 ───────────────────────────────────────────────────────


class StructuredFormatter(logging.Formatter):
    """JSON 结构化日志格式化器 — 输出每行一条 JSON 记录。

    每条记录包含:
      - timestamp:      ISO 8601 UTC
      - level:          DEBUG | INFO | AUDIT | WARNING | ERROR | CRITICAL
      - logger:         日志记录器名
      - message:        格式化后的日志消息
      - request_id:     当前请求 ID (如有)
      - trace_id:       当前 Trace ID (如有)
      - span_id:        当前 Span ID (如有)
      - module/lineno:  代码位置 (可选, 生产环境可关闭)
      - extra 字段:     logger.info(..., extra={...}) 中的自定义字段

    性能说明:
      - ``include_location`` 默认关闭, 避免在生产环境中频繁调用
        ``sys._getframe()`` (约 5-10μs/次) 的开销。
      - 开发环境可手动开启以便调试。
    """

    def __init__(
        self,
        include_location: bool = False,
        indent: int | None = None,
        include_extra: bool = True,
    ) -> None:
        """初始化 JSON 格式化器。

        Args:
            include_location: 是否包含 module/lineno/function 定位信息
            indent: JSON 缩进级别, None = 紧凑单行, 2 = 可读多行
            include_extra: 是否包含 extra 字典中的自定义字段
        """
        super().__init__()
        self._include_location = include_location
        self._indent = indent
        self._include_extra = include_extra

    def format(self, record: logging.LogRecord) -> str:
        """将 LogRecord 转换为 JSON 字符串。"""
        log_entry: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # 全链路追踪 ID
        req_id = _request_id_var.get()
        if req_id:
            log_entry["request_id"] = req_id

        trace_id = _trace_id_var.get()
        if trace_id:
            log_entry["trace_id"] = trace_id

        span_id = _span_id_var.get()
        if span_id:
            log_entry["span_id"] = span_id

        # 代码位置 (默认关闭以提升性能)
        if self._include_location:
            log_entry["module"] = record.module
            log_entry["function"] = record.funcName
            log_entry["lineno"] = record.lineno

        # 异常信息
        exc_info = record.exc_info
        if isinstance(exc_info, bool) and exc_info:  # type: ignore[unreachable]
            import sys  # type: ignore[unreachable]
            exc_info = sys.exc_info()
        if exc_info and not isinstance(exc_info, bool) and exc_info[1] is not None:
            log_entry["exception"] = {
                "type": type(exc_info[1]).__name__,
                "message": str(exc_info[1]),
            }
        elif record.exc_text:
            log_entry["exception"] = {"message": record.exc_text}

        # Stack trace (仅 CRITICAL 级别)
        if record.stack_info:
            log_entry["stack_info"] = record.stack_info

        # 自定义 extra 字段
        if self._include_extra and record.__dict__.get("extra"):
            extra_data = record.__dict__["extra"]
            if isinstance(extra_data, dict):
                # 过滤掉内部字段和保留键
                for key, value in extra_data.items():
                    if key not in log_entry and not key.startswith("_"):
                        log_entry[key] = value

        # 合并非保留的 LogRecord 自定义属性
        for key, value in record.__dict__.items():
            if (
                key not in log_entry
                and not key.startswith("_")
                and key not in _STANDARD_RECORD_KEYS
                and isinstance(value, (str, int, float, bool, type(None)))
            ):
                log_entry[key] = value

        try:
            return json.dumps(log_entry, default=str, indent=self._indent, ensure_ascii=False)
        except (TypeError, ValueError):
            # 序列化失败时的兜底 — 保留核心字段
            fallback = {
                "timestamp": log_entry.get("timestamp"),
                "level": log_entry.get("level"),
                "logger": log_entry.get("logger"),
                "message": log_entry.get("message"),
                "serialization_error": True,
            }
            return json.dumps(fallback, ensure_ascii=False)


# LogRecord 标准属性集合 — format() 时从 extra 中排除这些键
_STANDARD_RECORD_KEYS: frozenset[str] = frozenset({
    "name", "msg", "args", "levelname", "levelno", "pathname",
    "filename", "module", "exc_info", "exc_text", "stack_info",
    "lineno", "funcName", "created", "msecs", "relativeCreated",
    "thread", "threadName", "processName", "process",
    "message", "asctime", "taskName",
})


# ── 日志器工厂 ────────────────────────────────────────────────────────────────


_structured_loggers: dict[str, logging.Logger] = {}
_configured: bool = False


def get_structured_logger(name: str) -> logging.Logger:
    """获取结构化日志记录器 (带审计方法)。

    Args:
        name: 模块名 (自动添加 ``cost_control.`` 前缀, 除非已有)

    Returns:
        配置了 JSON Handler 的 Logger 实例, 附带 ``.audit()`` 方法。
    """
    if not name.startswith("cost_control."):
        name = f"cost_control.{name}"

    if name in _structured_loggers:
        return _structured_loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)  # 由 handler 级别控制输出

    if not _configured:
        _setup_default_handler(logger)

    _structured_loggers[name] = logger
    return logger


def _setup_default_handler(logger: logging.Logger) -> None:
    """在根日志器上安装默认的 JSON Console Handler (仅首次)。"""
    global _configured
    _configured = True

    root = logging.getLogger("cost_control")
    # 清除旧 handler, 避免重复
    root.handlers.clear()

    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())

    # 根据环境决定日志级别
    log_level = os.environ.get("COST_CONTROL_LOG_LEVEL", "INFO").upper()
    handler.setLevel(getattr(logging, log_level, logging.INFO))

    root.addHandler(handler)
    root.setLevel(logging.DEBUG)


class GzipRotatingFileHandler(RotatingFileHandler):
    """RotatingFileHandler that compresses rotated log files with gzip.

    When a log file is rotated (e.g., app.log.1), it is compressed to
    app.log.1.gz and the original rotated file is removed.
    """

    def __init__(
        self,
        filename: str,
        mode: str = "a",
        maxBytes: int = 0,
        backupCount: int = 0,
        encoding: str | None = None,
        delay: bool = False,
    ) -> None:
        super().__init__(filename, mode, maxBytes, backupCount, encoding, delay)

    def rotation_filename(self, default_name: str) -> str:
        return default_name + ".gz"

    def rotate(self, source: str, dest: str) -> None:
        with open(source, "rb") as f_in, gzip.open(dest, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        os.remove(source)


def configure_structured_logging(
    level: str = "INFO",
    output: str = "console",
    log_file: str | None = None,
    include_location: bool = False,
    compress_backups: bool = True,
) -> None:
    """全局配置结构化日志系统。

    Args:
        level: 日志级别 (DEBUG / INFO / AUDIT / WARNING / ERROR)
        output: 输出目标 ("console" | "file" | "both")
        log_file: 输出文件路径 (output=file 或 both 时必需)
        include_location: 是否包含 module/function/lineno
    """
    root = logging.getLogger("cost_control")
    root.handlers.clear()

    log_level = getattr(logging, level.upper(), logging.INFO)
    formatter = StructuredFormatter(include_location=include_location)

    if output in ("console", "both"):
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(log_level)
        root.addHandler(console_handler)

    if output in ("file", "both") and log_file:
        os.makedirs(os.path.dirname(log_file) or ".", exist_ok=True)
        handler_cls = GzipRotatingFileHandler if compress_backups else RotatingFileHandler
        file_handler = handler_cls(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(log_level)
        root.addHandler(file_handler)

    root.setLevel(logging.DEBUG)
    root.info("Structured logging configured (level=%s, output=%s)", level, output)
