# AI Cost Control Expert — 前端对接文档 v1.0

> **目标读者**: 前端开发者 (React / Vue / Streamlit 二次开发)  
> **API 版本**: v1.0.0  
> **基础 URL**: `http://<host>:8000/api/v1`  
> **API Freeze**: 稳定端点契约已冻结，前端可安全对接

---

## 1. 快速开始

### 1.1 基础配置

```javascript
// api-client.js
const API_BASE = '/api/v1';  // 或 'http://localhost:8000/api/v1'

async function apiGet(path, params = {}) {
  const url = new URL(path, window.location.origin);
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, v);
  });
  const res = await fetch(url, { headers: getHeaders() });
  if (!res.ok) throw await res.json();
  return res.json();
}

async function apiPost(path, body = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getHeaders() },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw await res.json();
  return res.json();
}

function getHeaders() {
  const token = localStorage.getItem('access_token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}
```

### 1.2 错误处理

所有 API 错误返回统一格式:

```typescript
interface ApiError {
  code: number;       // HTTP 状态码
  message: string;    // 人类可读描述
  detail?: any;       // 详细信息 (422 时含 errors 数组)
}
```

前端应统一拦截处理:

```javascript
async function handleApiError(error) {
  if (error.code === 401) {
    // Token 过期 → 尝试刷新或跳转登录
    const refreshed = await tryRefreshToken();
    if (!refreshed) window.location.href = '/login';
  } else if (error.code === 422) {
    // 表单校验错误 → 显示字段级错误
    showValidationErrors(error.detail?.errors || []);
  } else {
    // 其他错误 → Toast 通知
    showToast(error.message, 'error');
  }
}
```

### 1.3 认证流程

```
1. POST /auth/login → TokenResponse { access_token, refresh_token }
2. 存储 access_token → localStorage
3. 所有请求带 Authorization: Bearer <access_token>
4. 收到 401 → POST /auth/refresh → 新 TokenResponse
5. 刷新失败 → 跳转登录页
```

---

## 2. 页面-API 映射表

### 2.1 Dashboard 总览页 → `/` (Overview)

| UI 组件 | API 调用 | 刷新频率 |
|---------|---------|---------|
| 顶部指标卡片 (成本/会话/Token/效率) | `GET /overview` | 页面加载 + 手动刷新 |
| 每日成本趋势图 (折线图) | `GET /trends/daily?start_date=&end_date=` | 日期范围变化时 |
| 每日会话柱状图 | `GET /trends/daily?start_date=&end_date=` | 同上 |
| 模型分布饼图 | `GET /models/distribution` | 页面加载 |
| 模型成本对比柱状图 | (客户端聚合 sessions 数据) | — |
| 项目成本柱状图 | `GET /projects` | 页面加载 |

**数据流**:

```
页面加载
  ├─ GET /overview → 更新 5 个指标卡片
  ├─ GET /trends/daily → 更新趋势图 + 会话柱状图
  ├─ GET /models/distribution → 更新模型饼图
  └─ GET /projects → 更新项目柱状图
```

### 2.2 会话列表页 → `/sessions`

| UI 组件 | API 调用 |
|---------|---------|
| 会话表格 (分页) | `GET /sessions?limit=50&offset=0&project=&model=&start_date=&end_date=` |
| 过滤器 (项目/模型/日期) | 修改 query params 重新请求 |
| 会话详情抽屉 | `GET /sessions/{session_id}` |

**数据流**:

```
页面加载
  ├─ GET /projects (获取项目下拉选项)
  ├─ GET /models (获取模型下拉选项)
  └─ GET /sessions?limit=50&offset=0 → 渲染表格

用户点击某行
  └─ GET /sessions/{session_id} → 渲染详情抽屉 (含工具事件列表)
```

### 2.3 项目详情页 → `/projects`

| UI 组件 | API 调用 |
|---------|---------|
| 项目列表 | `GET /projects` |
| 项目详情 | `GET /projects/{name}` |
| 项目会话列表 | `GET /sessions?project={name}&limit=50` |

### 2.4 预算管理页 → `/budgets`

| UI 组件 | API 调用 |
|---------|---------|
| 预算卡片列表 | `GET /budgets` |
| 创建/编辑预算表单 | `POST /budgets` |
| 预算详情 (燃尽图) | `GET /budgets/{id}` |
| 删除预算 | `DELETE /budgets/{id}` |
| 启用/禁用开关 | `PUT /budgets/{id}/toggle` |

**数据流**:

```
页面加载
  └─ GET /budgets → 渲染卡片列表

创建预算
  └─ POST /budgets → 成功后重新 GET /budgets

点击预算卡片
  └─ GET /budgets/{id} → 渲染详情 + 燃尽图数据
```

### 2.5 告警页 → `/alerts`

| UI 组件 | API 调用 |
|---------|---------|
| 告警历史列表 | `GET /alerts?budget_id=&alert_level=&limit=50` |
| 手动告警检查按钮 | `POST /alerts/check` → 显示检查结果 |

**数据流**:

```
页面加载
  └─ GET /alerts → 渲染告警列表

点击"检查告警"
  └─ POST /alerts/check → 显示 budgets 状态 + spikes 尖刺
```

### 2.6 优化规则页 → `/optimizations`

| UI 组件 | API 调用 |
|---------|---------|
| 规则列表 | `GET /optimization/rules` |
| 规则模板 | `GET /optimization/rules/templates` |
| 创建规则表单 | `POST /optimization/rules` |
| 编辑规则表单 | `PUT /optimization/rules/{id}` |
| 删除规则 | `DELETE /optimization/rules/{id}` |
| 启用/禁用开关 | `PUT /optimization/rules/{id}/toggle?enabled=true` |
| SQL 测试预览 | `POST /optimization/rules/test` |
| 优化日志 | `GET /optimization/log?limit=50` |

### 2.7 高级分析页 → `/advanced-analytics`

| UI 组件 | API 调用 |
|---------|---------|
| 成本归因 (旭日图/桑基图) | `GET /attribution?dimension=model_project` |
| 环比分析表格 | `GET /period-comparison?period=week&metric=cost&group_by=model` |
| 成本预测折线图 | `GET /forecast?days=7&method=ensemble` |
| 预测回测 | `GET /forecast/backtest?method=sma&holdout_days=7` |
| 异常检测列表 | `GET /anomalies?method=zscore&threshold=2.5&window_days=30` |
| 异常汇总 | `GET /anomalies/summary` |

**dimension 参数枚举**: `model`, `project`, `model_project`, `day_of_week`, `hour_of_day`, `tool`  
**method 参数枚举 (forecast)**: `sma`, `ema`, `double_ema`, `linear`, `ensemble`  
**method 参数枚举 (anomalies)**: `zscore`, `iqr`, `moving_avg`, `ensemble`

### 2.8 设置页 → `/settings`

| UI 组件 | API 调用 |
|---------|---------|
| 完整配置展示 | `GET /settings` |
| 配置段详情 | `GET /settings/{section}` |
| 版本历史 | `GET /settings/history?limit=20` |
| 保存版本 | `POST /settings/save-version?comment=&created_by=` |
| 热重载 | `POST /settings/reload` |
| 回滚 | `POST /settings/rollback/{version_id}` |

### 2.9 根因分析页 → `/root-cause`

| UI 组件 | API 调用 |
|---------|---------|
| 触发分析 | `POST /root-cause/trigger` |
| 历史列表 | `GET /root-cause/history?limit=20&offset=0&severity=&trigger_type=` |
| 分析详情 | `GET /root-cause/{analysis_id}` |
| 提交反馈 | `POST /root-cause/{analysis_id}/feedback` |

### 2.10 优化 Agent 页 → `/agent`

| UI 组件 | API 调用 |
|---------|---------|
| Agent 状态卡片 | `GET /agent/status` |
| 触发瓶颈分析 | `POST /agent/analyze` |
| 优化计划列表 | `GET /agent/plans?limit=20&offset=0&status=` |
| 计划详情 | `GET /agent/plans/{plan_id}` |
| 执行计划 | `POST /agent/plans/{plan_id}/execute` |
| 执行历史 | `GET /agent/history?plan_id=&limit=50&offset=0` |
| 执行统计 | `GET /agent/stats` |

**Agent 状态枚举**: `idle`, `analyzing`, `planning`, `awaiting_approval`, `executing`, `verifying`, `complete`

### 2.11 组织管理页 → `/organizations` 🟡 实验

| UI 组件 | API 调用 |
|---------|---------|
| 组织列表 | `GET /organizations` |
| 创建组织 | `POST /organizations` |
| 编辑组织 | `PATCH /organizations/{org_id}` |
| 成员列表 | `GET /organizations/{org_id}/members` |
| 添加成员 | `POST /organizations/{org_id}/members` |
| 邀请列表 | `GET /organizations/{org_id}/invitations` |
| 创建邀请 | `POST /organizations/{org_id}/invitations` |
| 接受邀请 | `POST /invitations/accept` |
| 待处理邀请 | `GET /invitations/pending` |
| 项目列表 | `GET /organizations/{org_id}/projects` |

---

## 3. 示例代码片段

### 3.1 获取概览数据

```javascript
async function loadOverview() {
  const [overview, trends, modelDist, projects] = await Promise.all([
    apiGet('/overview'),
    apiGet('/trends/daily', { start_date: daysAgo(30), end_date: today() }),
    apiGet('/models/distribution'),
    apiGet('/projects'),
  ]);

  // 更新指标卡片
  updateMetricCards(overview);
  // 更新趋势图
  updateTrendChart(trends);
  // 更新模型饼图
  updateModelPie(modelDist);
  // 更新项目柱状图
  updateProjectBar(projects);
}
```

### 3.2 分页会话列表

```javascript
async function loadSessions(page = 0, filters = {}) {
  const limit = 50;
  const data = await apiGet('/sessions', {
    limit,
    offset: page * limit,
    ...filters,  // project, model, start_date, end_date
  });

  // data.items → 表格行
  // data.total → 总条数 (用于分页器)
  //   总页数 = Math.ceil(data.total / limit)
  renderTable(data.items);
  renderPagination({ current: page, total: data.total, pageSize: limit });
}
```

### 3.3 预算燃尽图

```javascript
async function loadBudgetDetail(budgetId) {
  const detail = await apiGet(`/budgets/${budgetId}`);

  // detail 包含燃尽分析字段:
  //   daily_burn         — 日均花费
  //   projected_monthly  — 预测月末花费
  //   days_elapsed       — 已过天数
  //   days_remaining     — 剩余天数
  //   ideal_daily_burn   — 理想日均花费
  //   burn_status        — "under" / "on_track" / "over"

  drawBurnChart({
    actual: computeCumulativeSpend(detail.current_spend_rmb),
    ideal: detail.ideal_daily_burn * detail.days_elapsed,
    projected: detail.projected_monthly,
    limit: detail.monthly_limit_rmb,
  });
}
```

### 3.4 成本预测图表

```javascript
async function loadForecast(method = 'ensemble', days = 7) {
  const forecast = await apiGet('/forecast', { method, days });

  // forecast.predictions → 数组
  //   prediction.date       → X 轴
  //   prediction.predicted_cost → Y 轴 (预测值)
  //   prediction.ci_lower    → 置信区间下界
  //   prediction.ci_upper    → 置信区间上界

  drawForecastChart({
    historical: loadHistoricalData(),  // 来自 trends/daily
    predictions: forecast.predictions,
    method: forecast.method,
  });
}
```

### 3.5 自定义规则 SQL 测试 (实时预览)

```javascript
async function testRule(ruleForm) {
  const result = await apiPost('/optimization/rules/test', {
    rule_name: ruleForm.name,
    rule_type: ruleForm.type,
    condition_sql: ruleForm.sql,
    threshold: ruleForm.threshold,
    suggestion: ruleForm.suggestion,
    severity: ruleForm.severity,
  });

  if (result.valid) {
    showPreview({
      findings: result.findings,
      totalViolations: result.total_violations,
    });
  } else {
    showSqlError(result.error);
  }
}
```

### 3.6 Agent 瓶颈分析 + 执行流程

```javascript
// 1. 触发分析
async function startAnalysis() {
  const report = await apiPost('/agent/analyze', {
    use_llm: true,
    llm_provider: 'deepseek',
  });

  // report.bottlenecks → 瓶颈列表 (按 category 分组):
  //   database / cache / code / model / token
  // report.metrics_summary → 系统指标摘要
  renderBottleneckReport(report);
}

// 2. 轮询状态
async function pollStatus() {
  const status = await apiGet('/agent/status');
  // status.status → 'analyzing' | 'planning' | 'awaiting_approval' | ...
  updateStatusBadge(status.status);
  if (status.status === 'awaiting_approval') {
    showApproveButton();
  }
}

// 3. 获取计划
async function loadPlan(planId) {
  const plan = await apiGet(`/agent/plans/${planId}`);
  // plan.actions[].action_index → 序号
  // plan.actions[].priority     → high/medium/low
  // plan.actions[].risk          → low/medium/high
  // plan.actions[].auto_applicable → 是否可自动执行
  renderPlanActions(plan.actions);
}

// 4. 执行 (dry_run 先预览, 再正式执行)
async function executePlan(planId, actionIds, dryRun = false) {
  const result = await apiPost(`/agent/plans/${planId}/execute`, {
    action_ids: actionIds,
    dry_run: dryRun,
  });

  if (result.dry_run) {
    showPreview(result);  // 预览模式
  } else {
    showSavings(result.total_savings_rmb);
  }
}
```

---

## 4. 关键数据类型定义 (TypeScript 参考)

```typescript
// 分页响应
interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

// 概览指标
interface OverviewResponse {
  total_cost_rmb: number;
  total_sessions: number;
  total_tokens: number;
  avg_tokens_per_rmb: number;
  cache_hit_rate: number;
}

// 每日趋势
interface DailyTrendItem {
  date: string;          // "YYYY-MM-DD"
  sessions: number;
  input_tokens: number;
  output_tokens: number;
  total_cost: number;
  api_cost: number;
  local_cost: number;
  model: string;
  optimization_savings: number;
  avg_tokens_per_session: number;
}

// 会话
interface SessionItem {
  session_id: string;
  project: string;
  model: string;
  started_at: string;    // ISO 8601
  ended_at: string | null;
  status: string;
  cwd: string;
  input_tokens: number;
  output_tokens: number;
  total_cost: number;
  api_cost: number;
  local_cost: number;
  duration_min: number;
  tool_calls: number;
  tokens_per_rmb: number;
}

// 预算
interface BudgetItem {
  id: number;
  name: string;
  project_name: string;
  monthly_limit_rmb: number;
  warning_pct: number;
  critical_pct: number;
  current_spend_rmb: number;
  spend_pct: number;
  status: 'ok' | 'warning' | 'critical';
  enabled: boolean;
  // ...
}

// 预测
interface ForecastResponse {
  method: string;
  forecast_days: number;
  predictions: ForecastPoint[];
}

interface ForecastPoint {
  day_offset: number;
  date: string;
  predicted_cost: number;
  ci_lower: number;
  ci_upper: number;
  method: string;
}

// Agent 状态
type AgentStatus = 'idle' | 'analyzing' | 'planning' |
                   'awaiting_approval' | 'executing' | 'verifying' | 'complete';

// 瓶颈
interface BottleneckItem {
  category: 'database' | 'cache' | 'code' | 'model' | 'token';
  severity: 'info' | 'warning' | 'critical';
  title: string;
  description: string;
  estimated_monthly_impact_rmb: number;
  evidence: string;
  suggestion: string;
}
```

---

## 5. 注意事项

### 5.1 日期参数

- 所有日期参数使用 ISO 格式: `YYYY-MM-DD`
- 不传日期参数时后端使用合理默认值 (通常为最近 7/30 天)
- 日期范围端点: `start_date` 和 `end_date` 均为可选

### 5.2 金额精度

- 所有金额字段类型为 `number` (float), 最多 6 位小数
- 前端显示时建议格式化为 `¥0.XXXX` 或使用 `toFixed(4)`

### 5.3 分页约定

- 默认 `limit=50`, 各端点有不同上限 (50/100/200/500)
- 使用 `limit` + `offset` 模式, 不是 page + pageSize
- 响应中的 `total` 字段表示符合条件的总记录数

### 5.4 稳定性承诺

- 🟢 **稳定端点** (36 个): 路径/方法/请求体/响应体/状态码均已冻结, 前端可安全对接
- 🟡 **实验端点** (37 个): 功能可用, 但契约可能在后续版本微调; 建议前端做好字段可选处理

### 5.5 认证迁移预备

当前大多数端点未强制认证, 但 v1.1+ 可能全面启用 JWT 认证。建议前端**所有请求都带 Authorization header**, 后续只需启用服务端校验即可平滑迁移。

---

## 6. API 参考速查

| 端点 | 方法 | 路径 | 认证 | 状态 |
|------|------|------|------|------|
| 概览 | GET | `/api/v1/overview` | 否 | 🟢 |
| 每日趋势 | GET | `/api/v1/trends/daily` | 否 | 🟢 |
| 会话列表 | GET | `/api/v1/sessions` | 否 | 🟢 |
| 会话详情 | GET | `/api/v1/sessions/{id}` | 否 | 🟢 |
| 项目列表 | GET | `/api/v1/projects` | 否 | 🟢 |
| 项目详情 | GET | `/api/v1/projects/{name}` | 否 | 🟢 |
| 预算列表 | GET | `/api/v1/budgets` | 否 | 🟢 |
| 创建预算 | POST | `/api/v1/budgets` | 否 | 🟢 |
| 预算详情 | GET | `/api/v1/budgets/{id}` | 否 | 🟢 |
| 删除预算 | DELETE | `/api/v1/budgets/{id}` | 否 | 🟢 |
| 预算开关 | PUT | `/api/v1/budgets/{id}/toggle` | 否 | 🟢 |
| 告警列表 | GET | `/api/v1/alerts` | 否 | 🟢 |
| 告警检查 | POST | `/api/v1/alerts/check` | 否 | 🟢 |
| 规则列表 | GET | `/api/v1/optimization/rules` | 否 | 🟢 |
| 规则模板 | GET | `/api/v1/optimization/rules/templates` | 否 | 🟢 |
| 创建规则 | POST | `/api/v1/optimization/rules` | 否 | 🟢 |
| 更新规则 | PUT | `/api/v1/optimization/rules/{id}` | 否 | 🟢 |
| 删除规则 | DELETE | `/api/v1/optimization/rules/{id}` | 否 | 🟢 |
| 规则开关 | PUT | `/api/v1/optimization/rules/{id}/toggle` | 否 | 🟢 |
| 规则测试 | POST | `/api/v1/optimization/rules/test` | 否 | 🟢 |
| 优化日志 | GET | `/api/v1/optimization/log` | 否 | 🟢 |
| 模型列表 | GET | `/api/v1/models` | 否 | 🟢 |
| 模型分布 | GET | `/api/v1/models/distribution` | 否 | 🟢 |
| 配置 | GET | `/api/v1/config` | 否 | 🟢 |
| 归因分析 | GET | `/api/v1/attribution` | 否 | 🟢 |
| 环比分析 | GET | `/api/v1/period-comparison` | 否 | 🟢 |
| 成本预测 | GET | `/api/v1/forecast` | 否 | 🟢 |
| 预测回测 | GET | `/api/v1/forecast/backtest` | 否 | 🟢 |
| 异常检测 | GET | `/api/v1/anomalies` | 否 | 🟢 |
| 异常汇总 | GET | `/api/v1/anomalies/summary` | 否 | 🟢 |
| 全局配置 | GET | `/api/v1/settings` | 否 | 🟢 |
| 配置历史 | GET | `/api/v1/settings/history` | 否 | 🟢 |
| 热重载 | POST | `/api/v1/settings/reload` | 否 | 🟢 |
| 保存版本 | POST | `/api/v1/settings/save-version` | 否 | 🟢 |
| 回滚 | POST | `/api/v1/settings/rollback/{id}` | 否 | 🟢 |
| 配置段 | GET | `/api/v1/settings/{section}` | 否 | 🟢 |
| 注册 | POST | `/api/v1/auth/register` | 否 | 🟡 |
| 登录 | POST | `/api/v1/auth/login` | 否 | 🟡 |
| 刷新令牌 | POST | `/api/v1/auth/refresh` | 否 | 🟡 |
| 用户信息 | GET | `/api/v1/auth/me` | 是 | 🟡 |
| 切换组织 | POST | `/api/v1/auth/switch-org` | 是 | 🟡 |
| 我的组织 | GET | `/api/v1/auth/my-organizations` | 是 | 🟡 |
| 组织 CRUD | */5 | `/api/v1/organizations*` | 是 | 🟡 |
| 成员管理 | */5 | `/api/v1/organizations/{id}/members*` | 是 | 🟡 |
| 邀请管理 | */5 | `/api/v1/organizations/{id}/invitations*` + `/invitations/*` | 是 | 🟡 |
| 组织项目 | */5 | `/api/v1/organizations/{id}/projects*` | 是 | 🟡 |
| RCA 触发 | POST | `/api/v1/root-cause/trigger` | 否 | 🟡 |
| RCA 历史 | GET | `/api/v1/root-cause/history` | 否 | 🟡 |
| RCA 详情 | GET | `/api/v1/root-cause/{id}` | 否 | 🟡 |
| RCA 反馈 | POST | `/api/v1/root-cause/{id}/feedback` | 否 | 🟡 |
| Agent 分析 | POST | `/api/v1/agent/analyze` | 否 | 🟡 |
| Agent 状态 | GET | `/api/v1/agent/status` | 否 | 🟡 |
| Agent 计划 | */3 | `/api/v1/agent/plans*` | 否 | 🟡 |
| Agent 执行 | POST | `/api/v1/agent/plans/{id}/execute` | 否 | 🟡 |
| Agent 历史 | GET | `/api/v1/agent/history` | 否 | 🟡 |
| Agent 统计 | GET | `/api/v1/agent/stats` | 否 | 🟡 |

---

> *本文档与 `API-Freeze-契约文档.md` 同步维护。契约变更时两文档需同时更新。*
