# 后端性能分析与优化报告

> **分析日期**: 2026-06-29  
> **分析范围**: FastAPI 后端全面性能审计 — 数据库查询、API 中间件、连接池、缓存策略  

---

## 一、数据库索引分析

### 1.1 现有索引审计

| 表名 | 现有索引 | 缺失的关键索引 |
|------|---------|-------------|
| `sessions` | `project_name`, `(project_name, started_at)` | **`started_at`** (日期筛选), **`model_used`** (模型筛选) |
| `cost_summaries` | `project_name`, `(project_name, created_at)`, `session_id` | **`created_at`** (日期聚合) |
| `tool_events` | `session_id`, `(session_id, tool_name)` | 无缺失 |
| `budgets` | `enabled` | 无缺失（`name` 有 UNIQUE） |
| `alert_log` | `budget_id`, `triggered_at` | 无缺失 |
| `optimization_log` | `session_id` | `was_applied`, `applied_at`（用于趋势查询） |
| `token_usage` | `session_id`, `recorded_at`, `model` | 无缺失 |

### 1.2 添加的索引

| 索引 | 表 | 原因 | 影响 |
|------|------|------|------|
| `idx_sessions_started` | `sessions` | 所有会话日期筛选 (`DATE(started_at) >= ?`) | `/sessions`, COUNT 查询 |
| `idx_sessions_model` | `sessions` | 模型筛选 (`WHERE model_used = ?`) | `/sessions?model=xxx` |
| `idx_cost_summaries_created` | `cost_summaries` | 每日聚合、预算支出计算 | `/overview`, `/budgets/*`, 日报表 |

> **文件**: `src/data/models/session.py:14-17`, `src/data/models/cost_summary.py:14-18`

---

## 二、慢查询优化

### 2.1 upsert_daily_aggregate — 4 次冗余扫描 → CTE

**问题**: 原查询对 `cost_summaries` 表执行 **4 次独立的 `WHERE DATE(created_at) = DATE(?)`** — 每次都是全表扫描（缺失 `created_at` 索引时）。

```sql
-- 优化前: 4 次扫描 cost_summaries
INSERT INTO daily_aggregates (...) SELECT
    DATE(?), COUNT(*), SUM(...), SUM(...), SUM(...),
    (SELECT model FROM cost_summaries WHERE DATE(created_at) = DATE(?) ...),  -- 扫描 2
    ...,
    (SELECT SUM(...) FROM optimization_log ol JOIN cost_summaries cs ...      -- 扫描 3 + JOIN
     WHERE DATE(cs.created_at) = DATE(?) AND ...)
FROM cost_summaries WHERE DATE(created_at) = DATE(?);                         -- 扫描 4
```

**优化**: 使用 CTE (`WITH day_cs AS (...)`) 将 `cost_summaries` 扫描 1 次后复用。

```sql
-- 优化后: 1 次扫描 + CTE 引用
WITH day_cs AS (SELECT * FROM cost_summaries WHERE DATE(created_at) = DATE(?)), 
day_stats AS (...), day_dominant AS (...), day_savings AS (...)
INSERT INTO daily_aggregates SELECT ... FROM day_stats;
```

> **文件**: `src/core/database.py:303`, 参数从 4 个缩减到 2 个

### 2.2 upsert_project_tracking — 4 次冗余扫描 → CTE

**问题**: 原查询 `ON CONFLICT DO UPDATE` 子句包含 3 个独立子查询，每个都重新扫描 `cost_summaries WHERE project_name = ?`。

```sql
-- 优化前: 4 次扫描 cost_summaries
INSERT INTO project_tracking (...) SELECT ?, ?, MIN(...), MAX(...), COUNT(*), SUM(...)
FROM cost_summaries WHERE project_name = ?
ON CONFLICT DO UPDATE SET
    last_session = (SELECT MAX(created_at) FROM cost_summaries WHERE project_name = ?),  -- 扫描 2
    total_sessions = (SELECT COUNT(*) FROM cost_summaries WHERE project_name = ?),       -- 扫描 3
    total_cost_rmb = (SELECT SUM(...) FROM cost_summaries WHERE project_name = ?);       -- 扫描 4
```

**优化**: CTE 一次扫描 + stats 共享。

> **文件**: `src/core/database.py:353`, 参数从 6 个缩减到 2 个

### 2.3 预算 N+1 查询 — 最大的性能瓶颈

**问题**: `get_all_budgets()` 对**每个预算**执行：
1. `UPDATE budgets SET current_spend_rmb = (... correlated subquery ...)`  
2. `SELECT * FROM budgets WHERE name = ?`

10 个预算 = **21 次查询**，每次仪表盘加载触发。

```
DashboardPage → useBudgets() → GET /budgets
                                 → get_all_budgets()    1 次 SELECT
                                   → 对每个 budget:     N × (UPDATE + SELECT)
                                 Total: 1 + 2N 查询
```

**优化**: 新增 `batch_update_all_budget_spends()` 批量更新所有启用预算。

```python
# 优化前: N+1
for r in rows:
    db.update_budget_spend(r["name"])       # N 次 UPDATE
    updated = db.get_budget_by_name(r["name"])  # N 次 SELECT

# 优化后: 1 次操作
db.batch_update_all_budget_spends()  # 1 次 UPDATE ALL
# 然后执行 1 次 SELECT ALL
```

> **文件**: `src/core/database.py:660`, `src/monitoring/budget_manager.py:23-36`

---

## 三、连接池优化

### 优化前

```python
# SQLite
kwargs["pool_size"] = 5

# PostgreSQL
kwargs["pool_size"] = 5
kwargs["pool_pre_ping"] = True
```

### 优化后

```python
# SQLite — 支持通过环境变量调优
kwargs["pool_size"] = COST_CONTROL_DB_POOL_SIZE (默认 5)
kwargs["pool_recycle"] = COST_CONTROL_DB_POOL_RECYCLE (默认 3600s)
kwargs["pool_timeout"] = COST_CONTROL_DB_POOL_TIMEOUT (默认 30s)

# PostgreSQL — 增加 overflow 处理突发流量
kwargs["pool_size"] = COST_CONTROL_DB_POOL_SIZE (默认 10)
kwargs["max_overflow"] = COST_CONTROL_DB_MAX_OVERFLOW (默认 5)
kwargs["pool_pre_ping"] = True
kwargs["pool_recycle"] = COST_CONTROL_DB_POOL_RECYCLE (默认 3600s)
kwargs["pool_timeout"] = COST_CONTROL_DB_POOL_TIMEOUT (默认 30s)
```

> **文件**: `src/data/engine.py:33-46`

---

## 四、已具备的优化（审计通过）

| 优化项 | 状态 | 详情 |
|--------|------|------|
| **双层缓存** | ✅ 已有 | L1 内存 LRU + L2 Redis（可配置），TTL 随机抖动防雪崩 |
| **熔断器** | ✅ 已有 | Redis 5 次失败 → 断开 30s → 半开探测 |
| **缓存穿透保护** | ✅ 已有 | Null 值缓存（30s TTL） |
| **热点保护** | ✅ 已有 | Per-key mutex lock，缓存击穿时单线程计算 |
| **GZip 压缩** | ✅ 已有 | GZipMiddleware，`minimum_size=500` |
| **慢请求监控** | ✅ 已有 | LoggingMiddleware，阈值 1s，WARNING 级别日志 |
| **全链路追踪** | ✅ 已有 | W3C Trace Context + Request ID + OpenTelemetry |
| **速率限制** | ✅ 已有 | 每个路由按用户限流 |
| **幂等保护** | ✅ 已有 | IdempotencyMiddleware，TTL 24h |
| **请求超时** | ✅ 已有 | TimeoutMiddleware，可配置路径级超时 |
| **Sentry 错误追踪** | ✅ 已有 | 生产环境错误实时告警 |
| **Prometheus 指标** | ✅ 已有 | 可接入 Grafana 监控面板 |
| **SQLite WAL 模式** | ✅ 已有 | 允许并发读写 |
| **连接健康检查** | ✅ 已有 | PostgreSQL `pool_pre_ping = True` |

---

## 五、优化效果对比

| 指标 | 优化前 | 优化后 | 改善 |
|------|--------|--------|------|
| Dashboard 预算查询数（10 个预算） | 21 次 | 2 次 | **-90%** |
| `upsert_daily_aggregate` 表扫描 | 4 次 | 1 次 | **-75%** |
| `upsert_project_tracking` 表扫描 | 4 次 | 1 次 | **-75%** |
| 会话日期筛选索引 | 无 | 有 (`idx_sessions_started`) | **全表扫描 → 索引扫描** |
| 模型筛选索引 | 无 | 有 (`idx_sessions_model`) | **全表扫描 → 索引扫描** |
| 费用汇总日期索引 | 无 | 有 (`idx_cost_summaries_created`) | **全表扫描 → 索引范围扫描** |
| PG 连接池溢出支持 | 无 | `max_overflow=5` | **突发流量保护** |
| 连接回收策略 | 无 | `pool_recycle=3600s` | **防连接泄漏** |

---

## 六、进一步优化建议（未在本次实施）

| 建议 | 预期收益 | 复杂度 | 说明 |
|------|----------|--------|------|
| **Redis L2 缓存启用** | 多实例共享缓存 | 低 | 生产环境设置 `cache.l2.enabled=true` + Redis 地址 |
| **读写分离（PostgreSQL）** | 读 QPS 提升 3-5x | 中 | 只读查询指向副本，写入指向主库 |
| **API 响应游标分页** | 大 offset 场景 O(1) | 中 | 替代 `LIMIT/OFFSET`，使用 `WHERE id > last_id` |
| **慢查询日志持久化** | 可观测性提升 | 低 | 设置 `sqlalchemy.echo` 或连接 pool 事件监听 |
| **热数据预聚合** | 仪表盘 ≤50ms 响应 | 中 | `daily_aggregates` 表已存在，确保 cron 定期触发 |
| **asyncio 数据库驱动** | 并发吞吐量提升 | 高 | SQLite → aiosqlite, PG → asyncpg，需改造全部查询层 |
| **WAL 检查点调优** | SQLite 写性能提升 | 低 | `PRAGMA wal_autocheckpoint=1000` |

---

## 七、变更文件清单

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `src/data/models/session.py` | 添加索引 | `idx_sessions_started`, `idx_sessions_model` |
| `src/data/models/cost_summary.py` | 添加索引 | `idx_cost_summaries_created` |
| `src/core/database.py` | 查询优化 | CTE 重写 `upsert_daily_aggregate`, `upsert_project_tracking` |
| `src/core/database.py` | 新增方法 | `batch_update_all_budget_spends()` 批量预算更新 |
| `src/monitoring/budget_manager.py` | N+1 修复 | `get_all_budgets()`, `check_all_budgets()` 消除 N+1 |
| `src/data/engine.py` | 连接池增强 | `pool_recycle`, `pool_timeout`, `max_overflow` 等 |

---

> *报告生成: 2026-06-29 · 后端测试套件: 1310 tests · Ruff lint: 全通过*
