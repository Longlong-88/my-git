# AI Cost Control Expert — 完整部署与上线操作指南

> **适用版本**: v1.0  
> **目标读者**: 零基础小白到专业运维  
> **预计阅读时间**: 45 分钟  
> **全程耗时（首次部署）**: 约 30 分钟  
> **全程耗时（后续更新）**: 约 5 分钟  

---

## 📖 阅读指引

| 你的水平 | 建议阅读路径 |
|----------|-------------|
| 🟢 完全新手（不懂编程） | 从头到尾，按顺序操作，不要跳步 |
| 🟡 有基础（会命令行） | 跳到第三节"部署到服务器"，按需查阅前面的环境准备 |
| 🔴 专业运维 | 查看第九节"生产级部署架构"和第十节"监控与告警" |

---

## 目录

1. [基础概念 · 5 分钟了解项目](#一基础概念--5-分钟了解项目)
2. [环境准备 · 安装所需软件](#二环境准备--安装所需软件)
3. [本地开发部署 · 在自己的电脑上跑起来](#三本地开发部署--在自己的电脑上跑起来)
4. [前端开发环境 · React 前端启动](#四前端开发环境--react-前端启动)
5. [Docker 一键部署 · 最简单的上线方式](#五docker-一键部署--最简单的上线方式)
6. [服务器上线部署 · 从零到公网可访问](#六服务器上线部署--从零到公网可访问)
7. [HTTPS 证书配置 · 让网站更安全](#七https-证书配置--让网站更安全)
8. [数据库管理 · 备份、迁移与恢复](#八数据库管理--备份迁移与恢复)
9. [生产级部署架构 · 高可用方案](#九生产级部署架构--高可用方案)
10. [监控与告警 · 运维必备](#十监控与告警--运维必备)
11. [故障排查手册 · 常见问题速查](#十一故障排查手册--常见问题速查)
12. [安全加固清单 · 上线前检查](#十二安全加固清单--上线前检查)

---

## 一、基础概念 · 5 分钟了解项目

### 1.1 这是什么项目？

AI Cost Control Expert 是一套 **AI 开发成本监控与优化系统**。如果你在使用 Claude Code、ChatGPT 等 AI 编程工具，这套系统可以帮你：

- 📊 **实时监控**：每个 AI 会话花了多少钱，一目了然
- 🔍 **根因分析**：为什么这个月的 AI 费用暴涨？自动找出原因
- 💡 **省钱建议**：自动检测浪费，推荐用便宜模型、压缩提示词等
- 📈 **成本预测**：基于历史数据预测下个月花费
- 🚨 **预算告警**：超过预算自动发 Slack/邮件通知
- 📋 **PDF 报告**：一键生成成本分析报告

### 1.2 系统由哪些部分组成？

```
┌──────────────────────────────────────────────┐
│                   用户浏览器                    │
│           http://你的域名.com                   │
└──────────────────┬───────────────────────────┘
                   │ HTTPS
┌──────────────────▼───────────────────────────┐
│              Nginx 反向代理 (:80/:443)          │
│        处理 HTTPS + 静态文件 + 负载均衡         │
└──────┬──────────────────────┬────────────────┘
       │                      │
┌──────▼──────┐        ┌──────▼──────────────┐
│  React 前端  │        │  FastAPI 后端 (:8000) │
│   (SPA)      │───────▶│  REST API 服务       │
│  端口: 5173  │ API调用 │  处理所有业务逻辑     │
│  (开发环境)   │        │                      │
└──────────────┘        └──────┬───────────────┘
                               │
              ┌────────────────┼────────────────┐
              │                │                │
       ┌──────▼──────┐ ┌──────▼──────┐ ┌───────▼───────┐
       │  SQLite /    │ │   Redis     │ │  Prometheus + │
       │  PostgreSQL  │ │   (缓存)    │ │  Grafana      │
       │  (数据库)    │ │   (可选)    │ │  (监控/可选)   │
       └──────────────┘ └─────────────┘ └───────────────┘
```

### 1.3 前后端如何通信？

- 前端 (React) 通过 HTTP 请求调用后端 (FastAPI) 的 REST API
- 所有 API 路径以 `/api/v1/` 开头
- 认证方式：JWT Token（登录后获得，15 分钟过期后用 Refresh Token 续期）
- 后端默认端口 `8000`，前端开发服务器默认端口 `5173`

---

## 二、环境准备 · 安装所需软件

### 2.1 最小需求（❌ 不需要显卡）

| 软件 | 最低版本 | 用途 | 安装方式 |
|------|---------|------|---------|
| **Python** | 3.12+ | 运行后端服务 | 官网下载安装包 |
| **Node.js** | 20.x LTS | 运行前端开发 | 官网下载安装包 |
| **Git** | 2.40+ | 下载代码 | 官网下载安装包 |
| **Docker** (可选) | 24+ | 一键部署 | Docker Desktop |

### 2.2 Windows 用户 · 详细安装步骤

#### 第一步：安装 Python 3.12+

```
1. 打开浏览器，访问 https://www.python.org/downloads/
2. 点击黄色大按钮 "Download Python 3.12.x"
3. 下载完成后双击安装包
4. ⚠️ 重要：勾选底部的 "Add Python to PATH"（一定要勾！）
5. 点击 "Install Now"
6. 等待安装完成，点击 "Close"
```

**验证安装成功**：打开命令提示符（按 `Win+R`，输入 `cmd`，回车），输入：

```cmd
python --version
:: 应该显示：Python 3.12.x

pip --version
:: 应该显示：pip 24.x
```

#### 第二步：安装 Node.js

```
1. 访问 https://nodejs.org/
2. 点击左侧的 "LTS" 版本（长期支持版，推荐 20.x）
3. 下载完成后双击安装包
4. 一路点 "Next"，全部默认选项即可
5. 点击 "Install"，等待完成
```

**验证安装成功**：

```cmd
node --version
:: 应该显示：v20.x.x

npm --version
:: 应该显示：10.x.x
```

#### 第三步：安装 Git

```
1. 访问 https://git-scm.com/download/win
2. 下载 64-bit Git for Windows Setup
3. 双击安装包
4. 一路默认选项（如果看不懂，全部点 Next）
5. 安装完成
```

**验证安装成功**：

```cmd
git --version
:: 应该显示：git version 2.4x.x
```

#### 第四步（可选）：安装 Docker Desktop

```
1. 访问 https://www.docker.com/products/docker-desktop/
2. 下载 Windows 版本
3. 双击安装，按提示重启电脑
4. 启动 Docker Desktop，等待右下角图标变绿
```

### 2.3 macOS 用户 · 详细安装步骤

```bash
# 推荐使用 Homebrew 一键安装全部依赖
# 如果没有 Homebrew，先去 https://brew.sh 安装

# 安装 Python
brew install python@3.12

# 安装 Node.js
brew install node@20

# 安装 Git（通常已自带）
brew install git

# 可选：安装 Docker
brew install --cask docker
```

### 2.4 Linux 用户（Ubuntu/Debian）

```bash
# 更新软件源
sudo apt update

# 安装 Python 3.12
sudo apt install python3.12 python3.12-venv python3.12-dev

# 安装 Node.js 20.x
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs

# 安装 Git
sudo apt install git

# 可选：安装 Docker
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER  # 让当前用户免 sudo 使用 docker
```

---

## 三、本地开发部署 · 在自己的电脑上跑起来

> 🎯 目标：在本地启动后端 API 服务，浏览器能访问 http://localhost:8000/docs

### 3.1 下载项目代码

打开命令提示符（或终端），执行：

```bash
# 进入你想放项目的目录（比如桌面）
cd %USERPROFILE%\Desktop     # Windows
# cd ~/Desktop               # macOS/Linux

# 克隆项目
git clone <你的项目仓库地址>
cd AI-Cost-Control-Expert
```

> 💡 如果还没有线上仓库，直接把项目文件夹复制到你想要的位置即可。

### 3.2 创建 Python 虚拟环境

> 💡 **什么是虚拟环境？** 一个隔离的 Python 运行空间，防止不同项目的依赖冲突。每次开发本项目前需要激活。

**Windows：**

```cmd
# 1. 创建虚拟环境（首次执行，约 30 秒）
python -m venv .venv

# 2. 激活虚拟环境
.venv\Scripts\activate

# 看到命令行前面出现 (.venv) 即表示成功
```

**macOS / Linux：**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

> ⚠️ **以后每次新开终端窗口，都要先执行激活命令！** 忘记激活会导致 `ModuleNotFoundError`。

### 3.3 安装依赖包

```bash
# 确保虚拟环境已激活（命令行前有 (.venv)）
pip install -r requirements.txt

# 这步会下载 ~170 个 Python 包，首次约需 3-5 分钟
# 等待 "Successfully installed ..." 出现即完成
```

> 💡 如果下载速度太慢，可以用国内镜像：
> ```bash
> pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
> ```

### 3.4 配置环境变量（首次必须）

```bash
# 1. 复制示例配置文件
copy .env.example .env     # Windows
# cp .env.example .env      # macOS/Linux

# 2. 用记事本打开 .env 文件
notepad .env                # Windows
# open .env                 # macOS
```

编辑 `.env` 文件，至少设置以下内容：

```env
# 数据库路径（本地开发用 SQLite 即可）
COST_CONTROL_DB_PATH=data/cost_control.db

# JWT 密钥（⚠️ 生产环境务必改成随机字符串！）
COST_CONTROL_JWT_SECRET=your-random-secret-key-change-me

# 环境类型
COST_CONTROL_ENV=development

# （可选）如果你要用 AI 分析功能，填上 API Key
COST_CONTROL_LLM_API_KEY=sk-your-api-key-here
```

### 3.5 初始化数据库

```bash
# 运行数据库迁移（创建表结构）
python -m alembic upgrade heads

# 填充演示数据（可选，用于查看界面效果）
python scripts/seed_demo_data.py
```

### 3.6 启动后端服务

```bash
# 方式一：只启动 API 服务
python app.py --api

# 看到以下输出表示成功：
# ●  API  →  http://0.0.0.0:8000  (Docs: http://localhost:8000/docs)
# ● Ready  Press Ctrl+C to stop all services.

# 方式二：启动 API + Legacy Dashboard
python app.py --api --dashboard
```

### 3.7 验证后端是否正常

打开浏览器，依次访问：

| 地址 | 说明 | 期望结果 |
|------|------|---------|
| `http://localhost:8000/health` | 健康检查 | `{"status":"healthy"}` |
| `http://localhost:8000/docs` | API 文档 | Swagger UI 页面 |
| `http://localhost:8000/api/v1/overview` | 业务概览 | JSON 数据（需先登录） |

---

## 四、前端开发环境 · React 前端启动

### 4.1 安装前端依赖

打开**新的**命令提示符窗口（不要关后端那个），执行：

```bash
# 进入前端目录
cd frontend

# 安装依赖（首次约 2-3 分钟）
npm install

# 等待 "added xxx packages" 出现即完成
```

> 💡 如果 `npm install` 很慢，设置国内镜像：
> ```bash
> npm config set registry https://registry.npmmirror.com
> ```

### 4.2 配置前端环境变量

```bash
# 复制环境变量模板
copy .env.example .env     # Windows
# cp .env.example .env      # macOS/Linux
```

编辑 `frontend/.env`：

```env
# 后端 API 地址（开发环境指向本地）
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

### 4.3 启动前端开发服务器

```bash
npm run dev

# 看到以下输出表示成功：
# VITE vX.X.X  ready in xxx ms
# ➜  Local:   http://localhost:5173/
```

### 4.4 访问前端

打开浏览器，访问 `http://localhost:5173`

```
1. 首次访问会进入登录页
2. 用户名/密码（演示数据）：admin@example.com / admin123
3. 登录后看到 Dashboard 仪表盘
```

### 4.5 前端生产构建

```bash
# 构建生产版本（输出到 frontend/dist/）
npm run build

# 构建产物可以直接部署到 Nginx 或任何静态文件服务器
```

---

## 五、Docker 一键部署 · 最简单的上线方式

> 🎯 Docker 方式不需要安装 Python/Node.js，只需 Docker Desktop 一个软件即可。

### 5.1 前置条件

确保 Docker Desktop 已安装并正在运行（右下角图标是绿色的）。

```bash
# 验证 Docker 可用
docker --version
docker compose version
```

### 5.2 一键启动全部服务

```bash
cd AI-Cost-Control-Expert

# 启动核心服务（nginx + api + dashboard）
docker compose up -d

# 查看启动状态
docker compose ps

# 应该看到 nginx、api、dashboard 三个服务状态为 "Up"
```

### 5.3 不同场景的启动命令

```bash
# 最小部署（仅 nginx + api）
docker compose up -d nginx api

# 标准部署（nginx + api + dashboard）
docker compose up -d

# 完整部署（含 Redis + 定时分析器）
docker compose --profile full up -d

# 监控部署（含 Prometheus + Grafana）
docker compose --profile monitoring up -d

# 生产部署（含 Let's Encrypt 证书自动续期）
docker compose --profile production up -d

# 全部服务
docker compose --profile full --profile monitoring --profile production up -d
```

### 5.4 查看日志

```bash
# 查看所有服务日志
docker compose logs

# 只看 API 日志（实时跟踪）
docker compose logs -f api

# 查看最近 50 行
docker compose logs --tail=50 api
```

### 5.5 停止服务

```bash
# 停止所有服务
docker compose down

# 停止并删除数据卷（⚠️ 数据库内容会被清空！）
docker compose down -v
```

### 5.6 更新部署

```bash
# 拉取最新代码后重新构建
docker compose build --no-cache
docker compose up -d
```

---

## 六、服务器上线部署 · 从零到公网可访问

> 🎯 目标：把项目部署到云服务器，任何人都能通过域名访问。

### 6.1 选择服务器

推荐配置（满足 100 人同时使用）：

| 配置项 | 最低 | 推荐 |
|--------|------|------|
| CPU | 1 核 | 2 核 |
| 内存 | 1 GB | 2 GB |
| 硬盘 | 20 GB SSD | 40 GB SSD |
| 系统 | Ubuntu 22.04 LTS | Ubuntu 24.04 LTS |
| 带宽 | 1 Mbps | 5 Mbps |

推荐云服务商（国内）：
- 阿里云 ECS（约 ¥60/月 起）
- 腾讯云 CVM
- 华为云 ECS

推荐云服务商（国外）：
- AWS EC2 t3.small
- DigitalOcean Droplet ($6/月)
- Vultr

### 6.2 服务器初始化（Ubuntu 为例）

#### 第一步：SSH 连接到服务器

```bash
# 本地电脑上执行
ssh root@你的服务器IP

# 首次连接会问 "Are you sure you want to continue connecting?"
# 输入 yes 回车
```

#### 第二步：创建非 root 用户（安全最佳实践）

```bash
# 创建新用户
adduser deploy

# 加入 sudo 组
usermod -aG sudo deploy

# 切换到新用户
su - deploy
```

#### 第三步：更新系统并安装基础软件

```bash
sudo apt update && sudo apt upgrade -y

# 安装必需工具
sudo apt install -y curl wget git vim ufw
```

#### 第四步：配置防火墙

```bash
# 启用 ufw 防火墙
sudo ufw allow 22/tcp      # SSH
sudo ufw allow 80/tcp      # HTTP
sudo ufw allow 443/tcp     # HTTPS
sudo ufw enable

# 确认规则
sudo ufw status
```

### 6.3 安装 Docker

```bash
# 官方安装脚本（一键搞定）
curl -fsSL https://get.docker.com | sudo sh

# 让当前用户免 sudo 使用 docker
sudo usermod -aG docker $USER

# ⚠️ 重要：退出 SSH 并重新登录，使权限生效
exit
ssh deploy@你的服务器IP
```

### 6.4 部署项目

```bash
# 克隆代码
git clone <你的项目仓库地址> /home/deploy/cost-control
cd /home/deploy/cost-control

# 配置环境变量
cp .env.example .env
nano .env  # 编辑配置，见下方说明
```

`.env` 文件生产环境配置：

```env
# 数据库（可以用 SQLite 或 PostgreSQL）
DATABASE_URL=sqlite:////home/deploy/cost-control/data/cost_control.db
# 如果用 PostgreSQL: DATABASE_URL=postgresql://user:pass@postgres:5432/costcontrol

# JWT 密钥（⚠️ 务必改！用随机生成的 64 位字符串）
COST_CONTROL_JWT_SECRET=这里填你生成的随机密钥

# 环境
COST_CONTROL_ENV=production

# API 端口
COST_CONTROL_API_PORT=8000

# 日志文件
COST_CONTROL_LOG_FILE=/home/deploy/cost-control/data/cost_control.log

# 前端 URL（用于 CORS）
COST_CONTROL_CORS_ORIGINS=https://你的域名.com
```

生成随机密钥：
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
```

### 6.5 启动服务

```bash
# 生产模式启动
docker compose --profile production up -d

# 检查状态
docker compose ps

# 查看日志确认无报错
docker compose logs api | tail -20
```

### 6.6 配置域名 DNS

在域名服务商（阿里云/Cloudflare 等）添加 DNS 记录：

| 类型 | 主机记录 | 记录值 | TTL |
|------|---------|--------|-----|
| A | @ | 你的服务器 IP | 600 |
| A | www | 你的服务器 IP | 600 |

配置完成后等几分钟，DNS 生效后用 `http://你的域名.com` 访问。

---

## 七、HTTPS 证书配置 · 让网站更安全

### 7.1 使用 Let's Encrypt 免费证书

```bash
# 确保 certbot 服务正在运行
docker compose --profile production ps certbot

# 首次申请证书（确保域名已正确解析到服务器 IP）
docker compose run --rm certbot certonly \
  --webroot \
  --webroot-path=/var/www/certbot \
  -d 你的域名.com \
  -d www.你的域名.com \
  --email 你的邮箱@example.com \
  --agree-tos \
  --no-eff-email
```

### 7.2 启用 HTTPS

Nginx 配置已预先准备好 SSL 模板。确认 `nginx/` 目录下有 SSL 证书后：

```bash
# 重新加载 Nginx
docker compose exec nginx nginx -s reload
```

证书会自动续期（certbot 每 12 小时检查一次）。

### 7.3 阿里云/腾讯云 SSL 证书

如果你在阿里云或腾讯云购买了 SSL 证书：

```bash
# 1. 下载 Nginx 格式的证书（.pem 和 .key 文件）
# 2. 上传到服务器
scp your-domain.pem deploy@服务器:/home/deploy/cost-control/nginx/ssl/
scp your-domain.key deploy@服务器:/home/deploy/cost-control/nginx/ssl/

# 3. 修改 nginx 配置指向你的证书
# 4. 重启 Nginx
docker compose restart nginx
```

---

## 八、数据库管理 · 备份、迁移与恢复

### 8.1 手动备份（SQLite）

```bash
# 方式一：使用项目自带脚本
python scripts/backup_db.py --output ./backups

# 方式二：直接复制文件
cp data/cost_control.db data/backups/cost_control_$(date +%Y%m%d).db
```

### 8.2 自动备份（Docker 环境）

项目自带定时备份（APScheduler），默认每天凌晨 3:00 UTC 自动备份。

在 `config/settings.yaml` 中配置：

```yaml
scheduled_reports:
  backup_enabled: true
  backup_retention_days: 14    # 保留 14 天
  backup_path: /app/data/backups/
```

### 8.3 恢复数据库

```bash
# 1. 停止服务
docker compose down

# 2. 恢复备份
cp data/backups/cost_control_20260613.db data/cost_control.db

# 3. 重启服务
docker compose up -d
```

### 8.4 SQLite 迁移到 PostgreSQL

当你的数据量增长到需要 PostgreSQL 时：

```bash
# 1. 使用 PostgreSQL profile 启动
docker compose --profile postgres up -d postgres

# 2. 修改 .env
# DATABASE_URL=postgresql://costcontrol:costcontrol@postgres:5432/costcontrol

# 3. 运行迁移
docker compose exec api python -m alembic upgrade heads

# 4. 数据迁移（需要手动处理）
# 推荐使用 pgloader 工具或手动编写迁移脚本
```

---

## 九、生产级部署架构 · 高可用方案

### 9.1 单机部署架构（适合 < 100 用户）

```
┌─────────────────────────────────────────┐
│            服务器 (2核4GB)                │
│                                          │
│  ┌────────────────────────────────────┐  │
│  │         Nginx (:80/:443)           │  │
│  │   反向代理 + SSL + Gzip + 限流      │  │
│  └──────────┬──────────┬──────────────┘  │
│             │          │                  │
│  ┌──────────▼──┐ ┌─────▼──────────────┐  │
│  │  Frontend   │ │  API (2 workers)   │  │
│  │  (静态文件)  │ │  :8000             │  │
│  └─────────────┘ └─────┬──────────────┘  │
│                        │                  │
│         ┌──────────────┼──────────────┐   │
│  ┌──────▼──────┐ ┌─────▼──────┐ ┌────▼──┐│
│  │  SQLite     │ │   Redis    │ │监控栈 ││
│  │  / PG       │ │   (可选)   │ │(可选) ││
│  └─────────────┘ └────────────┘ └───────┘│
└─────────────────────────────────────────┘
```

### 9.2 多机部署架构（适合 > 500 用户）

```
                  ┌──────────────┐
                  │   CDN / WAF  │
                  └──────┬───────┘
                         │
              ┌──────────▼──────────┐
              │   负载均衡 (Nginx)    │
              │   / HAProxy / ALB   │
              └──────┬──────┬───────┘
                     │      │
        ┌────────────▼┐ ┌───▼────────────┐
        │  API #1     │ │  API #2        │
        │  服务器 A    │ │  服务器 B       │
        └──────┬───────┘ └───┬────────────┘
               │             │
        ┌──────▼─────────────▼──────┐
        │     PostgreSQL (主从)      │
        │     + Redis Cluster       │
        └───────────────────────────┘
```

### 9.3 环境变量参考

全部可用的 `COST_CONTROL_*` 环境变量：

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `COST_CONTROL_DB_PATH` | 数据库路径 | `data/cost_control.db` |
| `COST_CONTROL_API_PORT` | API 端口 | `8000` |
| `COST_CONTROL_DASHBOARD_PORT` | Dashboard 端口 | `8501` |
| `COST_CONTROL_LOG_LEVEL` | 日志级别 | `INFO` |
| `COST_CONTROL_LOG_FILE` | 日志文件路径 | `data/cost_control.log` |
| `COST_CONTROL_ENV` | 运行环境 | `development` |
| `COST_CONTROL_JWT_SECRET` | JWT 签名密钥 | (随机生成) |
| `COST_CONTROL_CORS_ORIGINS` | 允许的跨域来源 | `*` |
| `DATABASE_URL` | 完整数据库 URL | (由 DB_PATH 构造) |
| `REDIS_URL` | Redis 连接地址 | (无) |
| `COST_CONTROL_CACHE_TTL` | 缓存过期秒数 | `300` |

---

## 十、监控与告警 · 运维必备

### 10.1 健康检查端点

| 端点 | 说明 | 示例 |
|------|------|------|
| `GET /health` | 基础健康检查 | `curl http://localhost:8000/health` |
| `GET /api/v1/monitoring/status` | 全栈监控状态 | Sentry/Redis/Prometheus 连接状态 |
| `GET /metrics` | Prometheus 指标 | 业务 + HTTP 指标 |

### 10.2 Prometheus + Grafana

```bash
# 启动监控栈
docker compose --profile monitoring up -d

# Grafana 访问
# URL: http://你的服务器IP:3000
# 用户名: admin
# 密码: admin（首次登录后强制修改）

# 预置仪表盘：
# - API Overview：QPS、延迟、错误率
# - Cost Metrics：Token 消耗、成本趋势
# - Budget Alerts：预算使用率、告警历史
```

### 10.3 配置告警通知

#### Slack 告警

在 `config/settings.yaml` 中配置：

```yaml
notifications:
  slack_webhook_url: "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
  enabled: true
```

#### 邮件告警

```yaml
notifications:
  email:
    smtp_host: "smtp.gmail.com"
    smtp_port: 587
    smtp_user: "your-email@gmail.com"
    smtp_password: "your-app-password"
    recipients:
      - "admin@example.com"
```

### 10.4 日志管理

```bash
# 查看结构化日志（JSON 格式）
tail -f data/cost_control.log | python -m json.tool

# 搜索错误日志
grep '"level": "ERROR"' data/cost_control.log

# 查看某时间段的日志
grep "2026-06-13" data/cost_control.log
```

---

## 十一、故障排查手册 · 常见问题速查

### 问题 1：后端启动报 `ModuleNotFoundError: No module named 'xxx'`

```bash
# 原因：忘记激活虚拟环境或依赖未安装
# 解决：
.venv\Scripts\activate   # Windows
source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

### 问题 2：前端加载空白页

```
检查步骤：
1. 打开浏览器开发者工具 (F12) → Console 标签
2. 看是否有红色报错
3. 常见原因：
   - API 没启动 → 确认 http://localhost:8000/health 是否可访问
   - CORS 错误 → 确认 backend .env 中 CORS_ORIGINS 包含前端地址
   - 端口被占用 → 换端口
```

### 问题 3：数据库被锁定 (database is locked)

```bash
# SQLite 并发写入冲突
# 解决：
# 1. 确保 WAL 模式已启用
sqlite3 data/cost_control.db "PRAGMA journal_mode=WAL;"

# 2. 减少同时写入的进程数
# 3. 考虑迁移到 PostgreSQL
```

### 问题 4：Docker 容器启动后立即退出

```bash
# 查看退出原因
docker compose logs api

# 常见原因：
# - .env 文件缺失或配置错误
# - 端口冲突（8000 已被占用）
# - 数据库文件权限问题
```

### 问题 5：登录后很快被踢出

```
原因：JWT Token 过期
- Access Token 默认 15 分钟过期
- 前端会自动用 Refresh Token 续期
- 如果 Refresh Token 也过期，需要重新登录
- 检查服务器时间是否正确（时间不同步会导致 Token 立即过期）
```

### 问题 6：npm install 失败

```bash
# 清除缓存重试
npm cache clean --force
rm -rf node_modules package-lock.json
npm install

# 还是失败？设置国内镜像
npm config set registry https://registry.npmmirror.com
npm install
```

### 问题 7：pip install 极慢或超时

```bash
# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn
```

---

## 十二、安全加固清单 · 上线前必查

### 🔴 上线前必须完成（P0）

- [ ] **修改 JWT 密钥**：`.env` 中 `COST_CONTROL_JWT_SECRET` 使用随机生成的长字符串
- [ ] **修改默认管理员密码**：`admin@example.com` 的密码必须修改
- [ ] **启用 HTTPS**：配置 SSL 证书，禁止 HTTP 明文传输
- [ ] **防火墙配置**：仅开放 22、80、443 端口
- [ ] **关闭 Debug 模式**：`COST_CONTROL_ENV=production`
- [ ] **数据库备份**：确认自动备份脚本正常运行
- [ ] **CORS 限制**：`COST_CONTROL_CORS_ORIGINS` 设置为你的域名，不要用 `*`

### 🟡 强烈建议完成（P1）

- [ ] **配置日志轮转**：防止日志文件撑满磁盘
- [ ] **配置监控告警**：Prometheus + Grafana + Slack 通知
- [ ] **定期安全扫描**：`bandit -r src/` 检查 Python 代码
- [ ] **依赖漏洞检查**：`pip-audit` 扫描已知漏洞
- [ ] **数据库迁移到 PostgreSQL**：生产环境不建议用 SQLite
- [ ] **Redis 缓存层上线**：提升响应速度

### 🔵 建议优化（P2）

- [ ] **配置 CDN**：前端静态资源使用 CDN 加速
- [ ] **WAF 防护**：Web 应用防火墙防攻击
- [ ] **多地域部署**：多台服务器 + 负载均衡
- [ ] **自动化 CI/CD**：Git Push 自动测试 + 部署
- [ ] **Sentry 集成**：前端 + 后端错误监控

---

## 📋 附录

### A. 常用命令速查表

```bash
# === 本地开发 ===
python app.py --api              # 启动后端
cd frontend && npm run dev       # 启动前端
python app.py --analyze          # 运行成本分析
python app.py --report           # 生成 PDF 报告
python app.py --status           # 查看项目状态

# === 测试 ===
pytest                           # 运行全部后端测试
pytest tests/unit -q             # 单元测试
pytest tests/integration -q      # 集成测试
cd frontend && npm test          # 前端测试

# === 代码质量 ===
ruff check src/                  # Python lint
mypy src/                        # Python 类型检查
cd frontend && npx tsc --noEmit  # TypeScript 类型检查

# === Docker ===
docker compose up -d             # 启动
docker compose down              # 停止
docker compose logs -f api       # 查看日志
docker compose ps                # 查看状态
docker compose build --no-cache  # 重新构建
```

### B. 目录结构速查

```
AI-Cost-Control-Expert/
├── .env                     # 环境变量配置（不入 git）
├── .env.example             # 环境变量模板
├── app.py                   # 统一启动入口
├── pyproject.toml           # Python 项目配置
├── requirements.txt         # Python 依赖清单
├── Dockerfile               # Docker 镜像构建文件
├── docker-compose.yml       # Docker 服务编排
│
├── config/                  # 配置文件
│   ├── settings.yaml        # 运行时配置
│   └── pricing.yaml         # AI 模型定价
│
├── src/                     # 后端源代码
│   ├── api/                 # FastAPI 路由（20 个域）
│   ├── core/                # 核心基础设施
│   ├── services/            # 业务逻辑层
│   └── ...
│
├── frontend/                # React 前端
│   ├── src/pages/           # 页面组件（19 页）
│   ├── src/components/      # UI 组件（30+ 个）
│   └── package.json         # Node.js 依赖
│
├── tests/                   # 后端测试
├── data/                    # 运行时数据（自动生成）
├── docs/                    # 文档
└── scripts/                 # 工具脚本
```

### C. 技术栈总览

| 层级 | 技术 | 版本 |
|------|------|------|
| 后端框架 | FastAPI | 0.136 |
| 前端框架 | React | 19.2 |
| 构建工具 | Vite | 8.0 |
| 数据库 ORM | SQLAlchemy | 2.0 |
| 认证 | PyJWT + bcrypt | JWT RS256 |
| 前端状态 | TanStack Query + Zustand | v5 |
| UI 组件 | @base-ui/react + 自研 Glass | v1.5 |
| 图表 | Recharts | 3.8 |
| 国际化 | i18next | 26.3 |
| 容器化 | Docker + Compose | v24+ |
| 监控 | Prometheus + Grafana + Sentry | v2 |
| 日志 | 结构化 JSON (自研) | - |
| 测试 | pytest + Vitest + Playwright | v9 |

---

> **最后更新**: 2026-06-13  
> **维护**: AI Cost Control Expert Team  
> **反馈**: 欢迎提交 Issue 或 PR 改进本文档
