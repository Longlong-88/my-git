# API — REST API 层

基于 FastAPI 的 REST API，提供 ~95 个端点，覆盖全部业务域。

## 结构

```
api/
├── __init__.py              # FastAPI app 工厂（create_app）
├── __main__.py              # 直接启动入口
├── dependencies.py          # 依赖注入
├── exceptions.py            # 自定义异常（AppException）
├── models.py                # API 层数据模型
├── versioning.py            # API 版本管理
├── swagger_theme.py         # Swagger UI 自定义主题
├── routers/                 # 路由模块（20 个域）
│   ├── agent.py             # 优化代理
│   ├── alerts.py            # 告警
│   ├── analysis.py          # 分析
│   ├── analytics.py         # 高级分析
│   ├── audit.py             # 审计日志
│   ├── auth.py              # 认证
│   ├── budgets.py           # 预算
│   ├── chat.py              # 对话式数据查询
│   ├── config.py            # 配置
│   ├── invitations.py       # 邀请
│   ├── members.py           # 组织成员
│   ├── model_router.py      # 模型路由
│   ├── model_stats.py       # 模型统计
│   ├── monitoring.py        # 监控
│   ├── optimization.py      # 优化规则
│   ├── org_projects.py      # 组织项目
│   ├── organizations.py     # 组织
│   ├── overview.py          # 概览
│   ├── projects.py          # 项目
│   ├── root_cause.py        # 根因分析
│   ├── sessions.py          # 会话
│   └── settings.py          # 设置
└── middleware/               # 中间件
    ├── idempotency.py       # 幂等性
    ├── logging_middleware.py # 结构化日志
    └── timeout.py           # 请求超时
```

## 启动

```bash
python -m src.api                     # 直接启动
uvicorn src.api:create_app --factory  # 生产环境
```
