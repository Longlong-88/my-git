#!/bin/bash
# ============================================================================
# AI Cost Control Expert — 数据库 & 卷备份脚本
# ============================================================================
# 用法:
#   chmod +x scripts/backup.sh
#   ./scripts/backup.sh                       # 本地备份
#   ./scripts/backup.sh --s3                  # 本地备份 + 上传 S3
#   ./scripts/backup.sh --restore <备份文件>   # 恢复备份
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

GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

log() { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
err() { echo -e "${RED}[$(date +%H:%M:%S)]${NC} $1"; }

mkdir -p "$BACKUP_DIR"

# ── 数据库备份 ─────────────────────────────────────────────────────────────
if [ -f "$PROJECT_DIR/data/cost_control.db" ]; then
    log "备份 SQLite 数据库..."
    sqlite3 "$PROJECT_DIR/data/cost_control.db" ".backup '$BACKUP_DIR/cost_control_$TIMESTAMP.db'"
    log "SQLite 备份完成: cost_control_$TIMESTAMP.db"
fi

# ── PostgreSQL 备份 (如果使用) ─────────────────────────────────────────────
if [ -n "${DATABASE_URL:-}" ] && [[ "$DATABASE_URL" == postgresql* ]]; then
    log "备份 PostgreSQL..."
    docker compose -f "$PROJECT_DIR/docker-compose.prod.yml" exec -T backend \
        pg_dump "$DATABASE_URL" > "$BACKUP_DIR/cost_control_$TIMESTAMP.sql" 2>/dev/null || \
        err "PostgreSQL 备份失败 (可能需要 pg_dump)"
fi

# ── 卷备份 ─────────────────────────────────────────────────────────────────
log "备份 Docker 卷数据..."
tar -czf "$BACKUP_FILE" \
    -C "$BACKUP_DIR" "cost_control_$TIMESTAMP.db" "cost_control_$TIMESTAMP.sql" 2>/dev/null || \
    tar -czf "$BACKUP_FILE" -C "$BACKUP_DIR" "cost_control_$TIMESTAMP.db" 2>/dev/null

# 清理临时文件
rm -f "$BACKUP_DIR/cost_control_$TIMESTAMP.db" "$BACKUP_DIR/cost_control_$TIMESTAMP.sql" 2>/dev/null || true

# ── 保留策略: 保留最近 30 天 ──────────────────────────────────────────────
log "清理旧备份 (>30天)..."
find "$BACKUP_DIR" -name "cost-control-backup-*.tar.gz" -mtime +30 -delete 2>/dev/null || true

# ── S3 上传 ────────────────────────────────────────────────────────────────
if [ "${1:-}" = "--s3" ]; then
    if [ -n "${BACKUP_S3_BUCKET:-}" ]; then
        log "上传到 S3: $BACKUP_S3_BUCKET"
        aws s3 cp "$BACKUP_FILE" "s3://$BACKUP_S3_BUCKET/cost-control-backup-$TIMESTAMP.tar.gz" \
            --endpoint-url "${BACKUP_S3_ENDPOINT:-}" \
            2>/dev/null || err "S3 上传失败"
    else
        err "未设置 BACKUP_S3_BUCKET 环境变量，跳过 S3 上传"
    fi
fi

# ── 日志 ───────────────────────────────────────────────────────────────────
echo "$(date -Iseconds) Backup completed: $BACKUP_FILE ($(du -h "$BACKUP_FILE" | cut -f1))" >> "$LOG_FILE"
log "备份完成: $BACKUP_FILE"
