"""OpenTelemetry 分布式链路追踪集成。

自动埋点 FastAPI 请求和 SQLAlchemy 查询。
通过环境变量 / 监控配置进行设置：

.. code-block:: env

    OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
    OTEL_SERVICE_NAME=cost-control-api
    OTEL_ENABLED=true
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger("cost_control.otel")

_initialised = False


def init_opentelemetry(app=None) -> bool:
    """Initialise OpenTelemetry SDK with auto-instrumentation.

    Args:
        app: Optional FastAPI app instance for auto-instrumentation.

    Returns:
        True if successfully initialised.
    """
    global _initialised
    if _initialised:
        return True

    enabled = os.environ.get("OTEL_ENABLED", "").lower() in ("true", "1", "yes")
    if not enabled:
        logger.debug("OpenTelemetry 已禁用（OTEL_ENABLED 未设置）")
        return False

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import SERVICE_NAME, Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        service_name = os.environ.get("OTEL_SERVICE_NAME", "cost-control-api")
        endpoint = os.environ.get(
            "OTEL_EXPORTER_OTLP_ENDPOINT",
            os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "http://localhost:4317"),
        )

        resource = Resource(attributes={SERVICE_NAME: service_name})
        provider = TracerProvider(resource=resource)

        # OTLP exporter (gRPC)
        exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
        provider.add_span_processor(BatchSpanProcessor(exporter))

        trace.set_tracer_provider(provider)

        # Auto-instrument FastAPI
        if app is not None:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            FastAPIInstrumentor.instrument_app(
                app,
                excluded_urls="health,/api/v1/theme/swagger.css,/metrics,/docs,/openapi.json",
            )

        # Auto-instrument SQLAlchemy
        try:
            from src.data.engine import _engine as _sa_engine
            if _sa_engine is not None:
                from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
                SQLAlchemyInstrumentor().instrument(engine=_sa_engine.sync_engine)  # type: ignore[attr-defined]
        except Exception:
            logger.debug("SQLAlchemy 探针已跳过（引擎未就绪）")

        _initialised = True
        logger.info(
            "OpenTelemetry 已初始化（service=%s, endpoint=%s）",
            service_name, endpoint,
        )
        return True

    except ImportError:
        logger.debug("OpenTelemetry SDK 未安装，链路追踪已禁用")
        return False
    except Exception:
        logger.exception("OpenTelemetry 初始化失败")
        return False


def is_otel_ready() -> bool:
    """Check if OpenTelemetry tracing is active."""
    return _initialised


def get_current_trace_id() -> str | None:
    """Return the current trace ID as a hex string, or None."""
    if not _initialised:
        return None
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        if span and span.get_span_context().is_valid:
            return format(span.get_span_context().trace_id, "032x")
    except Exception:
        pass
    return None
