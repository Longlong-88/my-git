# Schemas — Pydantic 数据模型

基于 Pydantic v2 的请求/响应 Schema 定义，所有 API 契约的单一数据源。

## 子模块（17 个）

| 文件 | 域 |
|------|------|
| `agent.py` | 优化代理 |
| `alerts.py` | 告警 |
| `analytics.py` | 高级分析 |
| `auth.py` | 认证 |
| `budgets.py` | 预算 |
| `cache.py` | 缓存 |
| `chat.py` | 对话查询 |
| `common.py` | 通用（分页、消息响应） |
| `model_router.py` | 模型路由 |
| `models.py` | 模型统计 |
| `monitoring.py` | 监控 |
| `optimization.py` | 优化规则 |
| `organizations.py` | 组织与 RBAC |
| `overview.py` | 概览 |
| `projects.py` | 项目 |
| `root_cause.py` | 根因分析 |
| `sessions.py` | 会话 |
| `settings.py` | 设置 |

## 使用

```python
from src.schemas import BudgetCreate, PaginatedResponse, SessionItem
```
