# Data — 数据访问层

ORM 模型、数据库引擎、Repository 类和查询封装。

## 结构

```
data/
├── __init__.py              # 注册所有 ORM 模型
├── base.py                  # SQLAlchemy Base
├── engine.py                # 数据库引擎工厂
├── models/                  # ORM 模型（21 个）
│   ├── user.py              # 用户
│   ├── organization.py      # 组织
│   ├── organization_member.py  # 组织成员
│   ├── invitation.py        # 邀请
│   ├── project.py           # 项目
│   ├── project_tracking.py  # 项目跟踪
│   ├── budget.py            # 预算
│   ├── optimization_rule.py # 优化规则
│   ├── optimization_log.py  # 优化日志
│   ├── alert_log.py         # 告警日志
│   ├── agent.py             # 代理
│   ├── model_router_log.py  # 模型路由日志
│   ├── root_cause_analysis.py # 根因分析
│   ├── refresh_token.py     # 刷新令牌
│   └── token_blacklist.py   # 令牌黑名单
├── queries/                 # 查询封装
│   ├── _budgets.py          # 预算查询
│   ├── _models.py           # 模型统计查询
│   ├── _optimizations.py    # 优化查询
│   ├── _router.py           # 路由查询
│   ├── _sessions.py         # 会话查询
│   └── _tools.py            # 工具使用查询
└── repositories/            # Repository 模式
```

## 使用

```python
from src.data import get_session, get_engine, Base
```
