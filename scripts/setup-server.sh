#!/bin/bash
# ============================================================================
# AI Cost Control Expert — 服务器初始化脚本
# ============================================================================
# 适用: 全新 Ubuntu 22.04 / Debian 12 服务器 (阿里云 ECS / AWS EC2)
# 用法:
#   chmod +x scripts/setup-server.sh
#   sudo ./scripts/setup-server.sh
# ============================================================================
set -euo pipefail

# ── 安全检查: 必须以 root 运行 ─────────────────────────────────────────────
if [ "$(id -u)" -ne 0 ]; then
    echo "请用 sudo 运行此脚本: sudo $0"
    exit 1
fi

RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
NC='\033[0m'
log() { echo -e "${GREEN}[✓]${NC} $1"; }
info() { echo -e "${CYAN}[→]${NC} $1"; }

# ── 可配置参数 ──────────────────────────────────────────────────────────────
APP_USER="${APP_USER:-costcontrol}"
APP_DIR="${APP_DIR:-/opt/cost-control}"
DOMAIN="${DOMAIN:-costcontrol.cc}"
EMAIL="${EMAIL:-admin@costcontrol.cc}"

echo ""
echo "══════════════════════════════════════════════════"
echo "  AI Cost Control Expert — 服务器初始化"
echo "══════════════════════════════════════════════════"
echo ""
echo "  应用用户: $APP_USER"
echo "  安装目录: $APP_DIR"
echo "  域名:     $DOMAIN"
echo "  联系邮箱: $EMAIL"
echo ""

# ── 1. 系统更新 & 基础工具 ──────────────────────────────────────────────────
info "更新系统并安装基础工具..."
apt-get update -qq
apt-get upgrade -y -qq
apt-get install -y -qq \
    curl wget git vim htop net-tools \
    ca-certificates gnupg lsb-release \
    ufw fail2ban unattended-upgrades \
    software-properties-common
log "系统更新完成"

# ── 2. 安装 Docker ──────────────────────────────────────────────────────────
info "安装 Docker..."
if ! command -v docker &>/dev/null; then
    curl -fsSL https://get.docker.com | sh
    systemctl enable docker
    systemctl start docker
    log "Docker 安装完成"
else
    log "Docker 已安装: $(docker --version)"
fi

# ── 3. 创建应用用户 ─────────────────────────────────────────────────────────
info "创建应用用户: $APP_USER"
if ! id -u "$APP_USER" &>/dev/null; then
    useradd -r -m -d "$APP_DIR" -s /bin/bash "$APP_USER"
    usermod -aG docker "$APP_USER"
    log "用户 $APP_USER 已创建并加入 docker 组"
else
    log "用户 $APP_USER 已存在"
fi

# ── 4. 设置项目目录 ────────────────────────────────────────────────────────
info "设置项目目录..."
mkdir -p "$APP_DIR" "$APP_DIR/backups" "$APP_DIR/nginx/ssl"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"

# ── 5. 配置防火墙 ───────────────────────────────────────────────────────────
info "配置防火墙..."
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp comment "SSH"
ufw allow 80/tcp comment "HTTP"
ufw allow 443/tcp comment "HTTPS"
ufw --force enable
log "防火墙配置完成"

# ── 6. 配置 fail2ban ───────────────────────────────────────────────────────
info "配置 fail2ban..."
cat > /etc/fail2ban/jail.local << 'FAIL2BAN'
[sshd]
enabled = true
port = ssh
filter = sshd
logpath = /var/log/auth.log
maxretry = 5
bantime = 3600
findtime = 600

[nginx-http-auth]
enabled = true
port = http,https
filter = nginx-http-auth
logpath = /var/log/nginx/error.log
maxretry = 3
bantime = 1800
FAIL2BAN
systemctl enable fail2ban
systemctl restart fail2ban
log "fail2ban 配置完成"

# ── 7. 系统调优 ────────────────────────────────────────────────────────────
info "系统调优..."

# 增加文件描述符限制
cat >> /etc/security/limits.conf << 'LIMITS'
* soft nofile 65535
* hard nofile 65535
* soft nproc 65535
* hard nproc 65535
LIMITS

# 内核调优 (网络 & 内存)
cat >> /etc/sysctl.d/99-cost-control.conf << 'SYSCTL'
# 网络调优
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 4096
net.ipv4.tcp_fin_timeout = 15
net.ipv4.tcp_tw_reuse = 1
net.ipv4.ip_local_port_range = 1024 65535

# 连接追踪
net.netfilter.nf_conntrack_max = 262144

# 虚拟内存
vm.swappiness = 10
vm.dirty_ratio = 15
vm.dirty_background_ratio = 5
SYSCTL
sysctl -p /etc/sysctl.d/99-cost-control.conf
log "系统调优完成"

# ── 8. SSL 证书 (Let's Encrypt) ─────────────────────────────────────────────
info "获取 SSL 证书..."
if [ ! -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
    # 安装 certbot
    snap install core 2>/dev/null || true
    snap refresh core 2>/dev/null || true
    apt-get install -y -qq certbot 2>/dev/null || snap install --classic certbot

    # 停止可能占用 80 端口的服务
    docker compose -f "$APP_DIR/docker-compose.prod.yml" stop nginx 2>/dev/null || true

    # 获取证书
    certbot certonly --standalone \
        -d "$DOMAIN" \
        -d "www.$DOMAIN" \
        --email "$EMAIL" \
        --agree-tos \
        --non-interactive

    # 复制到 nginx 目录
    cp /etc/letsencrypt/live/"$DOMAIN"/fullchain.pem "$APP_DIR/nginx/ssl/cert.pem"
    cp /etc/letsencrypt/live/"$DOMAIN"/privkey.pem "$APP_DIR/nginx/ssl/key.pem"
    chmod 600 "$APP_DIR/nginx/ssl/key.pem"

    log "SSL 证书已获取并安装"
else
    log "SSL 证书已存在: /etc/letsencrypt/live/$DOMAIN/"
fi

# ── 9. 日志轮转 ─────────────────────────────────────────────────────────────
info "配置日志轮转..."
cat > /etc/logrotate.d/cost-control << LOGROTATE
/var/log/nginx/cost-control-*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    sharedscripts
    postrotate
        docker compose -f $APP_DIR/docker-compose.prod.yml exec -T nginx nginx -s reopen 2>/dev/null || true
    endscript
}
LOGROTATE
log "日志轮转配置完成"

# ── 10. 自动更新 (仅安全更新) ──────────────────────────────────────────────
info "配置自动安全更新..."
cat > /etc/apt/apt.conf.d/50unattended-upgrades << 'AUTOUP'
Unattended-Upgrade::Allowed-Origins {
    "${distro_id}:${distro_codename}-security";
};
Unattended-Upgrade::Automatic-Reboot "false";
Unattended-Upgrade::Remove-Unused-Dependencies "true";
AUTOUP
log "自动安全更新已配置"

echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  ✅ 服务器初始化完成！${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  下一步:"
echo "    su - $APP_USER"
echo "    cd $APP_DIR"
echo "    git clone https://github.com/burtonchen/ai-cost-control-expert.git ."
echo "    cp .env.production.example .env.production"
echo "    vim .env.production   # 填入真实值"
echo "    ./scripts/deploy.sh --full"
echo ""
