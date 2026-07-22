# AI Cost Control Expert — 项目结构快照

> 生成日期：2026-06-05 | 后端 ~1310 tests · 前端 TypeScript + React 19

```
AI-Cost-Control-Expert/
├── app.py                          # 统一启动入口 (API + Dashboard + 分析 + 报告)
├── pyproject.toml                  # Python 项目元数据 + ruff/mypy/pytest 配置
├── Dockerfile                      # Docker 镜像构建
├── docker-compose.yml              # 多容器编排 (API + Dashboard + Analyzer)
├── alembic.ini                     # 数据库迁移配置
│
├── config/
│   ├── settings.yaml               # 运行时配置 (API/DB/Dashboard/Scheduler)
│   ├── settings.dev.yaml           # 开发环境覆盖
│   ├── settings.staging.yaml       # 预发布环境覆盖
│   ├── settings.prod.yaml          # 生产环境覆盖
│   ├── pricing.yaml                # 模型定价配置 (30+ 模型)
│   ├── prometheus.yml              # Prometheus 指标采集
│   └── auth/                       # JWT 密钥对
│
├── src/
│   ├── api/                        # FastAPI REST 层 — 116 端点 · 22 路由
│   │   ├── __init__.py             # create_app() 工厂函数
│   │   ├── __main__.py             # python -m src.api 启动
│   │   ├── dependencies.py         # get_db() / get_current_user() 依赖注入
│   │   ├── exceptions.py           # API 异常处理映射
│   │   ├── models.py               # HTTP 响应包装模型
│   │   ├── swagger_theme.py        # Apple 浅色主题 Swagger UI
│   │   ├── middleware/             # 日志中间件
│   │   └── routers/                # 22 个路由模块
│   │       ├── agent.py            # AI Agent 分析 + 优化计划
│   │       ├── alerts.py           # 告警检查
│   │       ├── analysis.py         # 分析引擎 (推荐/趋势/异常/路由)
│   │       ├── analytics.py        # 高级分析 (归因/预测/对比)
│   │       ├── auth.py             # 认证 (注册/登录/刷新/JWT)
│   │       ├── budgets.py          # 预算 CRUD + 支出追踪
│   │       ├── config.py           # 配置导出
│   │       ├── invitations.py      # 组织邀请
│   │       ├── members.py          # 组织成员管理
│   │       ├── model_stats.py      # 模型统计
│   │       ├── monitoring.py       # 监控状态
│   │       ├── optimization.py     # 优化规则 CRUD + 自动应用
│   │       ├── organizations.py    # 组织管理
│   │       ├── org_projects.py     # 组织项目
│   │       ├── overview.py         # 总览 + 趋势
│   │       ├── projects.py         # 项目管理
│   │       ├── root_cause.py       # 根因分析
│   │       ├── sessions.py         # 会话查询 + 详情
│   │       └── settings.py         # 设置管理 (历史/回滚)
│   │
│   ├── services/                   # 业务编排层
│   │   ├── agent_service.py        # AI Agent 编排
│   │   ├── analytics_service.py    # 分析计算编排
│   │   ├── optimization_service.py # 优化规则编排
│   │   ├── organization_service.py # 组织权限编排
│   │   ├── root_cause_service.py   # 根因分析编排
│   │   └── token_service.py        # Token 黑名单/刷新
│   │
│   ├── core/                       # 核心领域层 — 16 模块
│   │   ├── database.py             # 数据库连接 + ~40 DAO 方法
│   │   ├── exceptions.py           # AppException + 6 子类异常
│   │   ├── models.py               # 10 数据类 (Session/TokenUsage/...)
│   │   ├── cost_calculator.py      # 费用计算引擎
│   │   ├── token_counter.py        # Token 计数 (tiktoken)
│   │   ├── pricing_config.py       # 定价加载
│   │   ├── security.py             # JWT + bcrypt + API Key
│   │   ├── permissions.py          # RBAC 权限检查
│   │   ├── rate_limiter.py         # 速率限制
│   │   ├── config_encryption.py    # 敏感配置加密
│   │   ├── log_export.py           # 日志导出
│   │   ├── settings_history.py     # 配置版本管理
│   │   ├── settings_models.py      # 配置数据模型
│   │   ├── settings_service.py     # 配置服务
│   │   └── structured_logging.py   # 结构化日志
│   │
│   ├── data/                       # 数据持久层
│   │   ├── base.py                 # ORM Base
│   │   ├── engine.py               # SQLAlchemy 引擎工厂
│   │   ├── models/                 # 21 SQLAlchemy ORM 模型
│   │   ├── queries/                # 8 原始 SQL 查询模块
│   │   └── repositories/           # 11 Repository 类
│   │
│   ├── analysis/                   # 分析引擎 — 10 模块
│   │   ├── rule_engine.py          # 规则引擎核心
│   │   ├── auto_apply.py           # 自动应用引擎
│   │   ├── recommendations.py      # 优化建议生成
│   │   ├── anomaly_detector.py     # 异常检测 (IQR + 移动平均 + 集成)
│   │   ├── cost_attribution.py     # 成本归因 (6 维度)
│   │   ├── cost_predictor.py       # 成本预测 (5 方法)
│   │   ├── model_router.py         # 模型路由决策
│   │   ├── period_comparison.py    # 周期对比
│   │   ├── root_cause.py           # 根因分析引擎
│   │   ├── settings_loader.py      # 配置加载器
│   │   └── trend_analyzer.py       # 趋势分析
│   │
│   ├── monitoring/                 # 监控告警 — 4 模块
│   │   ├── alerting.py             # 告警引擎
│   │   ├── budget_manager.py       # 预算管理
│   │   ├── prometheus.py           # Prometheus 指标导出
│   │   └── sentry.py               # Sentry 错误追踪
│   │
│   ├── report/                     # 报告模块
│   │   ├── report_generator.py     # PDF/HTML 报告生成
│   │   └── templates/              # Jinja2 模板
│   │
│   ├── agent/                      # AI Agent — 3 模块
│   │   ├── bottleneck_analyzer.py  # 瓶颈分析
│   │   ├── optimization_agent.py   # 优化代理
│   │   └── optimization_planner.py # 优化计划
│   │
│   ├── llm/                        # LLM 工具 — 3 模块
│   │   ├── prompt_optimizer.py     # Prompt 优化器
│   │   ├── rca_analyzer.py         # LLM 根因分析
│   │   └── utils.py                # LLM 工具函数
│   │
│   ├── scheduler/                  # 定时任务 (APScheduler)
│   ├── schemas/                    # Pydantic v2 — 17 文件 · ~80 模型
│   ├── utils/                      # 工具函数 (配置/日志/时间/i18n)
│   └── dashboard/                  # Streamlit 仪表盘
│       ├── api_client.py           # 仪表盘 API 客户端
│       ├── theme.py                # Apple 主题配置
│       ├── components/             # 共享组件 (图表/筛选/导出/指标)
│       └── pages/                  # 15 页面
│
├── frontend/                       # React 19 + TypeScript 前端
│   ├── src/
│   │   ├── components/             # 组件库
│   │   │   ├── ui/                 # Glass UI 组件 (20+ 组件)
│   │   │   ├── layout/             # 布局 (AppLayout/Sidebar/Header)
│   │   │   ├── charts/             # 图表组件
│   │   │   ├── page-header.tsx     # 页面标题
│   │   │   ├── stats-card.tsx      # 统计卡片
│   │   │   ├── empty-state.tsx     # 空状态
│   │   │   ├── error-state.tsx     # 错误状态
│   │   │   └── language-switcher.tsx # 语言切换
│   │   ├── pages/                  # 17 页面
│   │   │   ├── dashboard.tsx       # 仪表盘
│   │   │   ├── analysis.tsx        # 分析洞察
│   │   │   ├── analytics.tsx       # 高级分析
│   │   │   ├── optimization.tsx    # 优化规则
│   │   │   ├── budgets.tsx         # 预算管理
│   │   │   ├── alerts.tsx          # 告警中心
│   │   │   ├── projects/           # 项目 (列表 + 详情)
│   │   │   ├── sessions/           # 会话 (列表 + 详情)
│   │   │   ├── organizations.tsx   # 组织管理
│   │   │   ├── settings.tsx        # 系统设置
│   │   │   ├── monitoring.tsx      # 监控面板
│   │   │   ├── root-cause.tsx      # 根因分析
│   │   │   ├── agent.tsx           # AI Agent
│   │   │   ├── login.tsx           # 登录/注册
│   │   │   └── not-found.tsx       # 404
│   │   ├── services/api.ts         # API 客户端 (TanStack Query)
│   │   ├── i18n/                   # 国际化 (zh-CN / en)
│   │   ├── store/                  # Zustand 状态管理
│   │   ├── lib/                    # 工具函数
│   │   └── types/                  # TypeScript 类型
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
│
├── tests/                          # 测试套件 — ~1310 tests
│   ├── unit/                       # 单元测试 (288)
│   └── integration/                # 集成测试 (131)
│
├── docs/                           # 文档
│   ├── frontend-architecture.md    # 前端架构方案
│   ├── api-reference.md            # API 参考
│   ├── API-Freeze-契约文档.md      # API 契约冻结
│   ├── API-Freeze-前端对接文档.md  # 前后端对接
│   └── 前端重构计划.md             # 前端重构计划
│
├── hooks/                          # Claude Code 钩子脚本
├── scripts/
│   ├── docker-entrypoint.sh        # Docker 启动脚本
│   └── seed_demo_data.py           # 演示数据填充
│
├── alembic/                        # 数据库迁移
│   ├── env.py
│   └── versions/                   # 迁移版本 (3)
│
├── data/                           # 运行时数据 (gitignored)
│   └── cost_control.db             # SQLite 数据库
│
├── CLAUDE.md                       # Claude Code 协作指南
├── 产品需求文档-PRD.md              # 产品需求文档
└── README.md                       # 项目说明
```

## 技术栈概览

| 层 | 后端 | 前端 |
|---|------|------|
| 语言 | Python 3.12+ | TypeScript 6.0 (strict) |
| 框架 | FastAPI + Streamlit | React 19 + Vite 6 |
| 数据库 | SQLite WAL + SQLAlchemy 2.0 | — |
| 验证 | Pydantic v2 | TypeScript |
| 测试 | pytest ~1310 tests | — |
| 质量 | Ruff + Mypy | ESLint |
| 样式 | — | Tailwind CSS 4 + CSS Variables |
| 组件 | — | shadcn/ui + Glass UI |
| 状态 | — | TanStack Query v5 + Zustand |
| 图表 | Plotly | Recharts 2 |
| 国际化 | — | i18next (zh-CN / en) |
| 部署 | Docker Compose | Vite build |

## 关键数字

- **API 端点**: ~116 (22 路由模块)
- **Pydantic Schema**: ~80 (17 文件)
- **ORM 模型**: 21
- **测试**: ~1310 (unit + integration + contract)
- **前端页面**: 17
- **Glass UI 组件**: 20+
- **分析模块**: 10
- **监控模块**: 4
