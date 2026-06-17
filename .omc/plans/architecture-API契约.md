# AI Cost Control Expert — API 契约文档 v1.0.0

> **冻结日期**: 2026-06-03  
> **冻结范围**: 所有 `/api/v1/*` 端点  
> **冻结规则**: 后续前端升级期间禁止修改已有端点契约 (路径/方法/请求体/响应体/状态码)。允许新增端点。

---

## 1. 概述

| 项目 | 值 |
|------|-----|
| 版本 | `1.0.0` |
| 基础路径 | `/api/v1` |
| 协议 | HTTP/1.1 |
| 内容类型 | `application/json; charset=utf-8` |
| 认证方式 | JWT RS256 (Bearer Token) — 部分端点可选 |
| CORS | 允许所有来源 (`*`) |
| API 文档 | `/docs` (Swagger UI), `/api/v1/openapi.json` |
| 监控指标 | `/metrics` (Prometheus, 不在 OpenAPI schema 中) |
| 总端点数 | **74** (跨 17 个标签组) |
| Schema 数 | **78** 个 Pydantic 模型 |

---

## 2. 统一错误响应格式

所有错误使用统一 JSON 包络:

```json
{
  "code": 422,
  "message": "人类可读的错误描述",
  "detail": { "errors": [...] }
}
```

| HTTP 状态码 | code | 触发条件 |
|-------------|------|---------|
| 400 | 400 | 业务逻辑校验失败 |
| 401 | 401 | 未认证 / Token 无效 |
| 403 | 403 | 权限不足 |
| 404 | 404 | 资源不存在 |
| 409 | 409 | 资源冲突 (如重复注册) |
| 422 | 422 | 请求参数校验失败 (Pydantic validation) |
| 500 | 500 | 未处理的服务端异常 |
| 503 | 503 | 服务暂不可用 |

---

## 3. 认证方式

### 3.1 JWT 双令牌机制

| 令牌 | 有效期 | 算法 | 用途 |
|------|--------|------|------|
| Access Token | 15 分钟 | RS256 (RSA 2048-bit) | 访问受保护资源 |
| Refresh Token | 7 天 | RS256 + SHA-256 存储 | 刷新 Access Token |

### 3.2 认证端点

```
POST /api/v1/auth/register     → 公开 (限流 3/min)
POST /api/v1/auth/login        → 公开 (限流 5/min)
POST /api/v1/auth/refresh      → 公开 (限流 10/min)
GET  /api/v1/auth/me           → 需认证 (限流 60/min)
POST /api/v1/auth/switch-org   → 需认证
GET  /api/v1/auth/my-organizations → 需认证
```

### 3.3 请求头格式

```
Authorization: Bearer <access_token>
```

### 3.4 当前认证覆盖

| 端点组 | 认证要求 |
|--------|---------|
| Auth (`/auth/*`) | 部分 (register/login/refresh 公开) |
| Organizations, Members, Invitations, Org Projects | **全部需认证** |
| 其他所有端点 (Overview, Sessions, Budgets, ...) | **当前未强制认证** (v1.0) |

---

## 4. API 端点清单 (按标签分组)

> 标记说明: 🟢 **稳定** — 契约已冻结，前端可以安全对接  
> 🟡 **实验** — 功能可用但契约可能在后续版本调整

---

### 4.1 Overview (概览) — 🟢 稳定

#### `GET /api/v1/overview`

获取全局概览指标。

**请求参数**: 无

**响应** `200`: `OverviewResponse`
```json
{
  "total_cost_rmb": 0.042,
  "total_sessions": 156,
  "total_tokens": 1250000,
  "avg_tokens_per_rmb": 29761904,
  "cache_hit_rate": 0.35
}
```

#### `GET /api/v1/trends/daily`

获取每日趋势数据。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `start_date` | string | 否 | (7天前) | ISO 格式 `YYYY-MM-DD` |
| `end_date` | string | 否 | (今天) | ISO 格式 `YYYY-MM-DD` |

**响应** `200`: `list[DailyTrendItem]`
```json
[
  {
    "date": "2026-06-01",
    "sessions": 12,
    "input_tokens": 45000,
    "output_tokens": 18000,
    "total_cost": 0.012,
    "api_cost": 0.010,
    "local_cost": 0.002,
    "model": "deepseek-v4-pro",
    "optimization_savings": 0.001,
    "avg_tokens_per_session": 5250
  }
]
```

---

### 4.2 Sessions (会话) — 🟢 稳定

#### `GET /api/v1/sessions`

分页查询会话列表。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `project` | string | 否 | — | 按项目名过滤 |
| `model` | string | 否 | — | 按模型名过滤 |
| `start_date` | string | 否 | — | ISO 格式 |
| `end_date` | string | 否 | — | ISO 格式 |
| `limit` | int | 否 | 50 | 每页条数 (最大 500) |
| `offset` | int | 否 | 0 | 偏移量 |

**响应** `200`: `PaginatedSessions`
```json
{
  "items": [
    {
      "session_id": "abc123",
      "project": "my-project",
      "model": "deepseek-v4-pro",
      "started_at": "2026-06-01T10:30:00",
      "ended_at": "2026-06-01T11:45:00",
      "status": "completed",
      "cwd": "/home/my-project",
      "input_tokens": 5000,
      "output_tokens": 2000,
      "total_cost": 0.015,
      "api_cost": 0.015,
      "local_cost": 0.0,
      "duration_min": 75.0,
      "tool_calls": 12,
      "tokens_per_rmb": 466666
    }
  ],
  "total": 156,
  "limit": 50,
  "offset": 0
}
```

#### `GET /api/v1/sessions/{session_id}`

获取会话详情 (含工具事件)。

**响应** `200`: `SessionDetail`  
**响应** `404`: 会话不存在
```json
{
  "session_id": "abc123",
  "project": "my-project",
  "model": "deepseek-v4-pro",
  "...": "(继承 SessionItem 全部字段)",
  "cache_hit_tokens": 100,
  "tool_events": [
    {
      "name": "Write",
      "input_size": 2048,
      "result_size": 256,
      "est_input_tokens": 512,
      "est_result_tokens": 64,
      "timestamp": "2026-06-01T10:35:00"
    }
  ]
}
```

---

### 4.3 Projects (项目) — 🟢 稳定

#### `GET /api/v1/projects`

列出所有项目概览。

**响应** `200`: `list[ProjectItem]`
```json
[
  {
    "project": "my-project",
    "path": "/home/my-project",
    "first_session": "2026-05-01",
    "last_session": "2026-06-03",
    "sessions": 89,
    "total_cost": 0.230,
    "cost_saved": 0.045
  }
]
```

#### `GET /api/v1/projects/{name}`

获取单个项目详情。

**响应** `200`: `ProjectItem`  
**响应** `404`: 项目不存在

---

### 4.4 Budgets (预算) — 🟢 稳定

#### `GET /api/v1/budgets`

列出所有预算。

**响应** `200`: `list[BudgetItem]`
```json
[
  {
    "id": 1,
    "name": "月度总预算",
    "project_name": "my-project",
    "monthly_limit_rmb": 50.0,
    "warning_pct": 70.0,
    "critical_pct": 90.0,
    "current_spend_rmb": 23.5,
    "period_start": "2026-06-01",
    "period_end": "2026-06-30",
    "enabled": true,
    "notification_channels": "slack,email",
    "last_alerted_at": null,
    "last_alert_level": null,
    "spend_pct": 47.0,
    "status": "ok"
  }
]
```

#### `POST /api/v1/budgets`

创建或更新预算。

**请求体**: `BudgetCreate`
```json
{
  "name": "月度总预算",
  "project_name": "my-project",
  "monthly_limit": 50.0,
  "warning_pct": 70.0,
  "critical_pct": 90.0,
  "enabled": true,
  "notification_channels": "slack,email"
}
```

**响应** `201`: `BudgetItem`

#### `GET /api/v1/budgets/{budget_id}`

获取预算详情 (含燃尽分析)。

**响应** `200`: `BudgetDetail`

#### `DELETE /api/v1/budgets/{budget_id}`

删除预算。

**响应** `200`: `{"detail": "Budget deleted"}`

#### `PUT /api/v1/budgets/{budget_id}/toggle`

启用/禁用预算。

**请求体**: `BudgetToggle`
```json
{ "enabled": false }
```

**响应** `200`: `BudgetItem`

---

### 4.5 Alerts (告警) — 🟢 稳定

#### `GET /api/v1/alerts`

查询告警历史。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `budget_id` | int | 否 | — | 过滤预算 |
| `alert_level` | string | 否 | — | `warning` / `critical` |
| `limit` | int | 否 | 50 | 最大 500 |

**响应** `200`: `list[AlertItem]`

#### `POST /api/v1/alerts/check`

触发一次告警检查 (返回当前预算状态 + 日花费尖刺)。

**响应** `200`: `AlertCheckResult`
```json
{
  "budgets": [
    { "budget_name": "...", "status": "ok", "spend_pct": 47.0, "current_spend": 23.5, "monthly_limit": 50.0 }
  ],
  "spikes": [
    { "budget_name": "...", "today_cost": 5.2, "avg_daily_cost": 1.8, "spike_ratio": 2.89 }
  ]
}
```

---

### 4.6 Optimization Rules (优化规则) — 🟢 稳定

#### `GET /api/v1/optimization/rules`

列出所有优化规则。

**响应** `200`: `list[RuleItem]`
```json
[
  {
    "id": 1,
    "name": "Token 超量检测",
    "type": "prompt_length",
    "threshold": 8000,
    "suggestion": "拆分大文件或使用更精准的提示词",
    "severity": "warning",
    "enabled": true,
    "last_triggered": "2026-06-03T08:00:00"
  }
]
```

#### `GET /api/v1/optimization/rules/templates`

获取规则模板列表 (用于自定义规则创建)。

**响应** `200`: `list[RuleTemplate]`

#### `GET /api/v1/optimization/log`

获取优化日志。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `limit` | int | 否 | 50 | 最大 500 |

**响应** `200`: `list[OptimizationLogItem]`

#### `POST /api/v1/optimization/rules`

创建自定义规则。

**请求体**: `RuleCreate` → **响应** `201`: `RuleItem`

#### `PUT /api/v1/optimization/rules/{rule_id}`

更新规则。

**请求体**: `RuleUpdate` → **响应** `200`: `RuleItem`

#### `DELETE /api/v1/optimization/rules/{rule_id}`

删除规则 (种子规则 id 1-8 受保护)。

**响应** `200`: `{"detail": "Rule deleted"}`

#### `PUT /api/v1/optimization/rules/{rule_id}/toggle`

启用/禁用规则。

**查询参数**: `enabled: bool` → **响应** `200`: `RuleItem`

#### `POST /api/v1/optimization/rules/test`

测试自定义规则 SQL (不保存)。

**请求体**: `RuleCreate` → **响应** `200`: `RuleTestResult`

---

### 4.7 Models (模型统计) — 🟢 稳定

#### `GET /api/v1/models`

列出所有已使用的模型名称。

**响应** `200`: `list[str]`
```json
["deepseek-v4-pro", "deepseek-v4-flash", "deepseek-8b-local"]
```

#### `GET /api/v1/models/distribution`

模型使用分布。

**响应** `200`: `list[ModelDistributionItem]`
```json
[
  { "model": "deepseek-v4-pro", "count": 89, "total_cost": 0.230 },
  { "model": "deepseek-v4-flash", "count": 45, "total_cost": 0.045 }
]
```

---

### 4.8 Config (配置) — 🟢 稳定

#### `GET /api/v1/config`

获取当前运行时配置 (敏感字段已脱敏)。

**响应** `200`: `dict`
```json
{
  "api": { "docs_url": "/docs", "slow_request_ms": 1000 },
  "monitoring": { "prometheus": { "enabled": true } },
  "auth": { "algorithm": "RS256", "access_token_expire_minutes": 15 },
  "database": { "path": "data/cost_control.db" },
  "agent": { "...": "..." }
}
```

---

### 4.9 Advanced Analytics (高级分析) — 🟢 稳定

#### `GET /api/v1/attribution`

成本归因分析。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `dimension` | string | 否 | `model_project` | `model` / `project` / `model_project` / `day_of_week` / `hour_of_day` / `tool` |

**响应** `200`: `list[AttributionItem]`

#### `GET /api/v1/period-comparison`

环比分析。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `period` | string | 否 | `week` | `day` / `week` / `month` |
| `metric` | string | 否 | `cost` | `cost` / `sessions` / `tokens` |
| `group_by` | string | 否 | `model` | `model` / `project` |

**响应** `200`: `list[PeriodComparison]`

#### `GET /api/v1/forecast`

成本预测。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `days` | int | 否 | 7 | 预测天数 (1-90) |
| `method` | string | 否 | `ensemble` | `sma` / `ema` / `double_ema` / `linear` / `ensemble` |

**响应** `200`: `ForecastResponse`
```json
{
  "method": "ensemble",
  "forecast_days": 7,
  "data_points_used": 30,
  "last_historical_date": "2026-06-03",
  "predictions": [
    { "day_offset": 1, "date": "2026-06-04", "predicted_cost": 0.85, "ci_lower": 0.62, "ci_upper": 1.08, "method": "ensemble" }
  ]
}
```

#### `GET /api/v1/forecast/backtest`

预测方法回测。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `method` | string | 否 | `sma` | 预测方法 |
| `holdout_days` | int | 否 | 7 | 留出天数 (1-30) |

**响应** `200`: `dict`

#### `GET /api/v1/anomalies`

异常检测。

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `method` | string | 否 | `zscore` | `zscore` / `iqr` / `moving_avg` / `ensemble` |
| `threshold` | float | 否 | 2.5 | 异常阈值 (0.5-10.0) |
| `window_days` | int | 否 | 30 | 分析窗口 (5-365) |

**响应** `200`: `list[AnomalyResult]`

#### `GET /api/v1/anomalies/summary`

异常汇总统计。

**响应** `200`: `dict`

---

### 4.10 Settings (设置) — 🟢 稳定

#### `GET /api/v1/settings`

获取完整配置。

**响应** `200**: `FullConfigResponse`
```json
{
  "env": "development",
  "config": { "...": "..." },
  "config_hash": "abc123def456",
  "loaded_at": "2026-06-03T08:00:00"
}
```

#### `GET /api/v1/settings/history`

配置版本历史。

| 参数 | 类型 | 必填 | 默认 |
|------|------|------|------|
| `limit` | int | 否 | 20 |

**响应** `200`: `SettingsHistoryResponse`

#### `POST /api/v1/settings/reload`

热重载配置。

**响应** `200`: `ConfigReloadResponse`

#### `POST /api/v1/settings/save-version`

保存当前配置快照。

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `comment` | string | 是 | 版本备注 |
| `created_by` | string | 是 | 创建者 |

**响应** `200`: `SaveVersionResponse`

#### `POST /api/v1/settings/rollback/{version_id}`

回滚到指定版本。

**请求体**: `ConfigRollbackRequest` → **响应** `200`: `ConfigRollbackResponse`

#### `GET /api/v1/settings/{section}`

获取指定配置段。`section` 支持点号路径如 `api.docs_url`。

**响应** `200**: `ConfigSectionResponse`

---

### 4.11 Authentication (认证) — 🟡 实验

> 认证流程稳定，但限流策略和令牌有效期可能在后续调整。

#### `POST /api/v1/auth/register`

**限流**: 3 次/分钟/IP

**请求体**: `RegisterRequest`
```json
{
  "email": "user@example.com",
  "username": "johndoe",
  "password": "SecureP@ss1",
  "password_confirm": "SecureP@ss1"
}
```

**响应** `201`: `UserResponse`

#### `POST /api/v1/auth/login`

**限流**: 5 次/分钟/IP

**请求体**: `LoginRequest`
```json
{
  "email": "user@example.com",
  "password": "SecureP@ss1"
}
```

**响应** `200`: `TokenResponse`
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 900
}
```

#### `POST /api/v1/auth/refresh`

**限流**: 10 次/分钟/IP

**请求体**: `RefreshRequest`
```json
{ "refresh_token": "eyJ..." }
```

**响应** `200**: `TokenResponse`

#### `GET /api/v1/auth/me`

**需认证** · **限流**: 60 次/分钟

**响应** `200`: `UserResponse`

#### `POST /api/v1/auth/switch-org`

**需认证**

**请求体**: `SwitchOrgRequest` → **响应** `200`: `SwitchOrgResponse`

#### `GET /api/v1/auth/my-organizations`

**需认证** → **响应** `200`: `list[dict]`

---

### 4.12 Organizations (组织) — 🟡 实验

> 多租户功能较新，RBAC 策略可能微调。

#### `POST /api/v1/organizations` — 需认证 — **响应** `201`: `OrganizationResponse`
#### `GET /api/v1/organizations` — 需认证 — **响应** `200`: `list[dict]`
#### `GET /api/v1/organizations/{org_id}` — 需认证 — **响应** `200`: `OrganizationResponse`
#### `PATCH /api/v1/organizations/{org_id}` — 需认证 — **响应** `200`: `OrganizationResponse`
#### `DELETE /api/v1/organizations/{org_id}` — 需认证 — **响应** `204`

---

### 4.13 Organization Members (组织成员) — 🟡 实验

#### `GET /api/v1/organizations/{org_id}/members` — 需认证 — **响应** `200`: `list[dict]`
#### `POST /api/v1/organizations/{org_id}/members` — 需认证 — **响应** `201`: `OrganizationMemberResponse`
#### `PATCH /api/v1/organizations/{org_id}/members/{member_id}/role` — 需认证 — **响应** `200`: `OrganizationMemberResponse`
#### `DELETE /api/v1/organizations/{org_id}/members/{member_id}` — 需认证 — **响应** `204`
#### `POST /api/v1/organizations/{org_id}/leave` — 需认证 — **响应** `200`

---

### 4.14 Invitations (邀请) — 🟡 实验

#### `GET /api/v1/organizations/{org_id}/invitations` — 需认证 — **响应** `200`: `list[dict]`
#### `POST /api/v1/organizations/{org_id}/invitations` — 需认证 — **响应** `201`: `InvitationResponse`
#### `DELETE /api/v1/organizations/{org_id}/invitations/{invitation_id}` — 需认证 — **响应** `204`
#### `POST /api/v1/invitations/accept` — 需认证 — **响应** `200`
#### `GET /api/v1/invitations/pending` — 需认证 — **响应** `200`: `list[dict]`

---

### 4.15 Organization Projects (组织项目) — 🟡 实验

#### `POST /api/v1/organizations/{org_id}/projects` — 需认证 — **响应** `201`: `ProjectResponse`
#### `GET /api/v1/organizations/{org_id}/projects` — 需认证 — **响应** `200`: `list[dict]`
#### `GET /api/v1/organizations/{org_id}/projects/{project_id}` — 需认证 — **响应** `200`: `ProjectResponse`
#### `PATCH /api/v1/organizations/{org_id}/projects/{project_id}` — 需认证 — **响应** `200`: `ProjectResponse`
#### `DELETE /api/v1/organizations/{org_id}/projects/{project_id}` — 需认证 — **响应** `204`

---

### 4.16 Root Cause Analysis (根因分析) — 🟡 实验

> LLM 依赖, prompt 策略和输出格式可能演进。

#### `POST /api/v1/root-cause/trigger`

触发根因分析。

**请求体**: `RCATriggerRequest`
```json
{
  "session_ids": ["abc123"],
  "anomaly_data": null,
  "use_llm": true,
  "llm_provider": "deepseek"
}
```

**响应** `201`: `RCAResult`

#### `GET /api/v1/root-cause/history`

分页查询分析历史。

| 参数 | 类型 | 必填 | 默认 |
|------|------|------|------|
| `limit` | int | 否 | 20 (最大 100) |
| `offset` | int | 否 | 0 |
| `severity` | string | 否 | — |
| `trigger_type` | string | 否 | — |

#### `GET /api/v1/root-cause/{analysis_id}`

获取分析详情 → **响应** `200`: `RCAResult`

#### `POST /api/v1/root-cause/{analysis_id}/feedback`

提交反馈 → **请求体**: `RCAFeedbackRequest` → **响应** `200`: `RCAResult`

---

### 4.17 Optimization Agent (优化代理) — 🟡 实验

> 最新功能, LLM 依赖, 状态机和行为可能迭代。

#### `POST /api/v1/agent/analyze`

触发系统瓶颈分析。

**请求体**: `AnalyzeRequest`
```json
{ "use_llm": true, "llm_provider": "deepseek" }
```

**响应** `201`: `BottleneckReport`

#### `GET /api/v1/agent/status`

Agent 当前状态 → **响应** `200`: `AgentStatusResponse`
```json
{ "status": "idle", "current_plan_id": null, "last_error": null }
```

#### `GET /api/v1/agent/plans`

优化计划列表。

| 参数 | 类型 | 必填 | 默认 |
|------|------|------|------|
| `limit` | int | 否 | 20 (最大 100) |
| `offset` | int | 否 | 0 |
| `status` | string | 否 | — |

**响应** `200**: `PlanListResponse`

#### `GET /api/v1/agent/plans/{plan_id}`

计划详情 → **响应** `200`: `OptimizationPlan`

#### `POST /api/v1/agent/plans/{plan_id}/execute`

执行计划中的动作。

**请求体**: `ExecuteRequest`
```json
{ "action_ids": [0, 1, 3], "dry_run": false }
```

**响应** `200`: `ExecutionResult`

#### `GET /api/v1/agent/history`

执行历史。

| 参数 | 类型 | 必填 | 默认 |
|------|------|------|------|
| `plan_id` | int | 否 | — |
| `limit` | int | 否 | 50 (最大 200) |
| `offset` | int | 否 | 0 |

**响应** `200`: `ExecutionHistoryResponse`

#### `GET /api/v1/agent/stats`

执行统计 → **响应** `200`: `AgentStatsResponse`

---

## 5. Schema 目录 (78 个模型)

### 5.1 Auth (认证)

| Schema | 类型 | 字段数 |
|--------|------|--------|
| `RegisterRequest` | Request | 4 (email, username, password, password_confirm) |
| `LoginRequest` | Request | 2 (email, password) |
| `RefreshRequest` | Request | 1 (refresh_token) |
| `TokenResponse` | Response | 4 (access_token, refresh_token, token_type, expires_in) |
| `UserResponse` | Response | 6 (id, email, username, is_superuser, last_login, created_at) |

### 5.2 Common (公共)

| Schema | 类型 | 字段 |
|--------|------|------|
| `MessageResponse` | Response | `detail: str` |
| `PaginationParams` | dataclass | `limit: int, offset: int` |
| `PaginatedResponse[T]` | generic | `items: list[T], total: int, limit: int, offset: int` |

### 5.3 Overview (概览)

| Schema | 字段 |
|--------|------|
| `OverviewResponse` | total_cost_rmb, total_sessions, total_tokens, avg_tokens_per_rmb, cache_hit_rate |
| `DailyTrendItem` | date, sessions, input_tokens, output_tokens, total_cost, api_cost, local_cost, model, optimization_savings, avg_tokens_per_session |

### 5.4 Sessions (会话)

| Schema | 字段 |
|--------|------|
| `SessionItem` | session_id, project, model, started_at, ended_at, status, cwd, input_tokens, output_tokens, total_cost, api_cost, local_cost, duration_min, tool_calls, tokens_per_rmb |
| `SessionDetail` | 继承 SessionItem + cache_hit_tokens, tool_events: list[ToolEventItem] |
| `ToolEventItem` | name, input_size, result_size, est_input_tokens, est_result_tokens, timestamp |
| `PaginatedSessions` | items: list[SessionItem], total, limit, offset |

### 5.5 Projects (项目)

| Schema | 字段 |
|--------|------|
| `ProjectItem` | project, path, first_session, last_session, sessions, total_cost, cost_saved |

### 5.6 Budgets (预算)

| Schema | 字段 |
|--------|------|
| `BudgetCreate` | name, project_name, monthly_limit, warning_pct, critical_pct, enabled, notification_channels |
| `BudgetToggle` | enabled: bool |
| `BudgetItem` | id, name, project_name, monthly_limit_rmb, warning_pct, critical_pct, current_spend_rmb, period_start, period_end, enabled, notification_channels, last_alerted_at, last_alert_level, spend_pct, status |
| `BudgetDetail` | 继承 BudgetItem + daily_burn, projected_monthly, days_elapsed, days_remaining, ideal_daily_burn, burn_status |

### 5.7 Alerts (告警)

| Schema | 字段 |
|--------|------|
| `AlertItem` | id, budget_id, budget_name, alert_level, alert_title, alert_message, channels_used, current_spend, monthly_limit, spend_pct, triggered_at |
| `BudgetThresholdResult` | budget_name, status, spend_pct, current_spend, monthly_limit |
| `SpikeResult` | budget_name, today_cost, avg_daily_cost, spike_ratio |
| `AlertCheckResult` | budgets: list[BudgetThresholdResult], spikes: list[SpikeResult] |

### 5.8 Optimization (优化规则)

| Schema | 字段 |
|--------|------|
| `RuleItem` | id, name, type, threshold, suggestion, severity, enabled, last_triggered |
| `RuleCreate` | rule_name, rule_type, condition_sql, threshold, suggestion, severity |
| `RuleUpdate` | 所有字段可选: rule_name, rule_type, condition_sql, threshold, suggestion, severity, enabled |
| `RuleTemplate` | name, description, rule_type, condition_sql, threshold, suggestion, severity |
| `RuleTestResult` | valid, error, findings: list[dict], total_violations |
| `OptimizationLogItem` | id, rule_name, severity, session_id, pattern, affected_tokens, savings_rmb, was_applied, created_at |

### 5.9 Models (模型)

| Schema | 字段 |
|--------|------|
| `ModelDistributionItem` | model, count, total_cost |

### 5.10 Analytics (高级分析)

| Schema | 字段 |
|--------|------|
| `AttributionItem` | dimension_key, dimension_type, session_count, total_cost_rmb, pct_of_total, sub_items |
| `AttributionSubItem` | key, value |
| `PeriodComparison` | group_key, current_period_value, previous_period_value, absolute_change, percentage_change, direction |
| `ForecastPoint` | day_offset, date, predicted_cost, ci_lower, ci_upper, method |
| `ForecastResponse` | method, forecast_days, data_points_used, last_historical_date, predictions |
| `AnomalyResult` | session_id, metric, value, score, mean, method, severity, cost_rmb, tokens |

### 5.11 Cache

| Schema | 字段 |
|--------|------|
| `CacheStats` | l1_size, l1_max_size, l1_hit_rate, l2_available, l2_hit_rate, redis_connected, redis_pool_size, redis_pool_idle, overall_hit_rate, total_hits, total_misses, avg_latency_ms, p50/p95/p99_latency_ms, per_tag |
| `TagStats` | tag, hit_count, miss_count, entry_count, hit_rate |
| `InvalidationRequest` | tag, pattern |
| `InvalidationResult` | tag, pattern, l1_removed, l2_removed, total_removed |
| `CacheHealthResponse` | status, l1_healthy, l2_healthy, l2_enabled, message |

### 5.12 Settings (设置)

| Schema | 字段 |
|--------|------|
| `FullConfigResponse` | env, config: dict, config_hash, loaded_at |
| `ConfigSectionResponse` | section, data: dict, hash |
| `ConfigReloadResponse` | success, config_hash, changes_detected, sections_changed, message |
| `SaveVersionResponse` | version_id, config_hash, message |
| `SettingsHistoryItem` | id, env, config_hash, created_at, created_by, comment |
| `SettingsHistoryResponse` | versions: list[SettingsHistoryItem], total |
| `ConfigRollbackRequest` | confirm: bool |
| `ConfigRollbackResponse` | success, version_id, previous_hash, current_hash, sections_changed, message |

### 5.13 Organizations & RBAC

| Schema | 字段 |
|--------|------|
| `OrganizationCreate` | name, slug, description |
| `OrganizationUpdate` | name?, description?, is_active? |
| `OrganizationResponse` | id, name, slug, description, is_active, member_count, project_count, role, created_at, updated_at |
| `OrganizationMemberResponse` | id, user_id, email, username, role, joined_at, invited_by_email |
| `AddMemberRequest` | user_id, role (admin\|manager\|viewer) |
| `UpdateMemberRoleRequest` | role (admin\|manager\|viewer) |
| `SwitchOrgRequest` | org_id |
| `SwitchOrgResponse` | access_token, refresh_token, token_type, expires_in, org_id, org_slug, org_name, role |
| `InvitationCreate` | email, role |
| `InvitationAccept` | token |
| `InvitationResponse` | id, org_id, org_name, email, role, token, status, invited_by_email, accepted_by_email, expires_at, accepted_at, created_at |
| `ProjectCreateRequest` | name, slug, description?, path? |
| `ProjectUpdateRequest` | name?, description?, path?, is_active? |
| `ProjectResponse` | id, org_id, org_slug, name, slug, description, path, is_active, total_sessions, total_cost_rmb, created_by, created_at, updated_at |

### 5.14 Root Cause Analysis

| Schema | 字段 |
|--------|------|
| `RCATriggerRequest` | session_ids, anomaly_data?, use_llm, llm_provider |
| `RCAResult` | id, session_ids, trigger_type, severity, confidence_score, primary_cause, root_cause_description, contributing_factors, patterns_matched, recommendations, total_cost_impact_rmb, llm_used, llm_provider, llm_summary, feedback, feedback_note, created_at |
| `RCAPatternMatch` | pattern_name, description, matched, confidence, details |
| `RCARecommendation` | priority, category, title, description, estimated_savings_rmb |
| `RCAListItem` | id, session_count, trigger_type, severity, primary_cause, confidence_score, total_cost_impact_rmb, llm_used, feedback, created_at |
| `RCAFeedbackRequest` | feedback, note |

### 5.15 Optimization Agent

| Schema | 字段 |
|--------|------|
| `AnalyzeRequest` | use_llm, llm_provider |
| `BottleneckItem` | category, severity, title, description, estimated_monthly_impact_rmb, evidence, suggestion |
| `MetricsSummary` | table_row_counts, avg_cache_hit_rate, model_count, tool_types, rule_findings_count, anomaly_count |
| `BottleneckReport` | bottlenecks: list[BottleneckItem], metrics_summary, llm_used, llm_provider |
| `OptimizationAction` | action_index, category, priority, title, description, estimated_savings_rmb, risk, auto_applicable, evidence, suggestion, verification_query |
| `OptimizationPlan` | id, status, mode, bottlenecks, actions, total_estimated_savings_rmb, total_actual_savings_rmb, actions_total, actions_executed, llm_used, llm_provider, metrics_summary, created_at, completed_at |
| `PlanListItem` | id, status, mode, actions_total, actions_executed, total_estimated_savings_rmb, total_actual_savings_rmb, llm_used, created_at |
| `PlanListResponse` | items: list[PlanListItem], total, limit, offset |
| `ExecuteRequest` | action_ids: list[int], dry_run: bool |
| `ExecutionActionResult` | action_index, title, category, mode, status, savings_achieved_rmb, note, error |
| `ExecutionResult` | executed, total_actions, results: list[ExecutionActionResult], total_savings_rmb, dry_run, plan_id |
| `ExecutionHistoryItem` | id, plan_id, action_index, action_title, category, mode, status, savings_achieved_rmb, created_at |
| `ExecutionHistoryResponse` | items: list[ExecutionHistoryItem], total, limit, offset |
| `AgentStatusResponse` | status, current_plan_id, last_error |
| `AgentStatsResponse` | total_executions, completed_count, pending_count, total_savings_achieved_rmb |

---

## 6. 通用约定

### 6.1 分页

使用 `limit` + `offset` 的分页端点均返回以下结构:

```json
{
  "items": [...],
  "total": 156,
  "limit": 50,
  "offset": 0
}
```

### 6.2 日期时间

- 所有日期返回 ISO 格式 `YYYY-MM-DD`
- 所有时间戳返回 ISO 8601 格式 `YYYY-MM-DDTHH:MM:SS`

### 6.3 金额

- 所有金额单位为 **人民币 (RMB)**, 精度为浮点数 (最多 6 位小数)

### 6.4 认证

- 需要认证的端点返回 `401` + 统一错误包络
- Token 过期返回 `401` 并提示刷新
- 权限不足返回 `403`

---

## 7. WebSocket

**本项目当前无 WebSocket 端点。** 所有通信均为 REST/HTTP。

---

## 8. OpenAPI 规范文件

完整 OpenAPI 3.1.0 规范文件已生成至:

```
data/openapi_schema.json    (196 KB)
```

可通过 Swagger UI (`/docs`) 或 Redoc 浏览, 也可直接导入 Postman / Hoppscotch。

---

## 9. 汇总统计

| 分类 | 端点 | 状态 |
|------|------|------|
| Overview | 2 | 🟢 稳定 |
| Sessions | 2 | 🟢 稳定 |
| Projects | 2 | 🟢 稳定 |
| Budgets | 5 | 🟢 稳定 |
| Alerts | 2 | 🟢 稳定 |
| Optimization | 8 | 🟢 稳定 |
| Models | 2 | 🟢 稳定 |
| Config | 1 | 🟢 稳定 |
| Advanced Analytics | 6 | 🟢 稳定 |
| Settings | 6 | 🟢 稳定 |
| Authentication | 6 | 🟡 实验 |
| Organizations | 5 | 🟡 实验 |
| Organization Members | 5 | 🟡 实验 |
| Invitations | 5 | 🟡 实验 |
| Organization Projects | 5 | 🟡 实验 |
| Root Cause Analysis | 4 | 🟡 实验 |
| Optimization Agent | 7 | 🟡 实验 |
| (Prometheus) | 1 | 隐藏 |
| **合计** | **74** | **36 稳定 / 37 实验** |

---

> *API Freeze 生效时间: 2026-06-03*  
> *稳定端点契约在后续前端升级期间不得修改。实验端点允许调整, 但需同步更新本文档。*
