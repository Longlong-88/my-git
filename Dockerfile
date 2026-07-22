# ============================================================================
# AI Cost Control Expert — Backend FastAPI Production Dockerfile
# Google Container Best Practices · Multi-Stage Build
# ============================================================================
# Stage 1 (Builder):  编译 C 扩展, 安装仅生产依赖
# Stage 2 (Runtime):  极简运行时, 非 root 用户, 零开发测试工具
# ============================================================================

# ── Stage 1: Builder ────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

# 安装构建工具 (仅编译 uvicorn[standard] / cryptography / psycopg2 等含 C 扩展的包)
# 替换 Debian 源为国内镜像, 加速 apt 下载
RUN sed -i "s@http://deb.debian.org@https://mirrors.tuna.tsinghua.edu.cn@g" /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        python3-dev \
        libssl-dev \
        libffi-dev \
        libpq-dev \
        cargo \
        pkg-config \
    && rm -rf /var/lib/apt/lists/*

# 创建虚拟环境 (隔离依赖, 便于复制到运行阶段)
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# 利用 BuildKit 缓存: 先复制依赖清单, 再安装
COPY pyproject.toml /tmp/pyproject.toml

# 从 pyproject.toml 提取 [project.dependencies] 并安装
# 注意: 只安装生产依赖, 跳过 [project.optional-dependencies] dev (pytest/ruff/mypy/…)
# 使用清华 pip 镜像加速下载
RUN python -c "\
import tomllib, subprocess, sys; \
cfg = tomllib.load(open('/tmp/pyproject.toml', 'rb')); \
deps = cfg['project']['dependencies']; \
subprocess.check_call([sys.executable, '-m', 'pip', 'install', \
    '--no-cache-dir', \
    '-i', 'https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple', \
    '--trusted-host', 'mirrors.tuna.tsinghua.edu.cn', \
    *deps])"

# ── Stage 2: Runtime ────────────────────────────────────────────────────────
FROM python:3.12-slim

# 安装运行时系统库 (最小攻击面: 无编译器, 无开发头文件)
# - curl: 健康检查探针
# - ca-certificates: HTTPS 证书验证
# - tzdata: 时区支持
# 替换 Debian 源为国内镜像, 加速 apt 下载
RUN sed -i "s@http://deb.debian.org@https://mirrors.tuna.tsinghua.edu.cn@g" /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && rm -rf /var/cache/apt/archives

# ── 导入编译好的虚拟环境 (仅生产依赖, 零开发测试工具) ──────────────────
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# ── 创建非 root 应用用户 ─────────────────────────────────────────────────
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser \
    && mkdir -p /app/data /app/reports

# ── 复制应用代码 ─────────────────────────────────────────────────────────
WORKDIR /app
COPY --chown=appuser:appuser src/ ./src/
COPY --chown=appuser:appuser config/ ./config/
COPY --chown=appuser:appuser alembic/ ./alembic/
COPY --chown=appuser:appuser alembic.ini .
COPY --chown=appuser:appuser pyproject.toml .
COPY --chown=appuser:appuser scripts/ ./scripts/

RUN chmod -R 755 /app/src /app/scripts \
    && chmod +x /app/scripts/docker-entrypoint.sh \
    && chown -R appuser:appuser /app

# ── 环境变量: 生产级运行时配置 ───────────────────────────────────────────
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PYTHONFAULTHANDLER=1 \
    PIP_NO_CACHE_DIR=1 \
    COST_CONTROL_DB_PATH=/app/data/cost_control.db \
    COST_CONTROL_LOG_FILE=/app/data/cost_control.log \
    COST_CONTROL_ENV=production \
    COST_CONTROL_API_HOST=0.0.0.0 \
    COST_CONTROL_API_PORT=8000

# 切换到非 root 用户 (严禁 root 启动服务)
USER appuser

EXPOSE 8000

# ── 健康检查: 每 15 秒探测一次, 5 秒超时, 连续 3 次失败判定不健康 ────
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -sf http://localhost:8000/health || exit 1

# ── 入口脚本: 支持演示数据播种 (SEED_DEMO_DATA=true) ──────────────────
ENTRYPOINT ["/app/scripts/docker-entrypoint.sh"]

# ── 启动命令: uvicorn 工厂模式 (生产 ASGI) ──────────────────────────────
CMD ["uvicorn", "src.api:create_app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--factory", \
     "--workers", "4", \
     "--proxy-headers", \
     "--forwarded-allow-ips", "*", \
     "--limit-concurrency", "100", \
     "--backlog", "2048", \
     "--timeout-keep-alive", "5"]
