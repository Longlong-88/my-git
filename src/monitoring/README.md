# Monitoring — 可观测性

监控、告警、指标采集和预算管理的统一模块。

## 模块

| 文件 | 功能 |
|------|------|
| `alerting.py` | 告警通知分发（Slack Webhook / Email） |
| `budget_manager.py` | 预算管理（创建、检查、阈值告警） |
| `prometheus.py` | Prometheus 指标采集与暴露 |
| `sentry.py` | Sentry 错误追踪初始化与中间件 |
| `opentelemetry.py` | OpenTelemetry 分布式追踪 |

## 指标

- `cost_control_cost_rmb_total` — 累计成本
- `cost_control_sessions_total` — 会话总数
- `cost_control_active_users` — 活跃用户数
- `cost_control_budget_alerts_total` — 预算告警次数
- `cost_control_organizations_total` — 组织数量
