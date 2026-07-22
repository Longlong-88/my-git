---
name: Backend API Reference for Frontend Development
description: Complete API reference with auth flow, error patterns, endpoint catalog, request/response examples — for frontend development
type: reference
---

# Backend API Reference — 前端开发指南

## 快速开始

| 项目 | 值 |
|------|-----|
| Base URL | `http://localhost:8000/api/v1` |
| Health Check | `GET http://localhost:8000/health` |
| API Docs (Swagger) | `http://localhost:8000/docs` |
| Content-Type | `application/json` |
| Auth Header | `Authorization: Bearer <access_token>` |
| Timeout | 30s（建议） |
| CORS | 全开放（`*`） |

---

## 1. 认证流程

### 注册

```
POST /api/v1/auth/register
```

请求体：
```json
{
  "email": "user@example.com",
  "username": "alice",
  "password": "MyPass123",
  "password_confirm": "MyPass123"
}
```
- `username`: 3-50字符，唯一
- `password`: 8-128字符，必须含字母+数字
- `password_confirm`: 必须与 password 一致

成功响应 (201)：返回 `UserResponse`

### 登录

```
POST /api/v1/auth/login
```

请求体：
```json
{
  "email": "alice",        // 支持用户名或邮箱
  "password": "MyPass123"
}
```

成功响应 (200)：
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 900         // access_token 15分钟过期
}
```

- `email` 字段可填邮箱或用户名
- 连续 5 次失败锁定账户
- 限流：登录 5/min

### 刷新 Token

```
POST /api/v1/auth/refresh
Authorization: Bearer <refresh_token>
```

请求体：`{"refresh_token": "<token>"}`

成功响应：返回新的 `TokenResponse`（旧 refresh_token 立即失效，token rotation 机制）

### 获取当前用户

```
GET /api/v1/auth/me
Authorization: Bearer <access_token>
```

响应 (200)：
```json
{
  "id": 1,
  "email": "user@example.com",
  "username": "alice",
  "is_superuser": false,
  "last_login": "2026-06-03T10:30:00Z",
  "created_at": "2026-05-01T08:00:00Z"
}
```

### 错误码速查

| HTTP 状态码 | code | 含义 |
|------------|------|------|
| 401 | AUTH_REQUIRED | Token 缺失/无效/过期 |
| 403 | PERMISSION_DENIED | 权限不足 |
| 404 | NOT_FOUND | 资源不存在 |
| 409 | CONFLICT | 数据冲突（如重复用户名） |
| 422 | VALIDATION_ERROR | 请求参数校验失败 |
| 500 | INTERNAL_ERROR | 服务器内部错误 |
| 503 | SERVICE_UNAVAILABLE | 服务不可用 |

所有错误响应格式：
```json
{
  "code": 401,
  "message": "可读的错误描述",
  "detail": {}          // 可选，额外的错误详情
}
```

---

## 2. API 端点全景图

### 2.1 概览 & 趋势

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/overview` | — | `OverviewResponse` | KPI 总览：总费用/会话数/Token数/效率/缓存命中率 |
| GET | `/trends/daily` | `start_date?`, `end_date?` | `list[DailyTrendItem]` | 每日费用/会话/Token 趋势 |

**OverviewResponse:**
```json
{
  "total_cost_rmb": 12.3456,
  "total_sessions": 150,
  "total_tokens": 2500000,
  "avg_tokens_per_rmb": 202429.0,
  "cache_hit_rate": 0.85
}
```

**DailyTrendItem:**
```json
{
  "date": "2026-06-03",
  "sessions": 12,
  "input_tokens": 120000,
  "output_tokens": 80000,
  "total_cost": 1.2345,
  "api_cost": 1.2000,
  "local_cost": 0.0345,
  "model": "deepseek-v4-pro",
  "optimization_savings": 0.1000,
  "avg_tokens_per_session": 16666
}
```

### 2.2 会话 (Sessions)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/sessions` | `project?`, `model?`, `start_date?`, `end_date?`, `limit`=50, `offset`=0 | `PaginatedSessions` | 分页会话列表 |
| GET | `/sessions/{session_id}` | path: `session_id` (str) | `SessionDetail` | 会话详情含工具事件 |

**PaginatedSessions:**
```json
{
  "items": [ { "session_id": "abc123...", "project": "my-project", "model": "deepseek-v4-pro", "started_at": "...", "ended_at": "...", "status": "completed", "cwd": "/path/to/project", "input_tokens": 5000, "output_tokens": 3000, "total_cost": 0.0456, "api_cost": 0.0400, "local_cost": 0.0056, "duration_min": 12.5, "tool_calls": 8, "tokens_per_rmb": 175000 } ],
  "total": 150,
  "limit": 50,
  "offset": 0
}
```

**SessionDetail** 在 SessionItem 基础上增加：
```json
{
  "...以上所有 SessionItem 字段...": "...",
  "cache_hit_tokens": 2000,
  "tool_events": [
    {
      "name": "Read",
      "input_size": 1024,
      "result_size": 2048,
      "est_input_tokens": 250,
      "est_result_tokens": 500,
      "timestamp": "2026-06-03T10:30:00Z"
    }
  ]
}
```

### 2.3 项目 (Projects)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/projects` | — | `list[ProjectItem]` | 所有项目汇总 |
| GET | `/projects/names` | — | `list[str]` | 项目名称列表（下拉框用） |
| GET | `/projects/{name}` | path: `name` | `ProjectItem` | 单个项目详情 |

**ProjectItem:**
```json
{
  "project": "my-project",
  "path": "/home/user/projects/my-project",
  "first_session": "2026-05-01T08:00:00Z",
  "last_session": "2026-06-03T18:00:00Z",
  "sessions": 45,
  "total_cost": 5.6789,
  "cost_saved": 0.5000
}
```

### 2.4 预算 (Budgets)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/budgets` | — | `list[BudgetItem]` | 所有预算列表 |
| GET | `/budgets/overview` | — | `list[dict]` | 预算概览聚合 |
| GET | `/budgets/daily-spend` | `project_name?` | `list[dict]` | 当月每日支出 |
| GET | `/budgets/{budget_id}` | path: `id` (int) | `BudgetDetail` | 预算详情含燃烧率 |
| POST | `/budgets` | body: `BudgetCreate` | `BudgetItem` (201) | 创建/更新预算 |
| POST | `/budgets/ensure-global` | — | `dict` | 创建默认全局预算 |
| PUT | `/budgets/{budget_id}/toggle` | `enabled` (bool) | `BudgetItem` | 启用/禁用预算 |
| DELETE | `/budgets/{budget_id}` | path: `id` (int) | `MessageResponse` | 删除预算 |

**BudgetCreate 请求体:**
```json
{
  "name": "月度AI费用预算",
  "project_name": "my-project",
  "monthly_limit": 100.0,
  "warning_pct": 80,
  "critical_pct": 100,
  "enabled": true,
  "notification_channels": "console,slack"
}
```

**BudgetDetail:**
```json
{
  "id": 1,
  "name": "月度AI费用预算",
  "project_name": "my-project",
  "monthly_limit_rmb": 100.0,
  "warning_pct": 80,
  "critical_pct": 100,
  "current_spend_rmb": 45.6789,
  "period_start": "2026-06-01",
  "period_end": "2026-06-30",
  "enabled": true,
  "notification_channels": "console,slack",
  "last_alerted_at": null,
  "last_alert_level": null,
  "spend_pct": 45.68,
  "status": "ok",
  "daily_burn": 1.52,
  "projected_monthly": 45.64,
  "days_elapsed": 3,
  "days_remaining": 27,
  "ideal_daily_burn": 3.33,
  "burn_status": "under"
}
```

### 2.5 告警 (Alerts)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/alerts` | `budget_id?`, `alert_level?`, `limit`=50 | `list[AlertItem]` | 告警历史 |
| POST | `/alerts/check` | — | `AlertCheckResult` | 执行阈值+尖峰检查 |

### 2.6 模型统计 (Models)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/models` | — | `list[str]` | 所有模型名称 |
| GET | `/models/distribution` | — | `list[ModelDistributionItem]` | 模型使用分布 |

### 2.7 模型路由 (Model Router)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| POST | `/model-router/score` | `prompt_text`, `tool_count` | `ComplexityScoreResponse` | 复杂度评分 |
| POST | `/model-router/recommend` | `complexity_score`, `thresholds?` | `RecommendModelResponse` | 模型推荐 |
| POST | `/model-router/route` | `session_id`, `prompt_text`, `tool_count`, `thresholds?` | `RouteResponse` | 路由决策并记录 |
| GET | `/model-router/stats` | — | `RoutingStatsResponse` | 路由统计汇总 |
| GET | `/model-router/log` | `limit`=50 (1-500), `session_id?` | `list[RouterLogEntry]` | 路由决策日志 |

### 2.8 分析引擎 (Analysis)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/analysis/recommendations` | — | `list[dict]` | 优先级排序的优化建议 |
| GET | `/analysis/savings-potential` | — | `dict` | 按类别可节省费用 |
| GET | `/analysis/cost-trend` | `days`=30 (3-365) | `dict` | 趋势方向/斜率/波动率 |
| GET | `/analysis/monthly-projection` | `days`=30 (7-365) | `dict` | 月度费用预测 |
| GET | `/analysis/project-trends` | `days`=30 (3-365) | `list[dict]` | 每个项目的费用分解 |
| GET | `/analysis/savings-summary` | — | `dict` | 支出 vs 潜在 vs 已实施 |
| GET | `/analysis/savings-trend` | `days`=30 (1-365) | `list[dict]` | 累计节省趋势 |
| GET | `/analysis/anomalies` | `threshold`=2.5, `window_days`=30 | `list[dict]` | Z-score 异常检测 |
| POST | `/analysis/run-cycle` | — | `dict` | 触发完整分析周期 |
| POST | `/analysis/score-complexity` | `prompt_text`, `tool_count` | `dict` | 复杂度评分 |
| POST | `/analysis/recommend-model` | `complexity_score`, `thresholds?` | `dict` | 模型推荐 |

### 2.9 高级分析 (Advanced Analytics)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/analytics/attribution` | `dimension`=model_project | `list[AttributionItem]` | 6维度成本归因 |
| GET | `/analytics/period-comparison` | `period`, `metric`, `group_by` | `list[PeriodComparison]` | 环比分析 |
| GET | `/analytics/forecast` | `days` (1-90), `method` | `ForecastResponse` | 5种方法费用预测 |
| GET | `/analytics/forecast/backtest` | `method`, `holdout_days` (1-30) | `dict` | 预测回测 |
| GET | `/analytics/anomalies` | `method`, `threshold` (0.5-10), `window_days` (5-365) | `list[AnomalyResult]` | 多方法异常检测 |
| GET | `/analytics/anomalies/summary` | 同上 | `dict` | 异常摘要含严重度分布 |

**attribution dimension 可选值**: `model_project`, `tool`, `time_of_day`, `day_of_week`, `duration`, `weekly`

**forecast method 可选值**: `sma`, `ema`, `double_ema`, `linear`, `ensemble`

**anomaly method 可选值**: `zscore`, `iqr`, `moving_avg`, `ensemble`

### 2.10 优化规则 (Optimization)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/optimization/rules` | — | `list[RuleItem]` | 所有规则（含种子规则） |
| GET | `/optimization/rules/templates` | — | `list[RuleTemplate]` | 4个预建模板 |
| GET | `/optimization/rules/custom` | — | `list[dict]` | 仅自定义规则（id>8） |
| GET | `/optimization/rules/check-name` | `name` | `dict` | 检查规则名是否重复 |
| GET | `/optimization/log` | `limit`=50 | `list[OptimizationLogItem]` | 检测日志 |
| GET | `/optimization/savings-by-type` | — | `list[dict]` | 按规则类型的节省汇总 |
| GET | `/optimization/auto-apply-summary` | — | `dict` | 自动应用统计 |
| GET | `/optimization/auto-apply-candidates` | `threshold?` | `list[dict]` | 未应用的高置信度发现 |
| POST | `/optimization/rules` | body: `RuleCreate` | `RuleItem` (201) | 创建自定义规则 |
| POST | `/optimization/rules/test` | body: `RuleCreate` | `RuleTestResult` | 试运行规则 |
| POST | `/optimization/auto-apply` | `threshold?`, `dry_run` | `dict` | 自动应用或试运行 |
| POST | `/optimization/log/{log_id}/mark-applied` | path: `id` (int) | `dict` | 标记为已应用 |
| PUT | `/optimization/rules/{rule_id}` | body: `RuleUpdate` | `RuleItem` | 更新规则 |
| PUT | `/optimization/rules/{rule_id}/toggle` | `enabled` (bool) | `RuleItem` | 启用/禁用规则 |
| DELETE | `/optimization/rules/{rule_id}` | path: `id` (int) | `MessageResponse` | 删除规则 |

**RuleCreate 请求体:**
```json
{
  "rule_name": "My Custom Rule",
  "rule_type": "custom_sql",
  "condition_sql": "SELECT session_id, total_cost_rmb as input_tokens FROM cost_summaries WHERE total_cost_rmb > ?",
  "threshold": 1.0,
  "suggestion": "检测到高成本会话",
  "severity": "high"
}
```
- `rule_type`: `custom_sql` | `prompt_length` | `tool_overuse` | `usage_pattern`
- `severity`: `low` | `medium` | `high`
- 种子规则（id 1-8）受保护不可删除/修改

### 2.11 设置 (Settings)

| 方法 | 路径 | 参数 | 响应 | 说明 |
|------|------|------|------|------|
| GET | `/settings` | — | `FullConfigResponse` | 完整配置（密钥脱敏） |
| GET | `/settings/history` | `limit`=20 | `SettingsHistoryResponse` | 配置版本历史 |
| GET | `/settings/{section}` | path: section name | `ConfigSectionResponse` | 单个配置节 |
| POST | `/settings/reload` | — | `ConfigReloadResponse` | 强制从磁盘重新加载 |
| POST | `/settings/save-version` | `comment`, `created_by` | `SaveVersionResponse` | 保存版本快照 |
| POST | `/settings/rollback/{version_id}` | path: `version_id` (int) | `ConfigRollbackResponse` | 回滚到指定版本 |

### 2.12 组织 (Organizations) — 多租户

| 方法 | 路径 | 响应 | 说明 |
|------|------|------|------|
| GET | `/organizations` | `list[dict]` | 我的组织列表 |
| POST | `/organizations` | `OrganizationResponse` (201) | 创建组织 |
| GET | `/organizations/{org_id}` | `OrganizationResponse` | 组织详情 |
| PATCH | `/organizations/{org_id}` | `OrganizationResponse` | 更新组织 |
| DELETE | `/organizations/{org_id}` | 204 | 删除组织 |
| GET | `/organizations/{org_id}/members` | `list[dict]` | 成员列表 |
| POST | `/organizations/{org_id}/members` | `OrganizationMemberResponse` (201) | 添加成员 |
| PATCH | `/organizations/{org_id}/members/{member_id}/role` | `OrganizationMemberResponse` | 修改角色 |
| DELETE | `/organizations/{org_id}/members/{member_id}` | 204 | 移除成员 |
| POST | `/organizations/{org_id}/leave` | `dict` | 退出组织 |
| GET | `/organizations/{org_id}/projects` | `list[dict]` | 组织项目列表 |
| POST | `/organizations/{org_id}/projects` | `ProjectResponse` (201) | 创建组织项目 |
| GET | `/organizations/{org_id}/projects/{project_id}` | `ProjectResponse` | 项目详情 |
| PATCH | `/organizations/{org_id}/projects/{project_id}` | `ProjectResponse` | 更新项目 |
| DELETE | `/organizations/{org_id}/projects/{project_id}` | 204 | 删除项目 |

角色枚举：`admin` > `manager` > `viewer`

### 2.13 邀请 (Invitations)

| 方法 | 路径 | 响应 | 说明 |
|------|------|------|------|
| GET | `/organizations/{org_id}/invitations` | `list[dict]` | 待处理邀请列表 |
| POST | `/organizations/{org_id}/invitations` | `InvitationResponse` (201) | 创建邀请 |
| DELETE | `/organizations/{org_id}/invitations/{invitation_id}` | 204 | 撤销邀请 |
| POST | `/invitations/accept` | `dict` | 通过 token 接受邀请 |
| GET | `/invitations/pending` | `list[dict]` | 我的待接受邀请 |

### 2.14 Root Cause Analysis

| 方法 | 路径 | 响应 | 说明 |
|------|------|------|------|
| GET | `/root-cause/history` | `list[dict]` | 分析历史（分页） |
| GET | `/root-cause/{analysis_id}` | `RCAResult` | 分析详情 |
| POST | `/root-cause/trigger` | `RCAResult` (201) | 触发根因分析 |
| POST | `/root-cause/{analysis_id}/feedback` | `RCAResult` | 提交反馈 |

### 2.15 AI Agent

| 方法 | 路径 | 响应 | 说明 |
|------|------|------|------|
| GET | `/agent/status` | `AgentStatusResponse` | Agent 状态 |
| GET | `/agent/plans` | `PlanListResponse` | 优化计划列表 |
| GET | `/agent/plans/{plan_id}` | `OptimizationPlan` | 计划详情含 Actions |
| GET | `/agent/history` | `ExecutionHistoryResponse` | 执行历史 |
| GET | `/agent/stats` | `AgentStatsResponse` | 聚合统计 |
| POST | `/agent/analyze` | `BottleneckReport` (201) | 触发瓶颈分析 |
| POST | `/agent/plans` | `OptimizationPlan` (201) | 从瓶颈报告创建计划 |
| POST | `/agent/plans/{plan_id}/execute` | `ExecutionResult` | 执行计划 Actions |

### 2.16 监控 & 配置

| 方法 | 路径 | 响应 | 说明 |
|------|------|------|------|
| GET | `/monitoring/status` | `MonitoringStatusResponse` | DB/Prometheus/Sentry/Grafana 状态 |
| GET | `/config` | `dict` | 合并配置（密钥已脱敏） |

---

## 3. 前端开发模式

### 3.1 API 调用模板

```typescript
// 推荐封装
const API_BASE = 'http://localhost:8000/api/v1';

async function apiRequest<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    token?: string;
  } = {}
): Promise<T> {
  const { method = 'GET', body, token } = options;
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: response.statusText }));
    throw new ApiError(response.status, error);
  }

  if (response.status === 204) return undefined as T;
  return response.json();
}
```

### 3.2 Auth 流程实现

```typescript
// 1. 登录
const { access_token, refresh_token } = await apiRequest('/auth/login', {
  method: 'POST',
  body: { email, password },
});

// 2. 存储 token
localStorage.setItem('access_token', access_token);
localStorage.setItem('refresh_token', refresh_token);

// 3. 所有后续请求携带 token
const data = await apiRequest('/overview', { token: access_token });

// 4. Token 过期时自动刷新
//    → POST /auth/refresh { refresh_token }
//    → 获得新 token pair，替换旧 token
//    → 重试原请求

// 5. 获取当前用户信息
const user = await apiRequest('/auth/me', { token: access_token });
```

### 3.3 错误处理

```typescript
class ApiError extends Error {
  constructor(
    public statusCode: number,
    public detail: { code: number; message: string; detail?: unknown }
  ) {
    super(detail.message || `HTTP ${statusCode}`);
  }

  get isAuthError() { return this.statusCode === 401; }
  get isForbidden() { return this.statusCode === 403; }
  get isNotFound() { return this.statusCode === 404; }
  get isValidationError() { return this.statusCode === 422; }
}

// 使用示例
try {
  const data = await apiRequest('/sessions');
} catch (err) {
  if (err instanceof ApiError) {
    if (err.isAuthError) redirectToLogin();
    else showToast(err.message);
  }
}
```

### 3.4 分页处理

所有分页接口遵循统一约定：
- 请求: `?limit=50&offset=0`
- 响应: `{ items: [...], total: 150, limit: 50, offset: 0 }`

```typescript
async function fetchAllPages<T>(path: string, token: string): Promise<T[]> {
  const limit = 100;
  let offset = 0;
  const all: T[] = [];
  while (true) {
    const res = await apiRequest<PaginatedResponse<T>>(
      `${path}?limit=${limit}&offset=${offset}`,
      { token }
    );
    all.push(...res.items);
    if (all.length >= res.total) break;
    offset += limit;
  }
  return all;
}
```

### 3.5 日期参数格式

所有日期参数使用 ISO 格式：`YYYY-MM-DD` 或 `YYYY-MM-DDTHH:MM:SS`

```
GET /sessions?start_date=2026-06-01&end_date=2026-06-03
GET /trends/daily?start_date=2026-05-01&end_date=2026-06-03
```

---

## 4. 页面 → API 映射速查

| Dashboard 页面 | 使用的 API 端点 |
|---------------|----------------|
| Dashboard (overview) | `/overview`, `/trends/daily`, `/models/distribution`, `/budgets` |
| Sessions | `/sessions`, `/sessions/{id}`, `/models`, `/projects/names` |
| Projects | `/projects`, `/projects/{name}` |
| Analysis & Insights | `/analysis/*` (全部 12 个端点) |
| Advanced Analytics | `/analytics/*` (全部 6 个端点) |
| Optimizations | `/optimization/*` (全部 15 个端点) |
| Budgets | `/budgets/*` (全部 8 个端点) |
| Alerts | `/alerts/*` (2 个端点) |
| Organizations | `/organizations/*` + `/invitations/*` (20+ 端点) |
| Settings | `/settings/*` (4 个端点) |
| Monitoring | `/monitoring/status` |
| Root Cause | `/root-cause/*` (3 个端点) |
| AI Agent | `/agent/*` (7 个端点) |
| Model Compare | `/models/distribution` |
| Account | `/auth/me`, `/auth/refresh` |
