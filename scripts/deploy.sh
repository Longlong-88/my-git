#!/bin/bash
# ============================================================================
# AI Cost Control Expert — 一键部署脚本
# ============================================================================
# 用法:
#   chmod +x scripts/deploy.sh
#   ./scripts/deploy.sh                    # 标准部署
#   ./scripts/deploy.sh --migrate          # 含数据库迁移
#   ./scripts/deploy.sh --full             # 完整部署 (迁移 + 播种 + SSL)
# ============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

log()  { echo -e "${GREEN}[✓]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }
err()  { echo -e "${RED}[✗]${NC} $1"; exit 1; }
info() { echo -e "${CYAN}[→]${NC} $1"; }

# ── 参数解析 ────────────────────────────────────────────────────────────────
DO_MIGRATE=false
DO_FULL=false
while [[ $# -gt 0 ]]; do
    case $1 in
        --migrate) DO_MIGRATE=true ;;
        --full)    DO_FULL=true; DO_MIGRATE=true ;;
        --help)    echo "用法: $0 [--migrate] [--full]"; exit 0 ;;
        *)         err "未知参数: $1" ;;
    esac
    shift
done

# ── 前置检查 ────────────────────────────────────────────────────────────────
info "检查前置条件..."

if ! command -v docker &>/dev/null; then
    err "Docker 未安装。请先安装 Docker: https://docs.docker.com/engine/install/"
fi

if ! docker compose version &>/dev/null; then
    err "Docker Compose 未安装。请更新 Docker 到最新版本。"
fi

if [ ! -f .env.production ]; then
    warn ".env.production 不存在，正在从模板创建..."
    cp .env.production.example .env.production
    warn "请编辑 .env.production 填入真实值后重新运行！"
    exit 1
fi

# ── 构建镜像 ────────────────────────────────────────────────────────────────
info "构建 Docker 镜像..."
docker compose -f docker-compose.prod.yml build --pull
log "镜像构建完成"

# ── 数据库迁移 ──────────────────────────────────────────────────────────────
if [ "$DO_MIGRATE" = true ]; then
    info "备份数据库 (如有)..."
    mkdir -p backups
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    if docker compose -f docker-compose.prod.yml ps backend &>/dev/null 2>&1; then
        docker compose -f docker-compose.prod.yml exec -T backend \
            python -c "from src.core.database import backup_database; backup_database()" \
            || warn "数据库备份跳过 (可能无数据)"
    fi

    info "运行 Alembic 数据库迁移..."
    docker compose -f docker-compose.prod.yml run --rm backend \
        alembic upgrade head
    log "数据库迁移完成"
fi

# ── 启动服务 ────────────────────────────────────────────────────────────────
info "启动所有服务..."
docker compose -f docker-compose.prod.yml up -d
log "服务已启动"

# ── 等待健康检查 ────────────────────────────────────────────────────────────
info "等待服务健康检查..."
for svc in redis backend frontend nginx; do
    ATTEMPTS=0
    MAX_ATTEMPTS=30
    while [ $ATTEMPTS -lt $MAX_ATTEMPTS ]; do
        if docker compose -f docker-compose.prod.yml ps "$svc" 2>/dev/null | grep -q "healthy"; then
            log "$svc 健康 ✓"
            break
        fi
        sleep 2
        ATTEMPTS=$((ATTEMPTS + 1))
    done
    if [ $ATTEMPTS -ge $MAX_ATTEMPTS ]; then
        warn "$svc 健康检查超时，请检查: docker compose -f docker-compose.prod.yml logs $svc"
    fi
done

# ── 完整部署 ────────────────────────────────────────────────────────────────
if [ "$DO_FULL" = true ]; then
    info "播种演示数据..."
    docker compose -f docker-compose.prod.yml exec -T backend \
        python /app/scripts/seed_demo_data.py || warn "演示数据播种跳过"
fi

# ── 部署摘要 ────────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  🚀 AI Cost Control Expert 部署完成！${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  服务地址:"
echo "    Web:       https://${DOMAIN:-costcontrol.cc}"
echo "    API:       https://${DOMAIN:-costcontrol.cc}/api/v1/"
echo "    Docs:      https://${DOMAIN:-costcontrol.cc}/docs"
echo "    Grafana:   https://${DOMAIN:-costcontrol.cc}/grafana"
echo "    Metrics:   (内部: :9090/metrics)"
echo ""
echo "  管理命令:"
echo "    docker compose -f docker-compose.prod.yml logs -f [service]"
echo "    docker compose -f docker-compose.prod.yml restart [service]"
echo "    docker compose -f docker-compose.prod.yml down"
echo ""
echo "  备份: ./scripts/backup.sh"
echo ""
