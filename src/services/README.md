# Services — 业务服务层

业务逻辑编排层，位于 API 路由和 Core 领域逻辑之间。

## 模块

| 文件 | 功能 |
|------|------|
| `agent_service.py` | 优化代理服务 |
| `analytics_service.py` | 高级分析服务 |
| `chat_service.py` | 对话式数据查询服务 |
| `model_router_service.py` | 模型路由服务 |
| `optimization_service.py` | 优化规则服务 |
| `organization_service.py` | 组织与 RBAC 服务 |
| `root_cause_service.py` | 根因分析服务 |
| `token_service.py` | 令牌管理服务 |

## 依赖规则

services → core / schemas / data，不直接依赖 api。
