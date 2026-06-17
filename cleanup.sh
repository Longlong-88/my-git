#!/usr/bin/env bash
# ============================================================================
# AI Cost Control Expert — 安全清理脚本
# ============================================================================
# 用法:
#   ./cleanup.sh                  # 停止服务, 保留数据卷和镜像
#   ./cleanup.sh --volumes        # 停止服务 + 删除数据卷 (⚠ 不可逆)
#   ./cleanup.sh --all            # 停止服务 + 删除卷 + 删除镜像 (⚠ 完全清理)
#   ./cleanup.sh --dry-run        # 预览将要清理的资源 (不执行)
# ============================================================================

set -euo pipefail

# ── ANSI 色彩 ───────────────────────────────────────────────────────────────
readonly RED='\033[0;31m'
readonly GREEN='\033[0;32m'
readonly YELLOW='\033[1;33m'
readonly BOLD='\033[1m'
readonly DIM='\033[2m'
readonly NC='\033[0m'

readonly PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
readonly COMPOSE_FILE="${PROJECT_ROOT}/docker-compose.yml"

cd "$PROJECT_ROOT"

# ── 参数解析 ────────────────────────────────────────────────────────────────
REMOVE_VOLUMES=false
REMOVE_IMAGES=false
DRY_RUN=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --volumes) REMOVE_VOLUMES=true ;;
        --all)     REMOVE_VOLUMES=true; REMOVE_IMAGES=true ;;
        --dry-run) DRY_RUN=true ;;
        -h|--help)
            echo "用法: $0 [选项]"
            echo "  (无参数)      停止服务, 保留数据卷和镜像"
            echo "  --volumes     停止服务 + 删除数据卷 (⚠ 数据不可恢复)"
            echo "  --all         停止服务 + 删除卷 + 删除镜像 (⚠ 完全清理)"
            echo "  --dry-run     预览将要清理的资源 (不实际执行)"
            exit 0
            ;;
        *) echo -e "${RED}[ERROR] 未知参数: $1${NC}"; exit 1 ;;
    esac
    shift
done

# ═══════════════════════════════════════════════════════════════════════════════
# Dry-Run: 预览
# ═══════════════════════════════════════════════════════════════════════════════
if $DRY_RUN; then
    echo -e "${BOLD}── 清理预览 (Dry Run) ──${NC}\n"

    echo -e "  ${BOLD}将停止的运行容器:${NC}"
    docker compose -f "$COMPOSE_FILE" ps --services 2>/dev/null | while read -r svc; do
        echo -e "    - ${svc}"
    done || echo -e "    ${DIM}(无运行中的服务)${NC}"

    echo ""
    echo -e "  ${BOLD}数据卷:${NC}"
    docker volume ls --filter name=cost_control -q 2>/dev/null | while read -r vol; do
        echo -e "    - ${vol}"
    done || echo -e "    ${DIM}(无)${NC}"

    echo ""
    echo -e "  ${BOLD}镜像:${NC}"
    docker images --filter "reference=cost-control-*" --format "{{.Repository}}:{{.Tag}} ({{.Size}})" 2>/dev/null | while read -r img; do
        echo -e "    - ${img}"
    done || echo -e "    ${DIM}(无)${NC}"

    echo ""
    echo -e "  ${BOLD}网络:${NC}"
    docker network ls --filter name=cost_control -q 2>/dev/null | while read -r net; do
        echo -e "    - $(docker network inspect -f '{{.Name}}' "$net" 2>/dev/null)"
    done || echo -e "    ${DIM}(无)${NC}"

    echo ""
    if $REMOVE_VOLUMES; then echo -e "  ${RED}⚠ --volumes: 数据卷将被删除${NC}"; fi
    if $REMOVE_IMAGES;  then echo -e "  ${RED}⚠ --all: 镜像将被删除${NC}"; fi
    echo -e "  ${DIM}添加 --dry-run=false 或去掉 --dry-run 以执行清理${NC}"
    exit 0
fi

# ═══════════════════════════════════════════════════════════════════════════════
# Step 1: 停止 & 删除容器
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}── Step 1/4: 停止服务 ──${NC}"

if docker compose -f "$COMPOSE_FILE" ps --services 2>/dev/null | grep -q .; then
    docker compose -f "$COMPOSE_FILE" down --remove-orphans
    echo -e "  ${GREEN}✓${NC} 所有服务已停止, 容器已移除"
else
    echo -e "  ${DIM}无运行中的服务${NC}"
fi

# ═══════════════════════════════════════════════════════════════════════════════
# Step 2: 删除数据卷 (可选, --volumes 或 --all)
# ═══════════════════════════════════════════════════════════════════════════════
if $REMOVE_VOLUMES; then
    echo -e "\n${BOLD}── Step 2/4: 删除数据卷 ──${NC}"
    echo -e "  ${RED}⚠ 警告: 数据卷删除后不可恢复!${NC}"

    # 安全检查: 非交互模式下需要确认
    if [[ -t 0 ]]; then
        read -rp "  确认删除所有 cost_control_* 数据卷? (yes/NO): " confirm
        if [[ "$confirm" != "yes" ]]; then
            echo -e "  ${YELLOW}已取消${NC}"
        else
            docker compose -f "$COMPOSE_FILE" down -v
            # 清理可能残留的命名卷
            docker volume ls --filter name=cost_control -q 2>/dev/null | xargs -r docker volume rm
            echo -e "  ${GREEN}✓${NC} 数据卷已删除"
        fi
    else
        echo -e "  ${YELLOW}⚠ 非交互终端, 跳过确认. 使用 'yes | ./cleanup.sh --volumes' 强制.${NC}"
    fi
else
    echo -e "\n${BOLD}── Step 2/4: 保留数据卷 (跳过) ──${NC}"
    echo -e "  ${DIM}数据卷已保留. 使用 --volumes 删除.${NC}"
fi

# ═══════════════════════════════════════════════════════════════════════════════
# Step 3: 删除镜像 (可选, --all)
# ═══════════════════════════════════════════════════════════════════════════════
if $REMOVE_IMAGES; then
    echo -e "\n${BOLD}── Step 3/4: 删除镜像 ──${NC}"

    IMAGES_TO_REMOVE=$(docker images --filter "reference=cost-control-*" -q 2>/dev/null || true)
    if [[ -n "$IMAGES_TO_REMOVE" ]]; then
        echo "$IMAGES_TO_REMOVE" | xargs -r docker rmi -f
        echo -e "  ${GREEN}✓${NC} cost-control-* 镜像已删除"
    else
        echo -e "  ${DIM}无匹配镜像${NC}"
    fi
else
    echo -e "\n${BOLD}── Step 3/4: 保留镜像 (跳过) ──${NC}"
    echo -e "  ${DIM}镜像已保留. 使用 --all 删除.${NC}"
fi

# ═══════════════════════════════════════════════════════════════════════════════
# Step 4: 清理网络
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "\n${BOLD}── Step 4/4: 清理网络 ──${NC}"

ORPHAN_NETS=$(docker network ls --filter name=cost_control -q 2>/dev/null || true)
if [[ -n "$ORPHAN_NETS" ]]; then
    echo "$ORPHAN_NETS" | xargs -r docker network rm 2>/dev/null || true
    echo -e "  ${GREEN}✓${NC} 网络已清理"
else
    echo -e "  ${DIM}无残留网络${NC}"
fi

# ═══════════════════════════════════════════════════════════════════════════════
# 完成
# ═══════════════════════════════════════════════════════════════════════════════
echo -e "\n${BOLD}${GREEN}"
echo "  ┌──────────────────────────────────────────────┐"
echo "  │         ✨ 清理完成                          │"
echo "  └──────────────────────────────────────────────┘"
echo -e "${NC}"

# 残留检查
REMAINING_CONTAINERS=$(docker ps -a --filter name=cost-control -q 2>/dev/null | wc -l)
REMAINING_VOLUMES=$(docker volume ls --filter name=cost_control -q 2>/dev/null | wc -l)
REMAINING_IMAGES=$(docker images --filter "reference=cost-control-*" -q 2>/dev/null | wc -l)

echo -e "  残留容器: ${REMAINING_CONTAINERS:-0}  |  残留卷: ${REMAINING_VOLUMES:-0}  |  残留镜像: ${REMAINING_IMAGES:-0}"
echo ""
