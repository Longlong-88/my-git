# AI Cost Control Expert（AI 成本控制专家）

<div align="center">

**基于 FastAPI + React 19 的 LLM Token 计费与成本控制专家系统**

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.136+-green.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB.svg)](https://react.dev)
[![License](https://img.shields.io/badge/license-MIT-brightgreen.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-1074%20passed-success.svg)](tests/)

</div>

---

## 1. 项目简介与核心价值

### 这个项目是干什么的？

一句话：**帮你实时监控、分析和优化大模型 API 的花费**。

每当你使用 Claude Code 等 AI 编程助手时，背后会产生大量的 Token 消耗（一次复杂对话可能花掉几块钱甚至几十块钱）。这个项目就是你的"财务管家"——它会：

- **自动记录** 每一次 AI 对话消耗了多少 Token、花了多少钱
- **按项目/模型** 帮你拆分账单，一眼看清钱花在了哪里
- **设定预算红线**，超支前主动发 Slack 或邮件提醒你
- **给出省钱建议**，比如"这个对话太贵了，要不要换成便宜点的模型？"
- **生成 PDF 报告**，方便向老板或团队汇报 AI 使用成本
- **提供 Web 仪表盘**，像看股票大盘一样实时掌握成本走势

### 生产级特性

| 特性 | 说明 |
|------|------|
| **全栈架构** | FastAPI 后端（~95 个端点）+ React 19 前端（17 个页面），Apple Glassmorphism 设计 |
| **强类型门禁** | 所有 API 输入/输出都经过 Pydantic v2 严格校验，非法数据在到达业务代码前就会被拦截 |
| **严密异常隔离** | 四层全局异常处理器（业务异常 → HTTP 异常 → 校验异常 → 兜底异常） |
| **敏感数据零泄漏** | API Key、邮箱密码、Slack Webhook 在日志和 API 响应中自动脱敏 |
| **1074 个测试守护** | 单元测试 + 集成测试 + 契约测试，覆盖从 Token 计数到 REST API 的每一个环节 |
| **WAL 模式数据库** | SQLite 开启 Write-Ahead Logging，读写并发不打架，掉电不丢数据 |
| **多维度分析** | 6 维度成本归因 + 5 种预测算法 + 3 种异常检测方法 |
| **完整 CI/CD** | Docker 多阶段构建、健康检查、非 root 运行、资源限制 |

---

## 2. 项目架构

### 2.1 目录结构

```
ai-cost-control-expert/
│
├── app.py                         # 统一启动入口（API + Dashboard + 分析 + 报告）
├── pyproject.toml                 # 项目元数据、依赖、Ruff/Mypy/Pytest 配置
├── Makefile                       # 常用命令快捷方式
├── Dockerfile                     # 后端多阶段构建（Builder → Runtime）
├── docker-compose.yml             # 生产级编排（Redis + Backend + Frontend）
├── docker-compose.demo.yml        # 演示环境（含自动播种数据）
├── .env.example                   # 环境变量模板（安全，可提交 Git）
│
├── src/                           # 【后端源码】
│   ├── api/                       #   FastAPI 路由层（20 个路由器，~95 个端点）
│   │   ├── __init__.py            #   App 工厂（create_app）、CORS、全局异常处理
│   │   ├── dependencies.py        #   依赖注入（数据库、Service 单例）
│   │   ├── middleware/            #   幂等性、超时、日志中间件
│   │   └── routers/               #   19 个路由模块
│   ├── schemas/                   #   Pydantic v2 模型（17 个文件，~80 个模型）
│   ├── services/                  #   业务服务层（8 个 Service）
│   ├── core/                      #   核心基础设施（数据库、安全、缓存、计费、日志）
│   ├── data/                      #   数据访问层（ORM 模型 + Repository + Query）
│   ├── analysis/                  #   成本分析引擎（10 个模块）
│   ├── dashboard/                 #   Streamlit 仪表盘（备用）
│   ├── monitoring/                #   可观测性（Prometheus、Sentry、OpenTelemetry）
│   ├── agent/                     #   AI 优化代理
│   ├── llm/                       #   LLM 集成（提示词优化、根因分析）
│   ├── report/                    #   报告生成（Jinja2 + WeasyPrint PDF）
│   ├── scheduler/                 #   定时任务（APScheduler）
│   └── utils/                     #   工具函数（日志、国际化、校验、时间）
│
├── frontend/                      # 【React 19 前端】
│   ├── src/
│   │   ├── pages/                 #   17 个页面
│   │   ├── components/            #   UI 组件库（Glassmorphism 主题）
│   │   ├── hooks/                 #   11 个数据 hooks
│   │   ├── services/              #   API 客户端
│   │   ├── store/                 #   Zustand 状态管理
│   │   └── lib/                   #   工具函数、格式化、动画
│   ├── Dockerfile                 #   前端多阶段构建（Node.js → Nginx）
│   └── nginx.conf                 #   前端 Nginx 配置（API 代理、SPA 路由）
│
├── config/
│   ├── settings.yaml              #   生产配置
│   ├── settings.dev.yaml          #   开发配置
│   ├── settings.staging.yaml      #   预发布配置
│   ├── pricing.yaml               #   模型定价表
│   └── grafana/                   #   Grafana 仪表盘模板
│
├── nginx/                         #   生产 Nginx 配置（反向代理）
├── alembic/                       #   数据库迁移脚本
├── scripts/                       #   工具脚本（备份、播种、入口）
│
├── tests/                         #   测试（1074 个）
│   ├── unit/                      #   单元测试
│   ├── integration/               #   集成测试
│   ├── contract/                   #   契约测试（Schemathesis）
│   └── performance/               #   性能测试（Locust）
│
├── docs/guides/                   #   操作手册
├── google-standard/               #   Google 工程规范（18 个阶段）
│
└── data/                          # 运行时数据（gitignored）
    ├── cost_control.db            # SQLite 数据库
    └── cost_control.log           # 日志文件
```

### 2.2 分层架构与数据流

```
用户/前端发起请求
       │
       ▼
┌──────────────────────────────┐
│  ① Router（路由层）           │  ← "前台接待员"
│  src/api/routers/*.py        │
│  只做三件事：接收 → 调 Service → 返回统一格式    │
└──────────┬───────────────────┘
           │ 调用
           ▼
┌──────────────────────────────┐
│  ② Schema（数据校验层）        │  ← "安检门"
│  src/schemas/*.py            │
│  Pydantic v2 严格校验 → 通过的数据一定干净        │
└──────────┬───────────────────┘
           │ 传给
           ▼
┌──────────────────────────────┐
│  ③ Service（业务逻辑层）       │  ← "业务专家"
│  src/services/*.py           │
│  编排、计算、转换、聚合 → 返回结果给 Router        │
└──────────┬───────────────────┘
           │ 读写数据
           ▼
┌──────────────────────────────┐
│  ④ Data（数据访问层）          │  ← "数据库管家"
│  src/data/repositories/*.py  │
│  Repository 模式封装所有数据库操作                  │
└──────────────────────────────┘
```

**核心设计原则**：薄路由，厚服务。Router 不超过 10 行，所有逻辑在 Service/Data 层。

---

## 3. 快速开始

### 3.1 前置要求

- **Python 3.12+**
- **Node.js 22+**（前端开发）
- **Docker**（容器化部署）

### 3.2 本地开发

```bash
# 1. 安装后端依赖
pip install -e ".[dev]"

# 2. 安装前端依赖
cd frontend && npm ci && cd ..

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env 填入真实配置

# 4. 启动后端 API
python app.py --api
# → http://localhost:8000/docs

# 5. 启动前端（新终端）
cd frontend && npm run dev
# → http://localhost:5173

# 6. 运行测试
python -m pytest tests/ -v
```

### 3.3 Docker 部署

```bash
# 完整启动（Redis + 后端 + 前端）
docker compose up -d
# → 前端: http://localhost
# → API:  http://localhost:8000/docs

# 演示环境（含自动播种数据）
docker compose -f docker-compose.demo.yml up -d

# 停止
docker compose down
```

### 3.4 环境变量速查

| 变量名 | 必填 | 作用 |
|--------|------|------|
| `DEEPSEEK_API_KEY` | 是 | DeepSeek API 密钥 |
| `COST_CONTROL_ENV` | 否 | 运行环境（development/staging/production） |
| `COST_CONTROL_DB_PATH` | 否 | 数据库路径 |
| `COST_CONTROL_ENCRYPTION_KEY` | 否 | 敏感数据加密密钥 |
| `SLACK_WEBHOOK_URL` | 否 | Slack 告警 Webhook |
| `DATABASE_URL` | 否 | PostgreSQL 连接串（为空则用 SQLite） |

---

## 4. 常用命令

### 4.1 启动服务

```bash
python app.py                    # API + Dashboard
python app.py --api              # 仅 API（:8000）
python app.py --dashboard        # 仅 Dashboard（:8501）
```

### 4.2 分析任务

```bash
python app.py --analyze          # 运行成本分析引擎
python app.py --report           # 生成 PDF 报告
python app.py --status           # 查看项目状态
```

### 4.3 测试

```bash
pytest                           # 全量运行（1074 tests）
pytest tests/unit                # 单元测试
pytest tests/integration         # 集成测试
pytest -k "test_name"            # 单个测试
pytest -v --cov=src              # 带覆盖率
```

### 4.4 代码质量

```bash
ruff check src/ tests/           # Lint 检查
ruff check src/ tests/ --fix     # 自动修复
mypy src/                        # 类型检查
```

### 4.5 Docker

```bash
docker compose up -d             # 启动全部服务
docker compose logs -f backend   # 查看后端日志
docker compose down -v           # 停止并清理 volumes
make docker-all                  # 构建、启动、种子数据
```

---

## 5. 技术栈一览

| 层级 | 技术 | 用途 |
|------|------|------|
| 后端框架 | FastAPI + Uvicorn | RESTful API，自动 OpenAPI 文档 |
| 前端框架 | React 19 + TypeScript + Vite | SPA 管理界面 |
| UI 组件 | Radix UI + Tailwind CSS | Glassmorphism 设计系统 |
| 状态管理 | Zustand | 前端状态管理 |
| 数据库 | SQLite (WAL) / PostgreSQL | 零配置本地存储 / 生产数据库 |
| ORM | SQLAlchemy + Alembic | 数据库迁移与查询 |
| 缓存 | Redis + 内存 L1 | 双层缓存架构 |
| Token 计数 | tiktoken (cl100k_base) | 精确 Token 消耗计算 |
| 数据校验 | Pydantic v2 | 强类型校验 |
| 报告生成 | Jinja2 + WeasyPrint | HTML → PDF 流水线 |
| 配置管理 | YAML + python-dotenv | 多层配置覆盖 |
| 可观测性 | Prometheus + Sentry + OpenTelemetry | 指标、错误追踪、链路追踪 |
| 测试 | pytest + Schemathesis + Locust | 单元 + 集成 + 契约 + 性能 |
| 代码规范 | Ruff + MyPy | 自动检查 + 类型校验 |
| 容器化 | Docker Multi-Stage + Compose | 生产级容器编排 |

---

## 6. API 端点总览

| 域 | 路由前缀 | 端点数 | 说明 |
|----|---------|--------|------|
| Overview | `/api/v1/overview` | 2 | 仪表盘总览指标 |
| Sessions | `/api/v1/sessions` | 4 | 会话 CRUD + 分页 |
| Projects | `/api/v1/projects` | 4 | 项目管理 |
| Budgets | `/api/v1/budgets` | 5 | 预算 CRUD + 消费追踪 |
| Alerts | `/api/v1/alerts` | 2 | 告警检查与历史 |
| Optimization | `/api/v1/optimization` | 8 | 规则 CRUD + 测试执行 |
| Analytics | `/api/v1/analytics` | 5 | 归因/预测/异常/环比 |
| Analysis | `/api/v1/analysis` | 5 | 分析任务执行 |
| Agent | `/api/v1/agent` | 4 | 优化代理 |
| Auth | `/api/v1/auth` | 10 | 认证与授权（JWT） |
| Organizations | `/api/v1/orgs` | 12 | 组织/成员/邀请管理 |
| Root Cause | `/api/v1/rca` | 3 | 根因分析 |
| Chat | `/api/v1/chat` | 4 | AI 对话 |
| Model Router | `/api/v1/router` | 3 | 模型路由 |
| Monitoring | `/api/v1/monitoring` | 6 | 监控数据导出 |
| Settings | `/api/v1/settings` | 6 | 运行时配置 |
| Audit | `/api/v1/audit` | 3 | 审计日志 |
| Config | `/api/v1/config` | 2 | 配置查看（脱敏） |

> 完整 API 文档：启动服务后访问 `http://localhost:8000/docs`

---

## 项目协议

[MIT License](LICENSE)
