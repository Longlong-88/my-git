#!/usr/bin/env bash
# ============================================================================
# AI Cost Control Expert — 一键生产部署脚本
# ============================================================================
# 用法:
#   chmod +x deploy.sh
#   ./deploy.sh                  # 构建 + 启动全部服务
#   ./deploy.sh --build-only     # 仅构建镜像
#   ./deploy.sh --no-build       # 跳过构建, 直接启动
#   ./deploy.sh --full           # 构建 + 启动 + 冒烟测试 + 状态报告
#
# 前置条件:
#   - Docker Engine 24.0+ 且 Docker Compose 插件已安装
#   - 端口 80 (前端) 和 8000 (后端) 未被占用
#   - 可选: .env 文件配置 DeepSeek API Key
# ============================================================================

set -euo pipefail

# ── ANSI 色彩 ───────────────────────────────────────────────────────────────
readonly RED='\033[0;31m'
readonly GREEN='\033[0;32m'
readonly YELLOW='\033[1;33m'
readonly BLUE='\033[0;34m'
readonly CYAN='\033[0;36m'
readonly BOLD='\033[1m'
readonly DIM='\033[2m'
readonly NC='\033[0m'

readonly PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
readonly COMPOSE_FILE="${PROJECT_ROOT}/docker-compose.yml"
readonly ENV_FILE="${PROJECT_ROOT}/.env"
readonly ENV_EXAMPLE="${PROJECT_ROOT}/.env.example"
readonly HEALTH_TIMEOUT=90

cd "$PROJECT_ROOT"

# ── 辅助函数 (必须在使用前定义) ───────────────────────────────────────────────

# 等待容器健康检查通过
wait_for_healthy() {
    local container=$1 timeout=${2:-60} elapsed=0
    echo -e "  ${DIM}等待 ${container} 就绪 (超时 ${timeout}s)...${NC}"
    while [[ $elapsed -lt $timeout ]]; do
        local state
        state=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$container" 2>/dev/null || echo "not-found")
        if [[ "$state" == "healthy" ]]; then
            return 0
        elif [[ "$state" == "not-found" ]]; then
            sleep 2; elapsed=$((elapsed + 2)); continue
        fi
        sleep 2; elapsed=$((elapsed + 2))
        echo -ne "\r  ... ${elapsed}s / ${timeout}s  (状态: ${state})  "
    done
    echo ""
    return 1
}

# ── Banner ──────────────────────────────────────────────────────────────────
echo -e "${BOLD}${CYAN}"
echo "  ╔══════════════════════════════════════════════════════════╗"
echo "  ║     AI Cost Control Expert — Production Deploy          ║"
echo "  ║     多智能体 AI 成本控制中台 · 一键部署                ║"
echo "  ╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# ── 参数解析 ────────────────────────────────────────────────────────────────
BUILD=true
FULL=false
while [[ $# -gt 0 ]]; do
    case "$1" in
        --build-only) BUILD=true; FULL=false ;;
        --no-build)   BUILD=false ;;
        --full)       FULL=true ;;
        -h|--help)
            echo "用法: $0 [选项]"
            echo "  --build-only  仅构建 Docker 镜像"
            echo "  --no-build    跳过构建, 直接启动已有镜像"
            echo "  --full        构建 + 启动 + 冒烟测试 + 状态报告 (推荐)"
            exit 0
            ;;
        *) echo -e "${RED}[ERROR] 未知参数: $1${NC}"; exit 1 ;;
    esac
    shift
done

# ═══════════════════════════════════════════════════════════════════════════════
# Step 0: 前置检查
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}── Step 0/6: 前置检查 ──${NC}"

# Docker 可用性
if ! command -v docker &>/dev/null; then
    echo -e "${RED}[FAIL] Docker 未安装. 请先安装 Docker Engine 24.0+.${NC}"
    echo -e "${DIM}  → https://docs.docker.com/engine/install/${NC}"
    exit 1
fi
echo -e "  ${GREEN}✓${NC} Docker $(docker --version | grep -oP '\d+\.\d+\.\d+')"

# Docker Compose 可用性
if ! docker compose version &>/dev/null; then
    echo -e "${RED}[FAIL] Docker Compose 插件未安装.${NC}"
    exit 1
fi
echo -e "  ${GREEN}✓${NC} Docker Compose $(docker compose version --short)"

# Docker 守护进程是否运行
if ! docker info &>/dev/null; then
    echo -e "${RED}[FAIL] Docker 守护进程未运行. 请启动 Docker Desktop 或 dockerd.${NC}"
    exit 1
fi
echo -e "  ${GREEN}✓${NC} Docker 守护进程运行中"

# 端口冲突检测
echo ""
echo -e "  ${DIM}端口检测...${NC}"
check_port() {
    local port=$1 name=$2
    if command -v lsof &>/dev/null; then
        if lsof -i ":$port" -sTCP:LISTEN &>/dev/null; then
            echo -e "  ${YELLOW}⚠ 端口 $port ($name) 已被占用${NC}"
            return 1
        fi
    elif command -v ss &>/dev/null; then
        if ss -tlnp "sport = :$port" 2>/dev/null | grep -q ":$port"; then
            echo -e "  ${YELLOW}⚠ 端口 $port ($name) 已被占用${NC}"
            return 1
        fi
    fi
    echo -e "  ${GREEN}✓${NC} 端口 $port ($name) 可用"
    return 0
}
check_port "${HTTP_PORT:-80}" "Frontend"
check_port "${API_PORT:-8000}" "Backend"

# .env 文件处理
echo ""
echo -e "  ${DIM}.env 配置检测...${NC}"
if [[ ! -f "$ENV_FILE" ]]; then
    if [[ -f "$ENV_EXAMPLE" ]]; then
        cp "$ENV_EXAMPLE" "$ENV_FILE"
        echo -e "  ${YELLOW}⚠ 已从 .env.example 创建 .env 文件${NC}"
        echo -e "  ${YELLOW}  → 请编辑 .env 填入 DEEPSEEK_API_KEY 等敏感凭证${NC}"
        echo -e "  ${YELLOW}  → 编辑完成后重新运行 ./deploy.sh${NC}"
        echo ""
        read -rp "  是否现在编辑 .env？(y/N): " edit_now
        if [[ "$edit_now" =~ ^[Yy]$ ]]; then
            ${EDITOR:-nano} "$ENV_FILE"
        fi
    else
        echo -e "  ${YELLOW}⚠ .env.example 不存在, 跳过${NC}"
    fi
else
    echo -e "  ${GREEN}✓${NC} .env 文件已存在"
    # 检查关键环境变量
    source_env_safe() {
        grep -m1 "^$1=" "$ENV_FILE" 2>/dev/null | cut -d= -f2- | tr -d '"' | tr -d "'" || true
    }
    if [[ -z "$(source_env_safe DEEPSEEK_API_KEY)" ]]; then
        echo -e "  ${YELLOW}⚠ DEEPSEEK_API_KEY 未配置 (AI 成本追踪需要此密钥)${NC}"
    else
        echo -e "  ${GREEN}✓${NC} DEEPSEEK_API_KEY 已配置"
    fi
fi

# ═══════════════════════════════════════════════════════════════════════════════
# Step 1: 停止旧容器 (如存在)
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "\n${BOLD}── Step 1/6: 清理旧容器 ──${NC}"
docker compose -f "$COMPOSE_FILE" down --remove-orphans 2>/dev/null || true
echo -e "  ${GREEN}✓${NC} 旧容器已清理"

# ═══════════════════════════════════════════════════════════════════════════════
# Step 2: 构建镜像
# ═══════════════════════════════════════════════════════════════════════════════
if $BUILD; then
    echo -e "\n${BOLD}── Step 2/6: 构建镜像 (Docker BuildKit) ──${NC}"
    BUILD_START=$(date +%s)

    # 启用 BuildKit 并行构建
    export DOCKER_BUILDKIT=1
    export COMPOSE_DOCKER_CLI_BUILD=1
    export BUILDKIT_PROGRESS=plain

    if docker compose -f "$COMPOSE_FILE" build --no-cache --pull; then
        BUILD_TIME=$(($(date +%s) - BUILD_START))
        echo -e "  ${GREEN}✓${NC} 镜像构建完成 (耗时 ${BUILD_TIME}s)"
    else
        echo -e "${RED}[FAIL] 镜像构建失败${NC}"
        exit 1
    fi
else
    echo -e "\n${BOLD}── Step 2/6: 跳过构建 (--no-build) ──${NC}"
fi

# ═══════════════════════════════════════════════════════════════════════════════
# Step 3: 镜像大小报告
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "\n${BOLD}── Step 3/6: 镜像体积 ──${NC}"
report_image() {
    local image=$1 label=$2
    local size
    size=$(docker images --format "{{.Size}}" "$image" 2>/dev/null || echo "N/A")
    echo -e "  ${label}: ${GREEN}${size}${NC}"
}
report_image "cost-control-frontend:latest"   "Frontend (Nginx + React)"
report_image "cost-control-backend:latest"    "Backend  (FastAPI)"
report_image "redis:7.4-alpine"              "Redis    (Alpine)"

# ═══════════════════════════════════════════════════════════════════════════════
# Step 4: 启动服务栈
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "\n${BOLD}── Step 4/6: 启动服务栈 ──${NC}"

# 先启动 Redis, 等健康后启动 Backend, 最后 Frontend
echo -e "  ${DIM}编排启动顺序: Redis → Backend → Frontend${NC}"
docker compose -f "$COMPOSE_FILE" up -d redis
echo -e "  ${GREEN}✓${NC} Redis 已启动, 等待就绪..."

# 等待 Redis 健康
if ! wait_for_healthy "cost-control-redis" 30; then
    echo -e "${RED}[FAIL] Redis 启动超时${NC}"
    docker compose -f "$COMPOSE_FILE" logs redis | tail -20
    exit 1
fi
echo -e "  ${GREEN}✓${NC} Redis 就绪"

docker compose -f "$COMPOSE_FILE" up -d backend
echo -e "  ${GREEN}✓${NC} Backend 已启动, 等待就绪..."

if ! wait_for_healthy "cost-control-backend" 60; then
    echo -e "${RED}[FAIL] Backend 启动超时${NC}"
    docker compose -f "$COMPOSE_FILE" logs backend | tail -30
    exit 1
fi
echo -e "  ${GREEN}✓${NC} Backend 就绪"

docker compose -f "$COMPOSE_FILE" up -d frontend
echo -e "  ${GREEN}✓${NC} Frontend 已启动, 等待就绪..."

if ! wait_for_healthy "cost-control-frontend" 30; then
    echo -e "${RED}[FAIL] Frontend 启动超时${NC}"
    docker compose -f "$COMPOSE_FILE" logs frontend | tail -20
    exit 1
fi
echo -e "  ${GREEN}✓${NC} Frontend 就绪"

# ═══════════════════════════════════════════════════════════════════════════════
# Step 5: 冒烟测试
# ═══════════════════════════════════════════════════════════════════════════════
if $FULL; then
    echo -e "\n${BOLD}── Step 5/6: 连通性冒烟测试 ──${NC}"

    HTTP_PORT="${HTTP_PORT:-80}"
    API_PORT="${API_PORT:-8000}"

    # Frontend 可达性
    FRONTEND_CODE=$(curl -s -o /dev/null -w "%{http_code}" "http://localhost:${HTTP_PORT}/" 2>/dev/null || echo "000")
    if [[ "$FRONTEND_CODE" == "200" ]]; then
        echo -e "  ${GREEN}✓${NC} Frontend (http://localhost:${HTTP_PORT}/) → ${FRONTEND_CODE}"
    else
        echo -e "  ${RED}✗${NC} Frontend → ${FRONTEND_CODE}"
    fi

    # Backend 健康检查
    BACKEND_HEALTH=$(curl -s "http://localhost:${API_PORT}/health" 2>/dev/null || echo '{"status":"unreachable"}')
    if echo "$BACKEND_HEALTH" | grep -q '"ok"'; then
        echo -e "  ${GREEN}✓${NC} Backend  /health → 200 OK"
    else
        echo -e "  ${RED}✗${NC} Backend  /health → ${BACKEND_HEALTH}"
    fi

    # API 文档可达性
    DOCS_CODE=$(curl -s -o /dev/null -w "%{http_code}" "http://localhost:${API_PORT}/docs" 2>/dev/null || echo "000")
    if [[ "$DOCS_CODE" == "200" ]]; then
        echo -e "  ${GREEN}✓${NC} Swagger  (http://localhost:${API_PORT}/docs) → ${DOCS_CODE}"
    else
        echo -e "  ${YELLOW}⚠${NC} Swagger → ${DOCS_CODE}"
    fi

    # Redis 连通性
    REDIS_PING=$(docker exec cost-control-redis redis-cli ping 2>/dev/null || echo "FAIL")
    if [[ "$REDIS_PING" == "PONG" ]]; then
        echo -e "  ${GREEN}✓${NC} Redis    PING → PONG"
    else
        echo -e "  ${YELLOW}⚠${NC} Redis    → ${REDIS_PING}"
    fi

    # 非 root 用户检查
    BACKEND_USER=$(docker exec cost-control-backend whoami 2>/dev/null || echo "unknown")
    if [[ "$BACKEND_USER" == "appuser" ]]; then
        echo -e "  ${GREEN}✓${NC} Backend 运行用户: appuser (非 root)"
    else
        echo -e "  ${YELLOW}⚠${NC} Backend 运行用户: ${BACKEND_USER}"
    fi

    # Python 环境变量检查
    PYUNBUF=$(docker exec cost-control-backend python -c "import os; print(os.environ.get('PYTHONUNBUFFERED',''))" 2>/dev/null)
    echo -e "  ${GREEN}✓${NC} PYTHONUNBUFFERED=${PYUNBUF}"

    # 构建工具检查 (不应存在)
    HAS_GCC=$(docker exec cost-control-backend sh -c "which gcc 2>/dev/null" && echo "yes" || echo "no")
    if [[ "$HAS_GCC" == "no" ]]; then
        echo -e "  ${GREEN}✓${NC} 运行镜像无编译器 (最小攻击面)"
    else
        echo -e "  ${YELLOW}⚠${NC} 运行镜像含 gcc"
    fi

else
    echo -e "\n${BOLD}── Step 5/6: 跳过冒烟测试 (使用 --full 启用) ──${NC}"
fi

# ═══════════════════════════════════════════════════════════════════════════════
# Step 6: 部署完成报告
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "\n${BOLD}${GREEN}"
echo "  ╔══════════════════════════════════════════════════════════╗"
echo "  ║           🚀 部署完成！                                 ║"
echo "  ╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

HTTP_PORT="${HTTP_PORT:-80}"
API_PORT="${API_PORT:-8000}"

echo -e "  ${BOLD}访问地址:${NC}"
echo -e "    🖥  前端仪表盘:  ${CYAN}http://localhost:${HTTP_PORT}${NC}"
echo -e "    📡 API 文档:     ${CYAN}http://localhost:${API_PORT}/docs${NC}"
echo -e "    📊 OpenAPI 规范: ${CYAN}http://localhost:${API_PORT}/openapi.json${NC}"
echo -e "    ❤️  健康检查:     ${CYAN}http://localhost:${API_PORT}/health${NC}"
echo ""
echo -e "  ${BOLD}常用命令:${NC}"
echo -e "    ${DIM}查看日志:${NC}     docker compose logs -f [backend|frontend|redis]"
echo -e "    ${DIM}查看状态:${NC}     docker compose ps"
echo -e "    ${DIM}重启服务:${NC}     docker compose restart backend"
echo -e "    ${DIM}停止服务:${NC}     docker compose down"
echo -e "    ${DIM}完全清理:${NC}     ./cleanup.sh"
echo -e "    ${DIM}进入容器:${NC}     docker exec -it cost-control-backend sh"
echo ""

# 容器运行状态摘要
echo -e "  ${BOLD}容器状态:${NC}"
docker compose -f "$COMPOSE_FILE" ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}" 2>/dev/null || true
echo ""

echo -e "  ${GREEN}多智能体 AI 成本控制中台已就绪. 祝运维愉快! 🎉${NC}"
echo ""
