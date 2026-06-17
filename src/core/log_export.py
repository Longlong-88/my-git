"""日志导出器 — 异步批量推送到外部日志平台 (Loki / ELK / 自定义)。

提供三种导出器:

  - ``LokiExporter``: Grafana Loki Push API (application/json)
  - ``ElasticsearchExporter``: Elasticsearch _bulk API (NDJSON)
  - ``BatchLogHandler``: 标准库 logging.Handler, 异步批量发送到任意导出器

典型用法 (Loki)::

    from src.core.log_export import LokiExporter, BatchLogHandler

    loki = LokiExporter(endpoint="http://loki:3100", labels={"app": "cost-control"})
    handler = BatchLogHandler(exporter=loki, batch_size=50, flush_interval=5)
    logging.getLogger("cost_control").addHandler(handler)

配置参考 (.env):
  - ``LOG_EXPORT_TARGET``: loki | elasticsearch | none (默认 none)
  - ``LOG_EXPORT_ENDPOINT``: 目标地址
  - ``LOG_EXPORT_BATCH_SIZE``: 批量大小 (默认 50)
  - ``LOG_EXPORT_FLUSH_INTERVAL``: 刷新间隔秒 (默认 5)
  - ``LOG_EXPORT_USERNAME`` / ``LOG_EXPORT_PASSWORD``: 认证凭据
"""

from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
from abc import ABC, abstractmethod
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

# ── 日志记录格式规范 ─────────────────────────────────────────────────────────

class LogRecordSchema:
    """定义导出到外部平台的日志记录格式 — 每条记录包含以下字段:

    - timestamp:      ISO 8601 UTC
    - level:          DEBUG / INFO / AUDIT / WARNING / ERROR / CRITICAL
    - service:        服务名 (固定 "cost-control-expert")
    - message:        日志消息
    - request_id:     请求 ID (如有)
    - trace_id:       Trace ID (如有)
    - span_id:        Span ID (如有)
    - extra:          自定义字段字典
    """

    SERVICE_NAME = "cost-control-expert"

    @staticmethod
    def from_record(record: str) -> dict[str, Any]:
        """将 JSON 字符串日志记录解析为规范格式。"""
        try:
            parsed = json.loads(record)
        except json.JSONDecodeError:
            return {
                "timestamp": "1970-01-01T00:00:00Z",
                "level": "ERROR",
                "service": LogRecordSchema.SERVICE_NAME,
                "message": record,
            }

        return {
            "timestamp": parsed.get("timestamp", ""),
            "level": parsed.get("level", "INFO"),
            "service": LogRecordSchema.SERVICE_NAME,
            "message": parsed.get("message", ""),
            "request_id": parsed.get("request_id", ""),
            "trace_id": parsed.get("trace_id", ""),
            "span_id": parsed.get("span_id", ""),
            "extra": {
                k: v for k, v in parsed.items()
                if k not in ("timestamp", "level", "service", "message",
                             "request_id", "trace_id", "span_id")
            },
        }


# ── 抽象导出器 ───────────────────────────────────────────────────────────────


class LogExporter(ABC):
    """异步日志导出器基类。

    子类必须实现 ``_send_batch(records)`` 方法,
    接收 JSON 字符串列表并发送到目标平台。
    """

    @abstractmethod
    def _send_batch(self, records: list[str]) -> int:
        """发送一批日志记录到目标平台。

        Args:
            records: JSON 字符串列表, 每条是一条日志

        Returns:
            成功发送的记录数, 返回 0 表示发送失败
        """
        ...

    def send(self, records: list[str]) -> int:
        """公共发送接口 (同步包装, 子类可覆写为异步)。"""
        if not records:
            return 0
        try:
            return self._send_batch(records)
        except Exception:
            # 日志导出失败不应影响主业务
            return 0


# ── Grafana Loki 导出器 ──────────────────────────────────────────────────────


class LokiExporter(LogExporter):
    """Grafana Loki Push API 导出器。

    Loki 推送格式 (HTTP POST)::

        {
          "streams": [
            {
              "stream": {"app": "cost-control", "env": "dev"},
              "values": [
                ["<unix_nano>", "<log_line>"],
                ...
              ]
            }
          ]
        }

    参考: https://grafana.com/docs/loki/latest/reference/api/#push-log-entries-to-loki
    """

    def __init__(
        self,
        endpoint: str,
        labels: dict[str, str] | None = None,
        username: str | None = None,
        password: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        """初始化 Loki 导出器。

        Args:
            endpoint: Loki Push API URL (如 http://loki:3100/loki/api/v1/push)
            labels: 附加的 Loki 标签 (如 {"app": "cost-control", "env": "prod"})
            username: Basic Auth 用户名 (可选)
            password: Basic Auth 密码 (可选)
            timeout: HTTP 请求超时 (秒)
        """
        self._endpoint = endpoint.rstrip("/")
        self._labels = labels or {}
        self._username = username
        self._password = password
        self._timeout = timeout

    def _send_batch(self, records: list[str]) -> int:
        """将记录格式化为 Loki push 格式并发送。"""
        values: list[tuple[str, str]] = []
        now_ns = str(int(time.time() * 1_000_000_000))

        for record in records:
            values.append((now_ns, record))

        payload = json.dumps({
            "streams": [{
                "stream": self._labels,
                "values": values,
            }],
        }, ensure_ascii=False)

        return self._http_post(payload) if values else 0

    def _http_post(self, payload: str) -> int:
        """执行 HTTP POST, 返回成功状态 (1 或 0)。"""
        try:
            data = payload.encode("utf-8")
            req = Request(
                self._endpoint,
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(len(data)),
                },
                method="POST",
            )
            if self._username and self._password:
                import base64
                credentials = base64.b64encode(
                    f"{self._username}:{self._password}".encode()
                ).decode()
                req.add_header("Authorization", f"Basic {credentials}")

            with urlopen(req, timeout=self._timeout) as resp:
                return 1 if 200 <= resp.status < 300 else 0
        except (URLError, OSError, TimeoutError) as exc:
            # 日志导出失败不应中断主业务流程
            logging.getLogger("cost_control.log_export").warning(
                "Loki push failed: %s", exc,
            )
            return 0


# ── Elasticsearch 导出器 ─────────────────────────────────────────────────────


class ElasticsearchExporter(LogExporter):
    """Elasticsearch _bulk API 导出器。

    Bulk API 格式 (NDJSON)::

        {"index":{"_index":"cost-control-logs-2026.06.03"}}
        {"timestamp":"...","level":"INFO",...}
        {"index":{"_index":"cost-control-logs-2026.06.03"}}
        {"timestamp":"...","level":"WARNING",...}

    参考: https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html
    """

    def __init__(
        self,
        endpoint: str,
        index_prefix: str = "cost-control-logs",
        username: str | None = None,
        password: str | None = None,
        api_key: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        """初始化 Elasticsearch 导出器。

        Args:
            endpoint: ES URL (如 http://elasticsearch:9200)
            index_prefix: 索引前缀 (自动追加 -YYYY.MM.DD 日期后缀)
            username: Basic Auth 用户名 (可选)
            password: Basic Auth 密码 (可选)
            api_key: ES API Key (Base64, 可选, 优先级高于 username/password)
            timeout: HTTP 请求超时 (秒)
        """
        self._endpoint = endpoint.rstrip("/")
        self._index_prefix = index_prefix
        self._username = username
        self._password = password
        self._api_key = api_key
        self._timeout = timeout

    @property
    def _index_name(self) -> str:
        """生成每日轮转索引名: cost-control-logs-2026.06.03"""
        today = time.strftime("%Y.%m.%d")
        return f"{self._index_prefix}-{today}"

    def _send_batch(self, records: list[str]) -> int:
        """将记录格式化为 ES _bulk NDJSON 并发送。"""
        lines: list[str] = []
        action = json.dumps({"index": {"_index": self._index_name}})

        for record in records:
            lines.append(action)
            lines.append(record)

        payload = "\n".join(lines) + "\n"
        return self._http_post(payload, len(records))

    def _http_post(self, payload: str, record_count: int = 0) -> int:
        """执行 HTTP POST 到 _bulk 端点, 返回成功插入数 (近似)。"""
        try:
            data = payload.encode("utf-8")
            url = f"{self._endpoint}/_bulk"
            headers: dict[str, str] = {
                "Content-Type": "application/x-ndjson",
                "Content-Length": str(len(data)),
            }
            if self._api_key:
                headers["Authorization"] = f"ApiKey {self._api_key}"
            elif self._username and self._password:
                import base64
                credentials = base64.b64encode(
                    f"{self._username}:{self._password}".encode()
                ).decode()
                headers["Authorization"] = f"Basic {credentials}"

            req = Request(url, data=data, headers=headers, method="POST")
            with urlopen(req, timeout=self._timeout) as resp:
                if 200 <= resp.status < 300:
                    body = resp.read().decode("utf-8", errors="replace")
                    result = json.loads(body)
                    if result.get("errors"):
                        return record_count - 1
                    return record_count
                return 0
        except (URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
            logging.getLogger("cost_control.log_export").warning(
                "Elasticsearch bulk push failed: %s", exc,
            )
            return 0


# ── 批量异步日志处理器 ───────────────────────────────────────────────────────


class BatchLogHandler(logging.Handler):
    """logging.Handler 实现 — 异步批量发送日志到外部平台。

    特性:
      - 后台线程消费队列, 不阻塞主业务流程
      - 达到 batch_size 立即发送, 或每 flush_interval 秒定时发送
      - 失败自动丢弃 (可配置 max_retries)
      - 优雅关闭 (shutdown 时刷新剩余日志)

    用法::

        exporter = LokiExporter(endpoint="http://loki:3100")
        handler = BatchLogHandler(exporter=exporter, batch_size=100, flush_interval=10)
        logging.getLogger("cost_control").addHandler(handler)
        # ... 记录日志 ...
        handler.shutdown()  # 应用关闭时调用
    """

    def __init__(
        self,
        exporter: LogExporter,
        batch_size: int = 50,
        flush_interval: float = 5.0,
        max_retries: int = 3,
    ) -> None:
        """初始化批量处理器。

        Args:
            exporter: LogExporter 实例
            batch_size: 达到此数量立即发送
            flush_interval: 定时刷新间隔 (秒)
            max_retries: 发送失败最大重试次数
        """
        super().__init__()
        self._exporter = exporter
        self._batch_size = batch_size
        self._flush_interval = flush_interval
        self._max_retries = max_retries

        self._queue: queue.Queue[str] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._started = False

        # 设置格式化器为 JSON (与 StructuredFormatter 兼容)
        from src.core.structured_logging import StructuredFormatter
        self.setFormatter(StructuredFormatter(include_location=False))

    def start(self) -> None:
        """启动后台发送线程 (幂等)。"""
        if self._started:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="log-exporter", daemon=True,
        )
        self._thread.start()
        self._started = True

    def shutdown(self, timeout: float = 10.0) -> None:
        """优雅关闭 — 刷新剩余日志后停止线程。"""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        # 最后刷新一次
        self._flush()
        self._started = False

    def emit(self, record: logging.LogRecord) -> None:
        """接收日志记录 — 格式化后入队。"""
        if not self._started:
            self.start()
        try:
            formatted = self.format(record)
            self._queue.put_nowait(formatted)
        except queue.Full:
            pass  # 队列满则丢弃 (不阻塞主业务)
        except Exception:
            self.handleError(record)

    def _run_loop(self) -> None:
        """后台线程主循环 — 定时 + 批量发送。"""
        last_flush = time.monotonic()
        while not self._stop_event.is_set():
            elapsed = time.monotonic() - last_flush
            current_size = self._queue.qsize()

            if current_size >= self._batch_size or elapsed >= self._flush_interval:
                self._flush()
                last_flush = time.monotonic()
            else:
                # 等待一小段时间再检查
                self._stop_event.wait(0.2)

    def _flush(self) -> None:
        """将队列中所有日志记录批量发送。"""
        batch: list[str] = []
        while len(batch) < self._batch_size:
            try:
                batch.append(self._queue.get_nowait())
            except queue.Empty:
                break

        if not batch:
            return

        for attempt in range(self._max_retries):
            sent = self._exporter.send(batch)
            if sent > 0:
                break
            if attempt < self._max_retries - 1:
                time.sleep(min(2 ** attempt, 10))  # 指数退避


# ── 工厂函数 — 从环境变量创建导出器 ──────────────────────────────────────────


def create_exporter_from_env() -> LogExporter | None:
    """从环境变量创建日志导出器。

    环境变量:
      - LOG_EXPORT_TARGET: loki | elasticsearch | none
      - LOG_EXPORT_ENDPOINT: 目标 URL
      - LOG_EXPORT_USERNAME / LOG_EXPORT_PASSWORD: 认证凭据

    Returns:
        LogExporter 实例, 或 None (未配置或目标为 none)。
    """
    target = os.environ.get("LOG_EXPORT_TARGET", "none").lower()
    endpoint = os.environ.get("LOG_EXPORT_ENDPOINT", "")

    if target == "none" or not endpoint:
        return None

    username = os.environ.get("LOG_EXPORT_USERNAME")
    password = os.environ.get("LOG_EXPORT_PASSWORD")

    if target == "loki":
        labels_str = os.environ.get("LOG_EXPORT_LABELS", '{"app":"cost-control"}')
        try:
            labels = json.loads(labels_str)
        except json.JSONDecodeError:
            labels = {"app": "cost-control"}
        labels["env"] = os.environ.get("COST_CONTROL_ENV", "dev")
        return LokiExporter(endpoint=endpoint, labels=labels, username=username, password=password)

    if target in ("elasticsearch", "es"):
        return ElasticsearchExporter(endpoint=endpoint, username=username, password=password)

    logging.getLogger("cost_control.log_export").warning(
        "Unknown LOG_EXPORT_TARGET=%s; no log export configured", target,
    )
    return None


def setup_log_export() -> BatchLogHandler | None:
    """便捷函数 — 从环境变量创建并启动日志导出。

    Returns:
        BatchLogHandler 实例, 或 None (未配置)。
    """
    exporter = create_exporter_from_env()
    if exporter is None:
        return None

    batch_size = int(os.environ.get("LOG_EXPORT_BATCH_SIZE", "50"))
    flush_interval = float(os.environ.get("LOG_EXPORT_FLUSH_INTERVAL", "5"))

    handler = BatchLogHandler(
        exporter=exporter,
        batch_size=batch_size,
        flush_interval=flush_interval,
    )
    handler.start()

    logging.getLogger("cost_control").addHandler(handler)
    logging.getLogger("cost_control").info(
        "Log export configured: target=%s, endpoint=%s, batch_size=%d",
        os.environ.get("LOG_EXPORT_TARGET"),
        os.environ.get("LOG_EXPORT_ENDPOINT"),
        batch_size,
    )
    return handler
