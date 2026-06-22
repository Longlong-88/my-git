# AI Cost Control Expert — 配置与使用指南

> **适用人群**：小白开发者 · 资深工程师 · 团队负责人 · DevOps/SRE
>
> **版本**：v1.0.0 | **更新日期**：2026-06-22

---

## 目录

- [1. 项目速览](#1-项目速览)
- [2. 小白快速上手（5 分钟跑起来）](#2-小白快速上手5-分钟跑起来)
- [3. 配置体系深度解析](#3-配置体系深度解析)
  - [3.1 配置层级与优先级](#31-配置层级与优先级)
  - [3.2 环境变量完整参考](#32-环境变量完整参考)
  - [3.3 settings.yaml 逐块详解](#33-settingsyaml-逐块详解)
  - [3.4 模型定价配置](#34-模型定价配置)
  - [3.5 多环境配置切换](#35-多环境配置切换)
- [4. 开发工作流](#4-开发工作流)
  - [4.1 日常命令速查](#41-日常命令速查)
  - [4.2 测试体系](#42-测试体系)
  - [4.3 代码质量门禁](#43-代码质量门禁)
  - [4.4 数据库迁移](#44-数据库迁移)
- [5. 部署指南](#5-部署指南)
  - [5.1 Docker 部署（推荐）](#51-docker-部署推荐)
  - [5.2 裸机部署](#52-裸机部署)
  - [5.3 生产环境 Checklist](#53-生产环境-checklist)
  - [5.4 Nginx 反向代理](#54-nginx-反向代理)
  - [5.5 可观测性（Prometheus + Grafana + Sentry）](#55-可观测性prometheus--grafana--sentry)
- [6. 团队协作](#6-团队协作)
  - [6.1 推荐的 Git 工作流](#61-推荐的-git-工作流)
  - [6.2 CI/CD 流水线](#62-cicd-流水线)
  - [6.3 代码审查清单](#63-代码审查清单)
  - [6.4 多组织与权限管理](#64-多组织与权限管理)
- [7. API 接口速览](#7-api-接口速览)
- [8. 前端开发指南](#8-前端开发指南)
- [9. 常见问题与排错](#9-常见问题与排错)
- [附录 A：CLI 命令完整参考](#附录-acli-命令完整参考)
- [附录 B：目录结构图谱](#附录-b目录结构图谱)

---

## 1. 项目速览

### 这是什么？

**AI Cost Control Expert** 是一个 LLM API 成本监控与优化平台。它实时追踪每一次 AI 调用的 Token 消耗和费用，提供预算预警、成本分析、优化建议和报告生成。

### 核心能力一览

| 能力 | 说明 |
|------|------|
| 📊 **实时成本追踪** | 自动记录 Token 用量，支持 DeepSeek / OpenAI / Anthropic / Ollama |
| 💰 **多模型计价** | 内置定价表，支持折扣、缓存命中计费，可自定义添加模型 |
| 🎯 **预算管控** | 按月/按项目设定预算红线，超支前 Slack/邮件预警 |
| 📈 **高级分析** | 6 维度成本归因 + 5 种预测算法 + 3 种异常检测 |
| 🤖 **智能优化** | AI 驱动的省钱建议，支持一键自动应用 |
| 📄 **报告生成** | 定时/手动生成 PDF 报告，自动推送 |
| 🌐 **Web 仪表盘** | React 19 前端，17 个页面，Apple Glassmorphism 设计 |
| 🔐 **企业级安全** | JWT 认证、RBAC 权限、敏感数据脱敏、非 root 容器运行 |

### 技术栈

```
前端：React 19 + TypeScript + Vite + Tailwind CSS + Radix UI + Zustand
后端：Python 3.12+ / FastAPI / SQLAlchemy / Pydantic v2
数据：SQLite（开发/小规模）/ PostgreSQL（生产）+ Redis 缓存
测试：pytest（1074 个测试）+ schemathesis 契约测试
质量：Ruff lint + Mypy type check + pre-commit hooks
部署：Docker 多阶段构建 + docker-compose 编排 + Nginx 反向代理
监控：Prometheus + Grafana + Sentry + 结构化日志
```

---

## 2. 小白快速上手（5 分钟跑起来）

> **前提**：你有一台装了 Python 3.12+ 和 Node.js 20+ 的电脑（Windows/Mac/Linux 均可）。

### 第一步：克隆项目

```bash
git clone https://github.com/user/ai-cost-control-expert.git
cd ai-cost-control-expert
```

### 第二步：配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env，至少填上你的 DeepSeek API Key
# 用任意文本编辑器打开 .env，找到下面这行：
DEEPSEEK_API_KEY=sk-your-key-here
```

### 第三步：安装依赖

```bash
# 方式 A：使用 Make（推荐）
make install

# 方式 B：手动安装
pip install -e ".[dev]"
cd frontend && npm ci && cd ..
```

### 第四步：初始化数据库 + 填充演示数据

```bash
make seed
```

这会创建 SQLite 数据库并写入 14 天的模拟数据，方便你立刻看到效果。

### 第五步：启动服务

```bash
# 启动后端 API（端口 8000）
make api

# 另开一个终端，启动前端开发服务器
cd frontend && npm run dev
```

### 第六步：打开浏览器

| 服务 | 地址 |
|------|------|
| 前端仪表盘 | http://localhost:5173 |
| API 文档 (Swagger) | http://localhost:8000/docs |
| 健康检查 | http://localhost:8000/health |

> 🎉 **恭喜！** 你已经成功运行了 AI Cost Control Expert。接下来可以浏览仪表盘、查看成本分析、尝试各种功能。

---

## 3. 配置体系深度解析

### 3.1 配置层级与优先级

项目采用 **YAML 文件 + 环境变量** 双层配置体系，优先级从高到低：

```
环境变量 (COST_CONTROL_*)
    ↓ 覆盖
settings.{env}.yaml  (环境特定配置)
    ↓ 覆盖
settings.yaml        (默认配置)
    ↓ 兜底
代码内硬编码默认值
```

**加载逻辑**：
1. 始终加载 `config/settings.yaml` 作为基线
2. 如果设置了 `COST_CONTROL_ENV=dev`，额外加载 `config/settings.dev.yaml` 覆盖同名键
3. 所有 `COST_CONTROL_*` 环境变量最终覆盖 YAML 中的对应值

> **设计原则**：敏感信息（密钥、密码）只能通过环境变量传入，**严禁**写入 YAML 文件并提交到 Git。

### 3.2 环境变量完整参考

#### 必填变量

| 变量名 | 说明 | 示例值 |
|--------|------|--------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | `sk-xxxxxxxxxxxxxxxx` |

#### 运行环境

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `COST_CONTROL_ENV` | (空) | 环境标识：`dev` / `staging` / `prod` |
| `COST_CONTROL_SETTINGS_PATH` | `config/settings.yaml` | 主配置文件路径 |
| `COST_CONTROL_HOT_RELOAD` | (空) | 设为 `true` 开启配置热加载 |

#### 数据库

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `COST_CONTROL_DB_PATH` | `data/cost_control.db` | SQLite 数据库文件路径 |
| `DATABASE_URL` | (空) | PostgreSQL 连接串，设置后优先于 SQLite |

#### API 服务

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `COST_CONTROL_API_HOST` | `0.0.0.0` | API 监听地址 |
| `COST_CONTROL_API_PORT` | `8000` | API 监听端口 |
| `COST_CONTROL_DASHBOARD_PORT` | `8501` | Streamlit 仪表盘端口 |
| `COST_CONTROL_CORS_ORIGINS` | `http://localhost` | 允许的跨域来源（逗号分隔） |

#### 认证与安全

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `COST_CONTROL_AUTH_ALGORITHM` | `RS256` | JWT 签名算法（`RS256` 或 `HS256`） |
| `COST_CONTROL_AUTH_KEY_DIR` | `config/auth` | RSA 密钥存储目录 |
| `COST_CONTROL_AUTH_ACCESS_EXPIRE_MINUTES` | `15` | Access Token 有效期（分钟） |
| `COST_CONTROL_AUTH_REFRESH_EXPIRE_MINUTES` | `10080` | Refresh Token 有效期（分钟，默认 7 天） |
| `COST_CONTROL_ENCRYPTION_KEY` | (空) | Fernet 加密密钥，用于加密敏感配置值 |

#### 通知渠道

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `SLACK_WEBHOOK_URL` | (空) | Slack Incoming Webhook URL |
| `COST_ALERT_EMAIL_USER` | (空) | SMTP 发件邮箱账号 |
| `COST_ALERT_EMAIL_PASS` | (空) | SMTP 发件邮箱密码 |

#### 日志

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `COST_CONTROL_LOG_LEVEL` | `INFO` | 日志级别：`DEBUG` / `INFO` / `AUDIT` / `WARNING` / `ERROR` |
| `COST_CONTROL_LOG_FILE` | `data/cost_control.log` | 日志文件路径 |

#### 日志导出（Loki / Elasticsearch）

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `LOG_EXPORT_TARGET` | `none` | 导出目标：`loki` / `elasticsearch` / `none` |
| `LOG_EXPORT_ENDPOINT` | (空) | 导出端点 URL |
| `LOG_EXPORT_BATCH_SIZE` | `50` | 批量发送大小 |
| `LOG_EXPORT_FLUSH_INTERVAL` | `5` | 刷新间隔（秒） |
| `LOG_EXPORT_USERNAME` | (空) | 导出目标认证用户名 |
| `LOG_EXPORT_PASSWORD` | (空) | 导出目标认证密码 |
| `LOG_EXPORT_LABELS` | (空) | 附加标签（JSON 字符串） |

#### 可观测性

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `COST_CONTROL_PROMETHEUS_PORT` | `9090` | Prometheus 指标端口 |
| `COST_CONTROL_SENTRY_DSN` | (空) | Sentry DSN，设置后启用错误追踪 |

#### 其他 LLM API Key

| 变量名 | 说明 |
|--------|------|
| `OPENAI_API_KEY` | OpenAI API 密钥 |
| `ANTHROPIC_API_KEY` | Anthropic API 密钥 |

#### Docker 专用

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `SEED_DEMO_DATA` | `false` | 设为 `true` 首次启动时自动播种演示数据 |
| `REDIS_PORT` | `6379` | Redis 端口映射 |
| `API_PORT` | `8000` | 后端 API 端口映射 |
| `HTTP_PORT` | `80` | 前端 Nginx 端口映射 |
| `DOMAIN` | (空) | 生产域名（用于 SSL 证书） |

### 3.3 settings.yaml 逐块详解

#### 3.3.1 数据库 `database`

```yaml
database:
  url: ""                        # PostgreSQL 连接串，留空则使用 SQLite
  path: data/cost_control.db     # SQLite 文件路径
  wal_mode: true                 # WAL 模式（读写并发，推荐开启）
  busy_timeout_ms: 30000         # SQLite 锁等待超时
  pool_size: 20                  # PostgreSQL 连接池大小
  pool_pre_ping: true            # 连接前 ping 检测有效性
  echo_sql: false                # 打印 SQL（调试用，生产关闭）
  statement_timeout_ms: 30000    # 单条 SQL 最大执行时间
  deadlock_retry_max: 3          # 死锁重试次数
  deadlock_retry_base_ms: 50     # 死锁重试基础间隔（指数退避）
  retention:                     # 数据保留策略
    enabled: false               # 是否启用自动清理
    retention_days: 90           # 保留天数
    archive_enabled: false       # 删除前是否归档
    archive_dir: data/archive
    cleanup_interval_hours: 24
```

> **生产环境建议**：设置 `DATABASE_URL` 切换到 PostgreSQL，`pool_size` 按 CPU 核心数调整。

#### 3.3.2 API 服务 `api`

```yaml
api:
  host: "0.0.0.0"
  port: 8000
  docs_url: "/docs"              # Swagger UI 路径，设为 "" 可关闭
  request_timeout_seconds: 0     # 全局超时，0=不限制
  slow_request_ms: 1000          # 慢请求阈值（日志警告）
  max_request_size_bytes: 10485760  # 请求体最大 10MB
  idempotency_ttl_seconds: 86400   # 幂等键有效期
  idempotency_max_entries: 1024    # 幂等键最大数量
  path_timeouts:                 # 特定路由超时（秒）
    /api/v1/analysis/anomalies: 60
    /api/v1/analysis/run-cycle: 120
    /api/v1/chat/ask: 45
```

> **安全提示**：生产环境建议将 `docs_url` 设为空字符串或通过 Nginx IP 白名单保护。

#### 3.3.3 认证 `auth`

```yaml
auth:
  algorithm: "RS256"             # RS256（推荐）或 HS256
  key_dir: "config/auth"         # RSA 密钥目录
  active_kid: ""                 # 当前活跃密钥 ID（自动生成）
  access_token_expire_minutes: 15
  refresh_token_expire_minutes: 10080  # 7 天
  bcrypt_rounds: 12              # 密码哈希强度
  rate_limits:                   # 速率限制（次/分钟）
    login: 5
    register: 3
    refresh: 10
    me: 60
  lockout:                       # 账户锁定
    max_failed_attempts: 5       # 连续失败次数
    lockout_minutes: 15          # 锁定时长
```

> **开发环境**：可将 `algorithm` 改为 `HS256` 简化部署（无需生成 RSA 密钥对）。
>
> **生产环境**：务必使用 `RS256`，定期轮换密钥。

#### 3.3.4 缓存 `cache`

```yaml
cache:
  enabled: true
  l1:                            # L1 内存缓存
    max_size: 1024               # 最大条目数
    default_ttl_seconds: 300     # 默认 5 分钟
  l2:                            # L2 Redis 缓存
    enabled: true
    url: ""                      # 完整 Redis URL（优先于 host/port）
    host: "localhost"
    port: 6379
    db: 0
    password: ""
    ssl: false
    default_ttl_seconds: 3600    # 默认 1 小时
    connection_pool_size: 10
    connection_timeout_seconds: 5
    socket_keepalive: true
    retry_max_attempts: 3
  warmup:                        # 启动预热
    enabled: true
    keys: []                     # 预加载的缓存键列表
  circuit_breaker:               # 熔断器
    failure_threshold: 5         # 连续失败次数触发熔断
    recovery_timeout_seconds: 30 # 熔断恢复时间
  null_cache_ttl_seconds: 30     # 空值缓存（防穿透）
  ttl_jitter_pct: 0.2            # TTL 随机抖动（防雪崩）
  monitoring:                    # 缓存监控
    slow_threshold_ms: 100       # 慢操作阈值
    hit_rate_alert_threshold: 0.5  # 命中率告警阈值
```

> **两级缓存架构**：L1（进程内存）→ L2（Redis）→ 数据库。L2 故障时熔断器自动降级到 L1-only 模式。

#### 3.3.5 预算 `budgets`

```yaml
budgets:
  default_monthly_limit_rmb: 100.0    # 默认月预算（元）
  default_warning_pct: 80.0           # 预警阈值（80%）
  default_critical_pct: 100.0         # 严重阈值（100%）
  auto_create_global_budget: true     # 自动创建全局预算
  check_on_every_session: true        # 每次会话检查预算
  alert_cooldown_minutes: 60          # 告警冷却（避免重复通知）
```

> **触发逻辑**：月消费 ≥ 预算 × `warning_pct` → 预警；≥ 预算 × `critical_pct` → 严重告警。

#### 3.3.6 通知 `notifications`

```yaml
notifications:
  console:                       # 控制台输出
    enabled: true
    min_level: "warning"
  slack:                         # Slack 通知
    enabled: false
    webhook_url_env: "SLACK_WEBHOOK_URL"
    min_level: "critical"
    channel: "#cost-alerts"
    bot_name: "Cost Control Bot"
  email:                         # 邮件通知
    enabled: false
    smtp_host: "smtp.example.com"
    smtp_port: 587
    smtp_use_tls: true
    username_env: "COST_ALERT_EMAIL_USER"
    password_env: "COST_ALERT_EMAIL_PASS"
    from_addr: "cost-alerts@example.com"
    to_addrs: "admin@example.com"
    min_level: "critical"
  daily_spike:                   # 日消费突增检测
    enabled: true
    threshold_multiplier: 3.0    # 突增倍数阈值
    lookback_days: 7             # 回溯天数
```

#### 3.3.7 高级分析 `advanced_analytics`

```yaml
advanced_analytics:
  forecast_window_days: 30       # 预测窗口（天）
  period_comparison:
    default_period: "week"       # 默认对比周期
  anomaly_detection:
    methods: ["zscore", "iqr", "moving_avg"]  # 异常检测方法
    ensemble_min_methods: 2      # 集成最少方法数
  cost_attribution:
    top_n_dimensions: 10         # 成本归因 Top-N
```

> **三种异常检测方法**：
> - **Z-Score**：基于标准差，适合正态分布数据
> - **IQR**：基于四分位距，对离群值鲁棒
> - **Moving Average**：基于移动平均偏差
> - **Ensemble**：至少 2 种方法同时判定为异常才报警（降低误报）

#### 3.3.8 模型路由 `model_router`

```yaml
model_router:
  local_threshold: 0.30          # 低于此复杂度用本地模型
  flash_threshold: 0.70          # 低于此复杂度用 Flash 模型
  conservative_mode: false       # 保守模式（倾向使用更强模型）
```

> **自动路由策略**：根据请求复杂度（Token 数、历史上下文等）自动选择最优性价比模型。

#### 3.3.9 优化引擎 `optimization`

```yaml
optimization:
  anomaly_zscore_threshold: 2.5  # 异常检测 Z-Score 阈值
  learning_window_days: 30       # 学习窗口
  auto_apply_threshold: 0.8      # 自动应用置信度阈值
```

#### 3.3.10 调度报告 `scheduled_reports`

```yaml
scheduled_reports:
  enabled: true
  jobs:
    - name: "weekly-cost-report"
      schedule: "0 9 * * 1"      # 每周一早 9 点
      report_format: "pdf"
      description: "每周成本汇总报告"
      notify:
        slack: false
        email: false
        email_to: "admin@example.com"
    - name: "daily-ops-report"
      schedule: "0 18 * * 1-5"   # 工作日每晚 6 点
      report_format: "pdf"
      description: "每日运营成本报告"
```

> **Cron 表达式**：`分 时 日 月 周`，支持标准 cron 语法。可添加任意数量的定时任务。

#### 3.3.11 AI 代理 `agent` + 根因分析 `rca`

```yaml
agent:
  auto_approve_threshold: 0.85   # 自动审批置信度阈值
  max_actions_per_plan: 10       # 单计划最大动作数
  llm:
    enabled: true
    default_provider: "ollama"   # 使用本地 Ollama 降低成本
    max_context_tokens: 4000

rca:
  lookback_days: 14              # 根因分析回溯天数
  min_confidence_auto: 0.6       # 自动接受的最低置信度
  max_sessions_per_analysis: 10
  llm:
    enabled: true
    default_provider: "ollama"
    confidence_boost: 0.15       # LLM 确认后的置信度提升
    max_context_tokens: 3000
```

#### 3.3.12 可观测性 `monitoring`

```yaml
monitoring:
  prometheus:
    enabled: true
    metrics_port: 9090           # 独立于 API 端口
  grafana:
    dashboard_dir: "config/grafana/dashboards/"
  sentry:
    enabled: false
    dsn: ""                      # 设置后自动启用
    traces_sample_rate: 0.1
    profiles_sample_rate: 0.1
    environment: "development"
```

#### 3.3.13 组织管理 `organizations`

```yaml
organizations:
  allow_user_creation: true
  default_max_members: 50
  default_max_projects: 200
  invitation_expire_hours: 72
  max_orgs_per_user: 20
```

### 3.4 模型定价配置

文件：`config/pricing.yaml`

```yaml
models:
  deepseek-v4-pro:               # 模型标识符
    provider: deepseek_api       # 提供商
    input_price_per_1k: 3.0      # 输入价格（元/千 Token）
    output_price_per_1k: 6.0     # 输出价格（元/千 Token）
    cache_hit_price_per_1k: 0.025  # 缓存命中价格
    cache_write_price_per_1k: 3.0  # 缓存写入价格
    discount:                    # 折扣（可选）
      active: true
      rate: 0.25                 # 75 折
      expires: "2026-06-30"      # 折扣截止日期

  deepseek-8b-local:             # 本地 Ollama 模型
    provider: ollama
    electricity_cost_per_1k: 0.0003  # 电费成本
    gpu_model: "RTX 4090"
    gpu_power_watts: 450
    electricity_price_rmb_per_kwh: 0.6
    tokens_per_second_avg: 50
```

**添加新模型**：在 `models` 下新增一个键，按需填写 `input_price_per_1k` 和 `output_price_per_1k`。如果模型有缓存机制，还需填写 `cache_hit_price_per_1k` 和 `cache_write_price_per_1k`。

> **电费成本公式**（本地模型）：`电价 × GPU 功率 × 耗时 / Token 数`

### 3.5 多环境配置切换

项目支持三套环境配置：

| 环境 | 配置文件 | 用途 |
|------|----------|------|
| 开发 | `settings.dev.yaml` | 本地开发，开启调试日志 |
| 预发布 | `settings.staging.yaml` | 类生产环境测试 |
| 生产 | `settings.prod.yaml` | 线上运行 |

**切换方式**：

```bash
# 方式 1：环境变量
export COST_CONTROL_ENV=dev
python app.py --api

# 方式 2：Docker Compose 中指定
# docker-compose.yml 中设置 COST_CONTROL_ENV=production

# 方式 3：直接指定配置文件
export COST_CONTROL_SETTINGS_PATH=config/settings.prod.yaml
```

覆盖规则：`settings.{env}.yaml` 中的键会覆盖 `settings.yaml` 中的同名键，环境变量最终覆盖所有 YAML 值。

---

## 4. 开发工作流

### 4.1 日常命令速查

```bash
# ── 环境安装 ─────────────────────────────────
make install          # 一键安装 Python + 前端依赖

# ── 启动服务 ─────────────────────────────────
make dev              # 启动全部服务（API + Dashboard）
make api              # 仅启动 API（端口 8000）
make dashboard        # 仅启动 Dashboard（端口 8501）
cd frontend && npm run dev  # 启动前端开发服务器

# ── 测试 ─────────────────────────────────────
make test             # 全量测试（1074 个）
make test-unit        # 仅单元测试
make test-integration # 仅集成测试
make test-frontend    # 前端测试
pytest tests/unit/test_phase8.py -v  # 运行单个测试文件
pytest -k "test_budget" -v           # 运行名称含 budget 的测试

# ── 代码质量 ─────────────────────────────────
make lint             # Ruff 检查
make format           # Ruff 自动格式化
make typecheck        # Mypy 类型检查
make check            # 一键全检（lint + format-check + typecheck）

# ── 数据操作 ─────────────────────────────────
make seed             # 填充演示数据
make analyze          # 运行分析引擎
make report           # 生成 PDF 报告
make migrate          # 运行数据库迁移
make status           # 查看项目状态

# ── 清理维护 ─────────────────────────────────
make clean            # 清理缓存和构建产物
make reset-db         # 重置数据库（清空 + 重建 + 播种）
```

### 4.2 测试体系

#### 测试分层

```
tests/
├── unit/           # 单元测试（288 个）— 函数/类级别
├── integration/    # 集成测试（131 个）— 数据库/API 交互
├── contract/       # 契约测试 — API Schema 合规
└── performance/    # 性能测试 — TPS/延迟基准
```

#### 测试命名规范

```
test_<功能>_<场景>_<预期结果>

示例：
test_budget_alert_when_over_threshold    # 预算超限时触发告警
test_rule_create_with_invalid_sql        # 用无效 SQL 创建规则应报错
test_agent_plan_execute_wrong_status     # 执行状态不正确的计划应拒绝
```

#### 运行策略

```bash
# 日常开发：运行受影响的测试
pytest tests/unit/test_phase9.py -v

# 提交前：全量单元测试
make test-unit

# PR 前：全量测试 + 类型检查
make check && make test

# CI 流水线：全量 + 覆盖率
pytest --cov=src --cov-report=html
```

### 4.3 代码质量门禁

#### Pre-commit Hooks（推荐安装）

```bash
pre-commit install
```

每次 `git commit` 前自动运行：
1. **Ruff** — 代码风格检查 + 自动修复
2. **Mypy** — 类型检查
3. **trailing-whitespace** — 清理行尾空格
4. **check-yaml / check-json / check-toml** — 配置文件语法验证

#### CI 流水线检查项

具体配置见 `.github/workflows/ci.yml`：

```bash
make check    # Ruff lint + format check + Mypy type check
make test     # pytest 全量（含覆盖率报告）
make build    # 前端生产构建
```

#### 代码风格速查

| 规则 | 说明 |
|------|------|
| 行宽 | 100 字符 |
| 引号 | 双引号 `"` |
| 缩进 | 4 空格 |
| 命名 | `snake_case` 函数/变量，`PascalCase` 类，`UPPER_CASE` 常量 |
| 导入顺序 | 标准库 → 第三方 → 本地，分组间空行 |
| 类型注解 | 所有公共函数必须有完整类型注解 |
| Docstring | 公共函数用 `"""三引号"""` |

### 4.4 数据库迁移

项目使用 Alembic 管理数据库 Schema 变更。

```bash
# 查看当前迁移状态
make migrate-check

# 执行所有待处理的迁移
make migrate

# 生成新的迁移脚本（改完 ORM 模型后）
alembic revision --autogenerate -m "描述你的变更"

# 回滚到上一个版本
alembic downgrade -1
```

> **注意**：SQLite 不支持 ALTER COLUMN，涉及修改现有列的迁移需要手动编写（先创建新表 → 复制数据 → 删除旧表 → 重命名）。

---

## 5. 部署指南

### 5.1 Docker 部署（推荐）

#### 架构

```
                    ┌─────────────┐
   :80 (HTTP)  ───→ │  Frontend   │ React SPA + Nginx
                    │  (Nginx)    │
                    └──────┬──────┘
                           │ /api/* 代理
                    ┌──────▼──────┐
   :8000         ──→ │  Backend    │ FastAPI + uvicorn
                    │  (Python)   │
                    └──────┬──────┘
                           │
                    ┌──────▼──────┐
   :6379         ──→ │   Redis     │ 缓存 & 速率限制
                    │  (Alpine)   │
                    └─────────────┘
```

#### 快速启动

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY 等必要变量

# 2. 启动全部服务（Redis + Backend + Frontend）
docker compose up -d

# 3. 查看服务状态
docker compose ps
docker compose logs -f backend

# 4. 验证
curl http://localhost:8000/health
curl http://localhost:80
```

#### 演示环境（含自动播种数据）

```bash
docker compose -f docker-compose.demo.yml up -d
```

首次启动时自动执行 `scripts/seed_demo_data.py`，填充 14 天模拟数据。

#### 常用 Docker 命令

```bash
# 重新构建并启动
docker compose up -d --build

# 仅重启后端
docker compose restart backend

# 查看日志
docker compose logs -f --tail=100 backend

# 进入容器调试
docker compose exec backend bash

# 停止并清理
docker compose down         # 保留数据卷
docker compose down -v      # 删除数据卷（重置所有数据）
```

#### 生产环境覆盖

```bash
# 使用生产环境 Compose 覆盖文件
docker compose -f docker-compose.yml -f docker-compose.production.yml up -d
```

### 5.2 裸机部署

> 适用于无法使用 Docker 的环境，或需要直接控制 Python 进程的场景。

```bash
# 1. 环境准备
python -m venv venv && source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows
pip install -e "."

# 2. 配置环境变量
export DEEPSEEK_API_KEY=sk-xxx
export COST_CONTROL_ENV=production

# 3. 初始化数据库
python app.py --migrate

# 4. 启动 API（生产模式）
uvicorn src.api:create_app --factory \
    --host 0.0.0.0 --port 8000 \
    --workers 4 \
    --limit-concurrency 200

# 5. 构建并部署前端
cd frontend && npm ci && npm run build
# 将 dist/ 目录交给 Nginx 托管
```

### 5.3 生产环境 Checklist

部署到生产环境前，逐项确认：

| # | 检查项 | 说明 |
|---|--------|------|
| 1 | ✅ `DEEPSEEK_API_KEY` 已设置 | 通过环境变量，不硬编码 |
| 2 | ✅ JWT 算法设为 `RS256` | 修改 `settings.prod.yaml` |
| 3 | ✅ RSA 密钥对已生成 | 将私钥放在 `config/auth/` 并设 `chmod 600` |
| 4 | ✅ `docs_url` 已关闭或受保护 | 生产环境不应暴露 Swagger |
| 5 | ✅ CORS 白名单已配置 | `COST_CONTROL_CORS_ORIGINS=你的域名` |
| 6 | ✅ 数据库切换到 PostgreSQL | 设置 `DATABASE_URL` |
| 7 | ✅ Redis 密码已设置 | 修改 `cache.l2.password` |
| 8 | ✅ Sentry DSN 已配置 | 用于生产错误追踪 |
| 9 | ✅ Slack/Email 通知已配置 | 预算告警和日报推送 |
| 10 | ✅ SSL 证书已部署 | 使用 Let's Encrypt 或云服务商证书 |
| 11 | ✅ 日志轮转已配置 | `logging.max_size_mb` + `backup_count` |
| 12 | ✅ 非 root 用户运行 | Dockerfile 已默认使用 `appuser` |
| 13 | ✅ 健康检查已配置 | `/health` 端点 + Docker HEALTHCHECK |
| 14 | ✅ 备份策略就位 | 数据库定期备份脚本 |
| 15 | ✅ 资源限制已设置 | Docker deploy.resources.limits |

### 5.4 Nginx 反向代理

项目自带 Nginx 配置（`nginx/` 目录），包含：

| 配置文件 | 用途 |
|----------|------|
| `nginx.conf` | 主配置，include conf.d/* |
| `conf.d/default.conf` | API 反向代理到 backend:8000 |
| `conf.d/gzip.conf` | Gzip 压缩（文本类响应） |
| `conf.d/rate_limit.conf` | IP 限流（10 req/s burst 20） |
| `conf.d/security.conf` | 安全头（HSTS, X-Frame-Options, CSP 等） |

**部署到 Nginx**：

```bash
# 将 nginx/ 目录复制到 Nginx 配置路径
cp -r nginx/* /etc/nginx/

# 测试配置
nginx -t

# 重载
nginx -s reload
```

### 5.5 可观测性（Prometheus + Grafana + Sentry）

#### Prometheus 指标

API 自动在 `:9090/metrics` 暴露 Prometheus 指标，包括：
- HTTP 请求计数/延迟/状态码分布
- 数据库查询耗时
- 缓存命中率
- 活跃会话数
- Token 消耗速率

```bash
# 本地验证
curl http://localhost:9090/metrics
```

#### Grafana 仪表盘

项目自带 3 个 Grafana 仪表盘模板（`config/grafana/dashboards/`）：
1. **API Overview** — 请求量、延迟百分位、错误率
2. **Business Metrics** — 成本趋势、项目分布、模型使用率
3. **System Health** — CPU/内存/连接池/缓存命中率

导入方式：Grafana → Dashboards → Import → 上传 JSON 文件。

#### Sentry 错误追踪

```bash
# 设置 DSN
export COST_CONTROL_SENTRY_DSN=https://<key>@sentry.io/<project>

# 在 settings.yaml 中配置
monitoring:
  sentry:
    enabled: true
    dsn: ""  # 通过环境变量注入
    traces_sample_rate: 0.1
    environment: "production"
```

---

## 6. 团队协作

### 6.1 推荐的 Git 工作流

```
main          ← 生产分支（只接受 PR 合并，受保护）
  │
  └── master  ← 开发主线（功能分支从此切出）
       │
       ├── feature/xxx       ← 新功能开发
       ├── fix/xxx           ← Bug 修复
       └── chore/xxx         ← 基础设施/配置变更
```

**分支命名规范**：`{type}/{short-description}`
- `feature/budget-email-alert`
- `fix/token-counter-overflow`
- `chore/upgrade-fastapi-0.140`

**提交流程**：
```bash
# 1. 从 master 切出功能分支
git checkout master && git pull
git checkout -b feature/my-feature

# 2. 开发 + 测试
make check && make test

# 3. 提交
git add -A
git commit -m "feat: 添加预算邮件告警功能

- 新增 EmailNotifier 类
- 集成 SMTP 发送逻辑
- 添加单元测试

Co-Authored-By: Claude <noreply@anthropic.com>"

# 4. 推送并创建 PR
git push origin feature/my-feature
# 在 GitHub 创建 Pull Request
```

**Commit 消息格式**（Conventional Commits）：
```
<type>: <简短描述>

<详细说明（可选）>

Co-Authored-By: Claude <noreply@anthropic.com>
```

| Type | 说明 |
|------|------|
| `feat` | 新功能 |
| `fix` | Bug 修复 |
| `docs` | 文档变更 |
| `refactor` | 重构（不改变功能） |
| `test` | 添加/修改测试 |
| `chore` | 构建/工具/依赖变更 |
| `perf` | 性能优化 |

### 6.2 CI/CD 流水线

GitHub Actions 工作流（`.github/workflows/ci.yml`）：

```
Push / PR
  │
  ├── Step 1: Checkout + Setup Python 3.12 + Node.js 20
  ├── Step 2: Install Dependencies (pip + npm ci)
  ├── Step 3: Code Quality (ruff + mypy)
  ├── Step 4: Run Tests (pytest + frontend tests)
  ├── Step 5: Build Frontend (npm run build)
  └── Step 6: Docker Build (验证镜像可构建)
```

### 6.3 代码审查清单

提交 PR 时，审查者需确认：

| # | 检查项 |
|---|--------|
| 1 | ✅ 所有测试通过（CI 绿色） |
| 2 | ✅ 新功能有对应测试 |
| 3 | ✅ Bug 修复有回归测试 |
| 4 | ✅ 类型注解完整（Mypy 无新增错误） |
| 5 | ✅ 未破坏现有 API 契约 |
| 6 | ✅ 敏感信息未写入代码（API Key 等走环境变量） |
| 7 | ✅ 公共函数有 docstring（中文） |
| 8 | ✅ 导入顺序正确（标准库 → 第三方 → 本地） |
| 9 | ✅ 无 print 调试语句残留 |
| 10 | ✅ 异常处理得当（不吞异常，不用裸 except） |

### 6.4 多组织与权限管理

AI Cost Control Expert 支持多组织架构：

```
用户
 └── 组织（Organization）
      ├── 成员（Member）— 角色：Owner / Admin / Member / Viewer
      └── 项目（Project）
           └── 会话（Session / TokenUsage）
```

**核心概念**：

| 概念 | 说明 |
|------|------|
| **组织** | 成本隔离的顶层容器，对应一个团队/部门 |
| **项目** | 组织下的成本核算单元，通常对应一个产品/服务 |
| **成员** | 组织中的用户，具有角色和权限 |
| **角色** | Owner > Admin > Member > Viewer |

**API 端点**（详见 Swagger 文档）：
- `POST /api/v1/organizations` — 创建组织
- `POST /api/v1/organizations/{org_id}/members` — 邀请成员
- `POST /api/v1/organizations/{org_id}/projects` — 创建项目
- `GET /api/v1/organizations/{org_id}/projects` — 列出项目

---

## 7. API 接口速览

> 完整 API 文档：启动服务后访问 http://localhost:8000/docs

### 域名划分（20 个路由器，~95 个端点）

| 域 | 前缀 | 说明 |
|----|------|------|
| **Overview** | `/api/v1/overview` | 仪表盘概览数据 |
| **Sessions** | `/api/v1/sessions` | AI 会话管理（CRUD + 统计） |
| **Projects** | `/api/v1/projects` | 项目管理 |
| **Budgets** | `/api/v1/budgets` | 预算设定与追踪 |
| **Alerts** | `/api/v1/alerts` | 告警管理 |
| **Analysis** | `/api/v1/analysis` | 成本分析（异常/归因/预测） |
| **Analytics** | `/api/v1/analytics` | 高级分析 |
| **Optimization** | `/api/v1/optimization` | 优化规则 CRUD + 自动应用 |
| **Agent** | `/api/v1/agent` | AI 优化代理 |
| **Root Cause** | `/api/v1/root-cause` | 根因分析 |
| **Model Stats** | `/api/v1/model-stats` | 模型使用统计 |
| **Model Router** | `/api/v1/model-router` | 模型路由配置 |
| **Auth** | `/api/v1/auth` | 注册/登录/Token 刷新 |
| **Users** | `/api/v1/users` | 用户管理（me/password） |
| **Organizations** | `/api/v1/organizations` | 组织 CRUD |
| **Members** | `/api/v1/members` | 成员管理 |
| **Settings** | `/api/v1/settings` | 运行时配置管理 |
| **Config** | `/api/v1/config` | 配置加密/历史 |
| **Chat** | `/api/v1/chat` | AI 对话 |
| **Monitoring** | `/api/v1/monitoring` | 监控端点 |

### 认证方式

所有 `/api/v1/*` 端点（除 `/auth/*` 外）都需要 JWT Bearer Token：

```bash
# 注册
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","username":"user","password":"Str0ng!Pass","password_confirm":"Str0ng!Pass"}'

# 登录获取 Token
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"Str0ng!Pass"}'

# 使用 Token 访问受保护端点
curl http://localhost:8000/api/v1/overview \
  -H "Authorization: Bearer <access_token>"
```

### 通用响应格式

**成功**：
```json
{
  "data": { ... },
  "meta": { "page": 1, "page_size": 20, "total": 100 }
}
```

**错误**：
```json
{
  "detail": "错误描述信息",
  "error_code": "RESOURCE_NOT_FOUND"
}
```

### 分页

支持分页的列表端点接受 `page` 和 `page_size` 查询参数：
```
GET /api/v1/sessions?page=1&page_size=50
```

---

## 8. 前端开发指南

### 技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| React | 19 | UI 框架 |
| TypeScript | 5.x | 类型安全 |
| Vite | 6.x | 构建工具 |
| Tailwind CSS | 4.x | 原子化样式 |
| Radix UI | latest | 无样式无障碍组件 |
| Zustand | 5.x | 轻量状态管理 |
| TanStack Query | 5.x | 服务端状态/缓存 |
| Recharts | 2.x | 图表 |
| Framer Motion | 11.x | 动画 |
| i18next | latest | 国际化（中/英） |

### 目录结构

```
frontend/src/
├── pages/           # 17 个页面组件
├── components/      # UI 组件库
│   ├── layout/      # AppLayout, Sidebar, Header, AuthGuard
│   └── ui/          # Glassmorphism 主题组件
├── hooks/           # 11 个数据 hooks（use-dashboard, use-sessions...）
├── services/        # Axios API 客户端
├── store/           # Zustand stores（auth, sidebar）
├── i18n/            # 国际化翻译文件
├── lib/             # 工具函数
└── types/           # TypeScript 类型定义
```

### 启动开发

```bash
cd frontend

# 安装依赖
npm ci

# 启动开发服务器（热更新）
npm run dev
# → http://localhost:5173

# 构建生产版本
npm run build
# → dist/

# 运行前端测试
npm test

# 类型检查
npm run typecheck
```

### 设计规范

- **主题**：Apple Glassmorphism（毛玻璃效果）
- **配色**：以深色/半透明背景为主，渐变色点缀
- **组件**：使用 Radix UI 无样式组件 + Tailwind 自定义样式
- **响应式**：移动端至宽屏全适配
- **国际化**：支持中文/英文切换（`i18n/zh.json` + `i18n/en.json`）

### API 代理

开发环境下，Vite 自动将 `/api` 请求代理到 `http://localhost:8000`：

```typescript
// vite.config.ts
export default defineConfig({
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
```

生产环境下由 Nginx 处理代理（见 `frontend/nginx.conf`）。

---

## 9. 常见问题与排错

### Q1：启动报错 `ModuleNotFoundError: No module named 'xxx'`

```bash
# 确保已安装所有依赖
pip install -e ".[dev]"

# 检查 Python 版本（需要 3.12+）
python --version
```

### Q2：前端页面空白 / API 请求 404

1. 确认后端 API 在运行：`curl http://localhost:8000/health`
2. 确认前端开发服务器在运行
3. 检查浏览器控制台是否有 CORS 错误
4. 确认 `.env` 中没有错误的环境变量

### Q3：数据库锁错误 `database is locked`

SQLite 在高并发写入时可能出现。解决方案：
1. 确认 `wal_mode: true`（WAL 模式下读写不互斥）
2. 增加 `busy_timeout_ms` 值
3. 并发高的场景切换到 PostgreSQL

### Q4：Docker 容器无法启动

```bash
# 查看详细日志
docker compose logs backend

# 常见原因：
# - .env 文件未配置或缺少必要变量
# - 端口被占用（8000, 80, 6379）
# - Redis 健康检查失败（等待 Redis 完全启动）

# 检查端口占用
netstat -ano | findstr 8000   # Windows
lsof -i :8000                 # Linux/Mac
```

### Q5：JWT Token 过期 / 认证失败

- Access Token 默认 15 分钟过期，使用 Refresh Token 获取新 Token
- Refresh Token 默认 7 天过期，过期后需重新登录
- 检查 `COST_CONTROL_AUTH_ALGORITHM` 是否与密钥匹配（RS256 需要 RSA 密钥对）

### Q6：测试运行很慢

```bash
# 仅运行受影响的测试文件
pytest tests/unit/test_phase9.py -v

# 并行运行（需要 pytest-xdist）
pytest tests/ -n auto

# 禁用覆盖率收集可加速
pytest tests/ --no-cov
```

### Q7：如何重置所有数据

```bash
make reset-db
# 这会删除数据库 → 重新创建表 → 填充演示数据
```

### Q8：如何加密敏感配置

```bash
# 生成加密密钥
python -m src.core.config_encryption --generate-key

# 将输出的密钥设为环境变量
export COST_CONTROL_ENCRYPTION_KEY=输出的密钥

# 加密配置值
python -m src.core.config_encryption --encrypt "要加密的值"
```

---

## 附录 A：CLI 命令完整参考

```bash
# app.py 支持的所有命令行参数
python app.py --help

# ── 启动模式 ────────────────────────────────
python app.py                     # 默认：API + Dashboard
python app.py --api               # 仅 API
python app.py --dashboard         # 仅 Dashboard
python app.py --all               # 明确指定全部
python app.py --api --port 9000   # 指定端口

# ── 分析模式 ────────────────────────────────
python app.py --analyze           # 运行成本分析
python app.py --report            # 生成 PDF 报告
python app.py --report --report-format html   # 生成 HTML 报告
python app.py --report --report-dir ./output  # 指定输出目录

# ── 调度模式 ────────────────────────────────
python app.py --scheduler         # API + 定时报告
python app.py --scheduler-only    # 仅定时报告

# ── 维护模式 ────────────────────────────────
python app.py --status            # 项目状态诊断
python app.py --migrate           # 运行数据库迁移
python app.py --migrate-check     # 检查待处理迁移
```

## 附录 B：目录结构图谱

```
AI-Cost-Control-Expert/
│
├── app.py                         # 统一入口（API + Dashboard + 分析 + 报告）
├── pyproject.toml                 # 项目元数据、依赖、工具配置
├── Makefile                       # 30+ 开发命令快捷方式
├── Dockerfile                     # 后端多阶段构建（Builder → Runtime）
├── docker-compose.yml             # 生产级编排（Redis + Backend + Frontend）
├── docker-compose.demo.yml        # 演示环境（含自动播种）
├── docker-compose.production.yml  # 生产环境覆盖
├── .env.example                   # 环境变量模板
├── .pre-commit-config.yaml        # Git pre-commit 钩子
├── alembic.ini                    # 数据库迁移配置
│
├── config/                        # 配置文件
│   ├── settings.yaml              #   主配置（17 个配置块）
│   ├── settings.dev.yaml          #   开发环境覆写
│   ├── settings.staging.yaml      #   预发布环境覆写
│   ├── settings.prod.yaml         #   生产环境覆写
│   ├── pricing.yaml               #   模型定价表
│   ├── prometheus.yml             #   Prometheus 采集配置
│   ├── auth/                      #   JWT RSA 密钥对
│   └── grafana/                   #   Grafana 仪表盘模板
│
├── src/                           # 后端源码
│   ├── api/                       #   FastAPI 路由层（20 个路由器）
│   ├── schemas/                   #   Pydantic v2 模型（17 文件）
│   ├── services/                  #   业务服务层（8 个 Service）
│   ├── core/                      #   核心基础设施（数据库/安全/缓存/计费）
│   ├── data/                      #   数据访问层（ORM/Repository/Query）
│   ├── analysis/                  #   成本分析引擎（异常/归因/预测）
│   ├── monitoring/                #   可观测性（Prometheus/Sentry/OTel）
│   ├── dashboard/                 #   Streamlit 备用仪表盘
│   ├── agent/                     #   AI 优化代理
│   ├── llm/                       #   LLM 集成
│   ├── report/                    #   报告生成（Jinja2 + WeasyPrint）
│   ├── scheduler/                 #   定时任务调度
│   └── utils/                     #   工具函数
│
├── frontend/                      # React 19 前端
│   ├── src/
│   │   ├── pages/                 #   17 个页面
│   │   ├── components/            #   UI 组件库
│   │   ├── hooks/                 #   数据 hooks
│   │   ├── services/              #   API 客户端
│   │   ├── store/                 #   状态管理
│   │   └── i18n/                  #   国际化
│   ├── Dockerfile                 #   前端构建（Node → Nginx）
│   └── nginx.conf                 #   前端 Nginx 配置
│
├── tests/                         # 测试套件（1074 个测试）
│   ├── unit/                      #   单元测试
│   ├── integration/               #   集成测试
│   ├── contract/                  #   契约测试
│   └── performance/               #   性能测试
│
├── scripts/                       # 工具脚本
│   ├── seed_demo_data.py          #   演示数据填充
│   ├── docker-entrypoint.sh       #   Docker 入口脚本
│   └── backup_db.py               #   数据库备份
│
├── nginx/                         # 生产 Nginx 反向代理配置
├── alembic/                       # 数据库迁移历史
├── docs/                          # 文档
│   └── guides/                    #   操作指南（本文档亦在此）
└── data/                          # 运行时数据（gitignored）
```

---

> **文档版本**：v1.0.0 | **最后更新**：2026-06-22
>
> 如有疑问或建议，请提交 [GitHub Issue](https://github.com/user/ai-cost-control-expert/issues)。
