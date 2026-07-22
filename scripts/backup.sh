#!/bin/bash
# ============================================================================
# AI Cost Control Expert — 数据库 & 卷备份脚本 v2.0
# ============================================================================
# 用法:
#   chmod +x scripts/backup.sh
#   ./scripts/backup.sh                            # 本地备份 + 完整性验证
#   ./scripts/backup.sh --s3                       # 本地备份 + 上传 S3
#   ./scripts/backup.sh --verify <备份文件>         # 验证指定备份完整性
#   ./scripts/backup.sh --restore <备份文件>         # 交互式恢复
#   ./scripts/backup.sh --restore <备份文件> --yes  # 自动确认恢复
#
# 推荐 crontab: 0 3 * * * /opt/cost-control/scripts/backup.sh --s3
# ============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="$PROJECT_DIR/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/cost-control-backup-$TIMESTAMP.tar.gz"
LOG_FILE="$BACKUP_DIR/backup.log"
CHECKSUM_FILE="$BACKUP_DIR/backup-$TIMESTAMP.sha256"

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m'

log()    { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
warn()   { echo -e "${YELLOW}[$(date +%H:%M:%S)]${NC} $1"; }
err()    { echo -e "${RED}[$(date +%H:%M:%S)]${NC} $1"; }

mkdir -p "$BACKUP_DIR"

# ═══════════════════════════════════════════════════════════════════════
# 备份函数
# ═══════════════════════════════════════════════════════════════════════

do_backup() {
    # ── 1. SQLite 备份 ─────────────────────────────────────────────────
    if [ -f "$PROJECT_DIR/data/cost_control.db" ]; then
        log "备份 SQLite 数据库..."
        sqlite3 "$PROJECT_DIR/data/cost_control.db" ".backup '$BACKUP_DIR/cost_control_$TIMESTAMP.db'" 2>/dev/null
        log "  SQLite 备份完成: cost_control_$TIMESTAMP.db ($(du -h "$BACKUP_DIR/cost_control_$TIMESTAMP.db" | cut -f1))"
    fi

    # ── 2. PostgreSQL 备份 (如果使用) ──────────────────────────────────
    if [ -n "${DATABASE_URL:-}" ] && [[ "$DATABASE_URL" == postgresql* ]]; then
        log "备份 PostgreSQL..."
        if docker compose -f "$PROJECT_DIR/docker-compose.prod.yml" exec -T backend \
            pg_dump "$DATABASE_URL" > "$BACKUP_DIR/cost_control_$TIMESTAMP.sql" 2>/dev/null; then
            log "  PostgreSQL 备份完成: cost_control_$TIMESTAMP.sql"
        else
            warn "  PostgreSQL 备份失败 (pg_dump 不可用)"
        fi
    fi

    # ── 3. 打包 + 校验和 ──────────────────────────────────────────────
    log "打包备份文件..."
    (
        cd "$BACKUP_DIR"
        tar -czf "$BACKUP_FILE" \
            "cost_control_$TIMESTAMP.db" \
            "cost_control_$TIMESTAMP.sql" 2>/dev/null || \
        tar -czf "$BACKUP_FILE" "cost_control_$TIMESTAMP.db" 2>/dev/null
    )

    # 生成 SHA256 校验和 (兼容 Linux sha256sum / macOS shasum)
    if command -v sha256sum &>/dev/null; then
        sha256sum "$BACKUP_FILE" | tee "$CHECKSUM_FILE" > /dev/null
    elif command -v shasum &>/dev/null; then
        shasum -a 256 "$BACKUP_FILE" | tee "$CHECKSUM_FILE" > /dev/null
    else
        python3 -c "import hashlib; h=hashlib.sha256(open('$BACKUP_FILE','rb').read()); print(h.hexdigest() + '  $BACKUP_FILE')" | tee "$CHECKSUM_FILE" > /dev/null
    fi
    log "校验和已保存: $CHECKSUM_FILE"

    # 清理临时文件
    rm -f "$BACKUP_DIR/cost_control_$TIMESTAMP.db" "$BACKUP_DIR/cost_control_$TIMESTAMP.sql" 2>/dev/null || true

    # ── 4. 完整性验证 ─────────────────────────────────────────────────
    log "验证备份完整性..."
    if tar -tzf "$BACKUP_FILE" > /dev/null 2>&1; then
        log "  备份归档验证通过"
    else
        err "  备份归档验证失败! 请检查磁盘空间"
        return 1
    fi

    # ── 5. 保留策略 ───────────────────────────────────────────────────
    log "清理旧备份 (>30天)..."
    DELETED=$(find "$BACKUP_DIR" -name "cost-control-backup-*.tar.gz" -mtime +30 -delete -print 2>/dev/null | wc -l)
    find "$BACKUP_DIR" -name "backup-*.sha256" -mtime +30 -delete 2>/dev/null || true
    if [ "$DELETED" -gt 0 ]; then
        log "  清理了 $DELETED 个过期备份"
    fi

    # ── 6. S3 上传 ────────────────────────────────────────────────────
    if [ "${1:-}" = "--s3" ]; then
        if [ -n "${BACKUP_S3_BUCKET:-}" ]; then
            log "上传到 S3: s3://$BACKUP_S3_BUCKET/"
            if aws s3 cp "$BACKUP_FILE" "s3://$BACKUP_S3_BUCKET/cost-control-backup-$TIMESTAMP.tar.gz" \
                --endpoint-url "${BACKUP_S3_ENDPOINT:-}" 2>/dev/null; then
                aws s3 cp "$CHECKSUM_FILE" "s3://$BACKUP_S3_BUCKET/backup-$TIMESTAMP.sha256" \
                    --endpoint-url "${BACKUP_S3_ENDPOINT:-}" 2>/dev/null
                log "  S3 上传完成"
            else
                warn "  S3 上传失败, 请检查 AWS 凭证和网络"
            fi
        else
            warn "未设置 BACKUP_S3_BUCKET 环境变量, 跳过 S3 上传"
        fi
    fi

    # ── 7. 日志 ────────────────────────────────────────────────────────
    BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
    echo "$(date -Iseconds) BACKUP OK: $(basename "$BACKUP_FILE") ($BACKUP_SIZE) SHA256=$(head -c16 "$CHECKSUM_FILE")" >> "$LOG_FILE"
    log "✅ 备份完成: $BACKUP_FILE ($BACKUP_SIZE)"

    # ── 8. 健康通知 ────────────────────────────────────────────────────
    BACKUP_COUNT=$(find "$BACKUP_DIR" -name "cost-control-backup-*.tar.gz" -mtime -2 | wc -l)
    if [ "$BACKUP_COUNT" -eq 0 ]; then
        warn "⚠️  警告: 过去 48 小时内无备份"
    fi
}

# ═══════════════════════════════════════════════════════════════════════
# 验证函数
# ═══════════════════════════════════════════════════════════════════════

do_verify() {
    local FILE="$1"
    if [ ! -f "$FILE" ]; then
        err "备份文件不存在: $FILE"
        exit 1
    fi

    echo -e "\n${GREEN}=== 备份完整性验证 ===${NC}"
    echo "  文件: $FILE"
    echo "  大小: $(du -h "$FILE" | cut -f1)"
    echo "  修改时间: $(stat -c %y "$FILE" 2>/dev/null || stat -f %Sm "$FILE")"

    # tar 完整性检查
    echo ""
    if tar -tzf "$FILE" > /dev/null 2>&1; then
        echo "  ✅ tar 归档结构完整"
    else
        echo "  ❌ tar 归档损坏或不是有效的 gzip 文件"
        exit 1
    fi

    # 校验和
    SHA_FILE="${FILE%.tar.gz}.sha256"
    if [ -f "${FILE}.sha256" ]; then
        SHA_FILE="${FILE}.sha256"
    elif [ -f "$BACKUP_DIR/$(basename "${FILE%.tar.gz}").sha256" ]; then
        SHA_FILE="$BACKUP_DIR/$(basename "${FILE%.tar.gz}").sha256"
    fi

    if [ -f "$SHA_FILE" ]; then
        echo "  校验和文件: $SHA_FILE"
        if sha256sum -c "$SHA_FILE" --status 2>/dev/null; then
            echo "  ✅ SHA256 校验通过"
        else
            echo "  ❌ SHA256 校验失败 — 文件可能已损坏"
            exit 1
        fi
    else
        warning "  ⚠️  校验和文件未找到，跳过 SHA256 验证"
        echo "  当前 SHA256: $(sha256sum "$FILE" | cut -d' ' -f1)"
    fi

    # 内容预览
    echo ""
    echo "  归档内容:"
    tar -tzf "$FILE" | head -20 | while read -r line; do
        echo "    $line"
    done
    echo ""
}

# ═══════════════════════════════════════════════════════════════════════
# 恢复函数
# ═══════════════════════════════════════════════════════════════════════

do_restore() {
    local FILE="$1"
    local AUTO_YES="${2:-false}"

    if [ ! -f "$FILE" ]; then
        err "备份文件不存在: $FILE"
        exit 1
    fi

    echo -e "\n${YELLOW}=== 数据库恢复 ===${NC}"
    echo "  备份文件: $FILE"
    echo "  目标数据库: ${DATABASE_URL:-$PROJECT_DIR/data/cost_control.db}"

    # 先验证备份完整性
    if ! tar -tzf "$FILE" > /dev/null 2>&1; then
        err "备份归档损坏，无法恢复"
        exit 1
    fi

    # 确认
    if [ "$AUTO_YES" != "true" ]; then
        echo ""
        echo -e "  ${RED}⚠️  警告: 此操作将覆盖现有数据库!${NC}"
        echo "  当前时间: $(date)"
        read -r -p "  确认恢复? (输入 'yes' 继续): " confirm
        if [ "$confirm" != "yes" ]; then
            echo "  已取消"
            exit 0
        fi
    fi

    # 创建临时目录解压
    TMPDIR=$(mktemp -d)
    trap 'rm -rf $TMPDIR' EXIT

    log "解压备份文件到临时目录..."
    tar -xzf "$FILE" -C "$TMPDIR"

    # 检查并恢复 SQLite
    DB_FILE=$(find "$TMPDIR" -maxdepth 1 -name "cost_control_*.db" -print -quit)
    if [ -n "$DB_FILE" ]; then
        log "恢复 SQLite 数据库: $DB_FILE"

        # 创建恢复前快照
        if [ -f "$PROJECT_DIR/data/cost_control.db" ]; then
            SNAPSHOT="$PROJECT_DIR/data/cost_control.db.pre_restore_$(date +%Y%m%d_%H%M%S)"
            cp "$PROJECT_DIR/data/cost_control.db" "$SNAPSHOT"
            log "  恢复前快照: $SNAPSHOT"
        fi

        cp "$DB_FILE" "$PROJECT_DIR/data/cost_control.db"
        log "  ✅ SQLite 恢复完成"

        # 验证恢复后数据库
        TABLE_COUNT=$(sqlite3 "$PROJECT_DIR/data/cost_control.db" "SELECT count(*) FROM sqlite_master WHERE type='table'" 2>/dev/null || echo "0")
        log "  恢复后表数量: $TABLE_COUNT"
    fi

    # 检查并恢复 PostgreSQL
    SQL_FILE=$(find "$TMPDIR" -maxdepth 1 -name "cost_control_*.sql" -print -quit)
    if [ -n "$SQL_FILE" ] && [ -n "${DATABASE_URL:-}" ] && [[ "$DATABASE_URL" == postgresql* ]]; then
        log "恢复 PostgreSQL 数据库..."
        if docker compose -f "$PROJECT_DIR/docker-compose.prod.yml" exec -T backend \
            psql "$DATABASE_URL" < "$SQL_FILE" 2>/dev/null; then
            log "  ✅ PostgreSQL 恢复完成"
        else
            err "  PostgreSQL 恢复失败"
        fi
    fi

    # 重启依赖服务
    if [ -f "$PROJECT_DIR/docker-compose.prod.yml" ]; then
        log "重启后端服务以应用恢复后的数据库..."
        docker compose -f "$PROJECT_DIR/docker-compose.prod.yml" restart backend 2>/dev/null || true
    fi

    log "✅ 恢复完成"
}

# ═══════════════════════════════════════════════════════════════════════
# 入口
# ═══════════════════════════════════════════════════════════════════════

case "${1:-backup}" in
    --verify)
        if [ -z "${2:-}" ]; then
            echo "用法: $0 --verify <备份文件>" >&2
            exit 1
        fi
        do_verify "$2"
        ;;
    --restore)
        if [ -z "${2:-}" ]; then
            echo "用法: $0 --restore <备份文件> [--yes]" >&2
            exit 1
        fi
        AUTO_YES="false"
        if [ "${3:-}" = "--yes" ] || [ "${3:-}" = "-y" ]; then
            AUTO_YES="true"
        fi
        do_restore "$2" "$AUTO_YES"
        ;;
    --help|-h)
        echo "AI Cost Control Expert — 备份与恢复工具 v2.0"
        echo ""
        echo "用法:"
        echo "  $0                        # 本地备份 + 验证"
        echo "  $0 --s3                   # 备份 + 上传到 S3"
        echo "  $0 --verify <文件>        # 验证备份完整性"
        echo "  $0 --restore <文件>        # 交互式恢复"
        echo "  $0 --restore <文件> --yes  # 自动确认恢复"
        ;;
    *)
        do_backup "$@"
        ;;
esac
