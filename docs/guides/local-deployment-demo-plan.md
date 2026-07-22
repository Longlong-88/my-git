# AI Cost Control Expert — 本地部署演示计划

> Google 工程标准 · SRE 最佳实践 · 2026-06-17

---

## 目录

1. [部署前清单](#1-部署前清单)
2. [构建阶段](#2-构建阶段)
3. [部署阶段](#3-部署阶段)
4. [验证阶段](#4-验证阶段)
5. [演示场景](#5-演示场景)
6. [回滚方案](#6-回滚方案)
7. [监控与告警](#7-监控与告警)
8. [故障排除](#8-故障排除)

---

## 1. 部署前清单

### 1.1 环境检查（Pre-flight Check）

| 检查项 | 命令 | 预期结果 |
|--------|------|----------|
| Docker 版本 ≥ 24.0 | `docker --version` | Docker version 24+ |
| Docker Compose ≥ 2.20 | `docker compose version` | v2.20+ |
| 可用磁盘空间 | `df -h .` | ≥ 5 GB free |
| 可用内存 | `free -m` / `wmic OS get FreePhysicalMemory` | ≥ 4 GB |
| 端口 80 可用 | `netstat -an \| grep :80` | 未占用 |
| 端口 8000 可用 | `netstat -an \| grep :8000` | 未占用 |
| 端口 6379 可用 | `netstat -an \| grep :6379` | 未占用 |

### 1.2 安全审查（Security Review）

```bash
# 1. 确认 .env 文件存在且已配置
test -f .env && echo "✅ .env exists" || echo "❌ MISSING: cp .env.example .env"

# 2. 确认 .env 不在 Git 追踪中
git check-ignore .env && echo "✅ .env is gitignored" || echo "⚠️ .env may be tracked"

# 3. 确认没有硬编码的密钥
grep -r "sk-" src/ --include="*.py" && echo "❌ FOUND HARDCODED KEY" || echo "✅ No hardcoded keys"

# 4. 确认 PEM 密钥目录安全
test -d config/auth && echo "⚠️ config/auth/ exists — ensure it's in .gitignore" || echo "✅ No leaked keys"

# 5. 确认 Docker 运行在非 root 用户
docker run --rm cost-control-backend:demo whoami
# 预期输出: appuser (非 root)
```

### 1.3 依赖完整性检查

```bash
# 验证 pyproject.toml 依赖声明完整
python -c "
import tomllib
cfg = tomllib.load(open('pyproject.toml', 'rb'))
deps = cfg['project']['dependencies']
print(f'Production dependencies: {len(deps)}')
dev_deps = cfg['project']['optional-dependencies']['dev']
print(f'Dev dependencies: {len(dev_deps)}')
"

# 验证前端依赖
cd frontend && npm ls --depth=0 2>&1 | head -5 && cd ..
```

---

## 2. 构建阶段

### 2.1 Hermetic Build（封闭构建）

Google 标准要求构建必须是封闭的（可重现、无外部网络依赖变化影响）。本项目使用 Docker Multi-Stage Build 实现。

```bash
# 步骤 1: 清理旧的构建缓存（确保干净构建）
docker builder prune -f

# 步骤 2: 构建后端镜像（Builder → Runtime 两阶段）
docker build -t cost-control-backend:demo \
  --build-arg BUILDKIT_INLINE_CACHE=1 \
  -f Dockerfile .

# 步骤 3: 构建前端镜像（Node.js → Nginx 两阶段）
docker build -t cost-control-frontend:demo \
  --build-arg BUILDKIT_INLINE_CACHE=1 \
  -f frontend/Dockerfile .

# 步骤 4: 验证镜像
docker images | grep cost-control
# 预期:
#   cost-control-backend:demo   ~400 MB
#   cost-control-frontend:demo  ~50 MB
```

### 2.2 镜像安全扫描

```bash
# 扫描后端镜像的已知 CVE
docker scout quickview cost-control-backend:demo

# 扫描前端镜像
docker scout quickview cost-control-frontend:demo

# 检查镜像层级（确保没有 secrets 泄露）
docker history cost-control-backend:demo --no-trunc | grep -i "key\|secret\|password" && echo "⚠️ WARNING" || echo "✅ Clean"
```

### 2.3 构建验证

```bash
# 验证后端镜像包含所有必需文件
docker run --rm cost-control-backend:demo ls -la /app/scripts/seed_demo_data.py
# 预期: -rwxr-xr-x ... seed_demo_data.py

# 验证后端镜像可以正常启动
docker run --rm cost-control-backend:demo python -c "
from src.core.database import Database
from src.analysis.settings_loader import load_settings
print('✅ Core modules importable')
"

# 验证前端镜像有构建产物
docker run --rm cost-control-frontend:demo ls /usr/share/nginx/html/index.html
# 预期: /usr/share/nginx/html/index.html
```

---

## 3. 部署阶段

### 3.1 部署架构图

```
                    ┌──────────────────────┐
                    │   Docker Host         │
                    │                       │
  :80 ──────────────┤  ┌─────────────────┐  │
                    │  │  Frontend (Nginx)│  │
                    │  │  React SPA       │  │
                    │  │  :80              │  │
                    │  └────────┬────────┘  │
                    │           │ proxy     │
  :8000 ────────────┤  ┌────────▼────────┐  │
                    │  │  Backend (FastAPI)│  │
                    │  │  Uvicorn :8000    │  │
                    │  └────────┬────────┘  │
                    │           │ cache     │
                    │  ┌────────▼────────┐  │
                    │  │  Redis (Cache)   │  │
                    │  │  :6379            │  │
                    │  └─────────────────┘  │
                    └──────────────────────┘
```

### 3.2 一键启动（演示环境）

```bash
# 进入项目根目录
cd AI-Cost-Control-Expert

# 方法 1: Demo Compose（推荐，含自动种子数据）
docker compose -f docker-compose.demo.yml up -d

# 方法 2: 生产 Compose（需要先配置 .env 中的外部 API Key）
docker compose up -d
```

### 3.3 分步启动（调试模式）

```bash
# 步骤 1: 启动 Redis
docker compose -f docker-compose.demo.yml up -d redis
sleep 5

# 步骤 2: 等待 Redis 健康
until docker compose -f docker-compose.demo.yml exec redis redis-cli ping | grep -q PONG; do
  echo "Waiting for Redis..."
  sleep 2
done
echo "Redis ready"

# 步骤 3: 启动后端
docker compose -f docker-compose.demo.yml up -d backend
sleep 20  # 等待数据库初始化 + 种子数据写入

# 步骤 4: 启动前端
docker compose -f docker-compose.demo.yml up -d frontend
sleep 5

# 步骤 5: 查看服务状态
docker compose -f docker-compose.demo.yml ps
```

### 3.4 环境变量覆盖

```bash
# 使用自定义端口启动
HTTP_PORT=8080 API_PORT=9000 docker compose -f docker-compose.demo.yml up -d

# 使用 PostgreSQL 代替 SQLite
DATABASE_URL="postgresql://user:pass@host:5432/costdb" \
  docker compose -f docker-compose.demo.yml up -d backend

# 启用外部 LLM API
DEEPSEEK_API_KEY="sk-your-key" \
  docker compose -f docker-compose.demo.yml up -d
```

---

## 4. 验证阶段

### 4.1 烟雾测试（Smoke Test）

这是 Google SRE 定义的"最小可行验证集"，每个部署后必须通过。

```bash
SMOKE_BASE="http://localhost:8000"
FRONTEND_BASE="http://localhost"

# ── Level 1: 关键路径健康检查 ──────────────────────────────
echo "=== L1: 健康检查 ==="
curl -sf "${SMOKE_BASE}/health" && echo "✅" || { echo "❌ CRITICAL"; exit 1; }

echo "=== L1: 前端可达 ==="
curl -sf "${FRONTEND_BASE}/" -o /dev/null && echo "✅" || echo "❌ CRITICAL"

echo "=== L1: API 文档可达 ==="
curl -sf "${SMOKE_BASE}/docs" -o /dev/null && echo "✅" || echo "❌ WARNING"

echo "=== L1: Prometheus 指标 ==="
curl -sf "${SMOKE_BASE}/metrics" | grep -q "cost_control" && echo "✅" || echo "❌ WARNING"

# ── Level 2: 业务功能验证 ──────────────────────────────────
echo "=== L2: 版本端点 ==="
curl -sf "${SMOKE_BASE}/api/v1/version" | python -c "import json,sys; print(json.load(sys.stdin)['api_version'])" && echo "✅"

echo "=== L2: 配置端点（脱敏验证） ==="
curl -sf "${SMOKE_BASE}/api/v1/config" | python -c "
import json,sys; c=json.load(sys.stdin)
assert c['logging']['level'] != '', 'Empty log level'
assert '***' in str(c), 'Config should contain redacted values'
print('✅ config redacted')
"

echo "=== L2: 预算数据（种子数据验证） ==="
curl -sf "${SMOKE_BASE}/api/v1/budgets/overview" | python -c "
import json,sys; budgets=json.load(sys.stdin)
assert len(budgets) >= 2, f'Expected ≥2 budgets, got {len(budgets)}'
print(f'✅ {len(budgets)} budgets seeded')
"

echo "=== L2: 模型数据（种子数据验证） ==="
curl -sf "${SMOKE_BASE}/api/v1/models" | python -c "
import json,sys; models=json.load(sys.stdin)
assert len(models) >= 3, f'Expected ≥3 models, got {len(models)}'
print(f'✅ {len(models)} models: {models}')
"

echo "=== L2: 成本预测 ==="
curl -sf "${SMOKE_BASE}/api/v1/forecast?days=7" | python -c "
import json,sys; f=json.load(sys.stdin)
assert f['method'] == 'ensemble', 'Expected ensemble forecast'
assert len(f['predictions']) == 7, 'Expected 7-day forecast'
print('✅ Forecast working')
"

# ── Level 3: 认证流程验证 ──────────────────────────────────
echo "=== L3: 用户注册 ==="
curl -s -X POST "${SMOKE_BASE}/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","email":"test@demo.local","password":"Test123!@#","password_confirm":"Test123!@#"}' \
  | python -c "import json,sys; r=json.load(sys.stdin); assert 'id' in r; print(f'✅ User {r[\"id\"]} created')"

echo "=== L3: 用户登录 ==="
LOGIN_RESP=$(curl -s -X POST "${SMOKE_BASE}/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"test@demo.local","password":"Test123!@#"}')
echo "$LOGIN_RESP" | python -c "import json,sys; r=json.load(sys.stdin); assert 'access_token' in r; print('✅ JWT access token issued')"
ACCESS_TOKEN=$(echo "$LOGIN_RESP" | python -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

echo "=== L3: 认证后访问 Overview ==="
curl -s "${SMOKE_BASE}/api/v1/overview" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  | python -c "import json,sys; r=json.load(sys.stdin); print(f'✅ Auth overview: {r}')"

# ── L4: 前端 SPA 路由验证 ──────────────────────────────────
echo "=== L4: 前端 SPA 路由 ==="
curl -sf "${FRONTEND_BASE}/" | grep -q "root" && echo "✅ index.html serves" || echo "❌"
curl -sf "${FRONTEND_BASE}/dashboard" | grep -q "root" && echo "✅ SPA fallback works" || echo "❌"
```

### 4.2 集成测试运行

```bash
# 在容器内运行后端测试（仅适用于挂载了 tests/ 的开发容器）
docker compose -f docker-compose.demo.yml exec backend \
  python -m pytest /app/tests/ -x -q --tb=short 2>/dev/null || echo "Tests not available in container (expected)"

# 本地运行全量测试
cd AI-Cost-Control-Expert
python -m pytest tests/ -x -q --tb=short
# 预期: 1310 passed
```

### 4.3 性能基准（Performance Baseline）

```bash
# API 延迟基准
echo "=== 延迟基准 ==="
for endpoint in "/health" "/api/v1/version" "/api/v1/overview" "/api/v1/models"; do
  echo -n "$endpoint: "
  curl -s -o /dev/null -w "%{time_total}s (HTTP %{http_code})" "${SMOKE_BASE}${endpoint}"
  echo ""
done

# 预期:
# /health:             < 0.01s
# /api/v1/version:     < 0.05s
# /api/v1/overview:    < 0.10s
# /api/v1/models:      < 0.05s
```

### 4.4 Docker 健康检查验证

```bash
# 检查所有容器的健康状态
docker compose -f docker-compose.demo.yml ps --format "table {{.Name}}\t{{.Status}}"

# 预期: 所有容器 Status 包含 "(healthy)"
```

---

## 5. 演示场景

### 5.1 场景 1: "第一天使用"（0→1 体验）

**故事线**: 新用户首次部署，从零开始看到成本数据。

```
操作流程:
1. docker compose -f docker-compose.demo.yml up -d
   → 系统自动启动 + 播种 14 天演示数据

2. 打开浏览器:
   → http://localhost        (前端 SPA)
   → http://localhost:8000/docs  (API Swagger)

3. 演示重点:
   ├─ Dashboard 仪表盘 — 总成本、模型分布、趋势图
   ├─ Budgets 页面     — 预算消费进度条 (¥0.54/¥100)
   ├─ Models 分布      — 3 个模型的 Token 消耗占比
   ├─ Forecast 预测    — 未来 7 天成本预测曲线
   └─ API Docs         — 106 个端点自动文档
```

### 5.2 场景 2: "成本失控告警"

**故事线**: 模拟预算超支，展示告警功能。

```
操作流程:
1. 通过 API 创建超低预算:
   curl -X POST http://localhost:8000/api/v1/budgets \
     -H "Content-Type: application/json" \
     -H "Authorization: Bearer $TOKEN" \
     -d '{"name":"超低预算","monthly_limit_rmb":0.10,"warning_pct":50,"critical_pct":100}'

2. 运行分析引擎:
   docker compose -f docker-compose.demo.yml exec backend \
     python -m src.analysis.rule_engine

3. 查看告警:
   curl http://localhost:8000/api/v1/alerts/check \
     -H "Authorization: Bearer $TOKEN"

演示重点:
  ├─ 预算阈值设置
  ├─ 自动告警触发（控制台）
  ├─ 告警级别: OK → WARNING → CRITICAL
  └─ 消耗百分比可视化
```

### 5.3 场景 3: "多维度成本归因"

**故事线**: 展示如何按项目/模型/时间维度分析成本。

```
操作流程:
1. 打开成本归因页面:
   curl http://localhost:8000/api/v1/attribution?dimension=project

2. 切换到不同维度:
   - dimension=model      → 按模型拆分
   - dimension=project    → 按项目拆分
   - dimension=daily      → 按天拆分

3. 环比分析:
   curl http://localhost:8000/api/v1/period-comparison?period=week

演示重点:
  ├─ 6 维度成本归因 (project/model/session/tool/day/user)
  ├─ 周/月环比分析
  ├─ 成本异常点检测
  └─ 省钱建议
```

### 5.4 场景 4: "优化建议自动执行"

**故事线**: 展示 AI 驱动的成本优化。

```
操作流程:
1. 查看优化建议:
   curl http://localhost:8000/api/v1/optimization/auto-apply-candidates

2. 查看优化规则:
   curl http://localhost:8000/api/v1/optimization/rules

3. 测试自定义规则:
   curl -X POST http://localhost:8000/api/v1/optimization/rules/test \
     -H "Content-Type: application/json" \
     -d '{"sql":"SELECT * FROM token_usage WHERE total_tokens > 100000"}'

演示重点:
  ├─ 8 条内置规则 + 自定义规则
  ├─ SQL 规则测试器
  ├─ 自动执行历史
  └─ 节省金额汇总
```

### 5.5 场景 5: "PDF 报告导出"

**故事线**: 展示专业级成本报告生成。

```bash
docker compose -f docker-compose.demo.yml exec backend \
  python -m src.report.report_generator --format pdf --output /app/reports/demo-report.pdf

# 报告包含: 成本摘要、趋势图、模型分布、预算状态、优化建议
```

---

## 6. 回滚方案

### 6.1 快速回滚命令

```bash
# 如果部署失败，回退到上一版本
# 方法 1: 使用 Git 回退到上一个已知良好的提交
git log --oneline -5          # 查看最近提交
git checkout <last-good-commit>  # 回退代码

# 方法 2: 使用 Docker 镜像版本
docker tag cost-control-backend:last-good cost-control-backend:demo
docker tag cost-control-frontend:last-good cost-control-frontend:demo

# 重启服务
docker compose -f docker-compose.demo.yml down
docker compose -f docker-compose.demo.yml up -d
```

### 6.2 数据回滚

```bash
# SQLite 数据库备份恢复
cp data/cost_control.db data/cost_control.db.backup-$(date +%Y%m%d-%H%M%S)
# ... 部署失败后恢复:
cp data/cost_control.db.backup-<timestamp> data/cost_control.db
```

### 6.3 回滚验证

```bash
# 回滚后运行烟雾测试套件
bash scripts/smoke-test.sh
# 全部通过 = 回滚成功
```

---

## 7. 监控与告警

### 7.1 关键 SLO（Service Level Objectives）

| SLO | 阈值 | 测量方式 |
|-----|------|----------|
| API 可用性 | 99.9% | Prometheus `up` 指标 |
| API 延迟 (p99) | < 500ms | Prometheus histogram |
| 错误率 | < 1% | 5xx 计数器 / 总请求数 |
| 数据库连接 | < 80% 池使用率 | DB pool gauge |

### 7.2 Prometheus 指标面板

```bash
# 访问 Prometheus 指标
curl http://localhost:8000/metrics | grep "cost_control_"

# 关键指标:
# cost_control_http_requests_total            — 请求计数
# cost_control_http_request_duration_seconds   — 请求延迟
# cost_control_http_requests_inprogress        — 并发请求数
# cost_control_sessions_total                  — 会话数
# cost_control_cost_rmb_total                 — 累计消费
# cost_control_budget_alerts_total            — 告警计数
# cost_control_active_users                    — 活跃用户数
```

### 7.3 Docker 容器监控

```bash
# 实时资源监控
docker stats cost-control-demo-backend cost-control-demo-frontend cost-control-demo-redis

# 日志监控
docker compose -f docker-compose.demo.yml logs -f --tail=100 backend

# 磁盘使用
docker system df -v | grep cost-control
```

### 7.4 告警规则推荐

```yaml
# Prometheus 告警规则示例
groups:
  - name: cost_control
    rules:
      - alert: HighErrorRate
        expr: rate(cost_control_http_requests_total{status=~"5.."}[5m]) > 0.01
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "5xx 错误率超过 1%"

      - alert: BudgetExceeded
        expr: cost_control_budget_alerts_total{level="critical"} > 0
        labels:
          severity: critical
        annotations:
          summary: "预算已超出临界阈值"

      - alert: SlowAPI
        expr: histogram_quantile(0.99, rate(cost_control_http_request_duration_seconds_bucket[5m])) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "API p99 延迟 > 500ms"
```

---

## 8. 故障排除

### 8.1 常见问题速查

| 症状 | 可能原因 | 解决方案 |
|------|---------|----------|
| 容器反复重启 | .dockerignore 排除了必需文件 | 检查 `docker logs`；确保 seed_demo_data.py 未被排除 |
| `/health` 200 但 API 500 | prometheus_fastapi_instrumentator 兼容性 | 已修复 (monkeypatch in prometheus.py) |
| 前端返回 502 | 后端未就绪 | 等待后端 healthy 后重试；检查 `upstream` 配置 |
| 种子数据未生成 | SEED_DEMO_DATA 未设置 | 检查 docker-compose.demo.yml 环境变量 |
| Redis 连接失败 | Redis 未 Healthy | 检查 Redis 日志；等待健康检查通过 |
| 端口冲突 | 其他进程占用 | 使用 `HTTP_PORT=8080 API_PORT=9000` 覆盖 |
| 镜像构建失败 (npm) | 淘宝镜像不可用 | 编辑 Dockerfile 移除 `--registry` 参数 |

### 8.2 诊断命令

```bash
# 完整诊断脚本
cat << 'DIAG' > /tmp/diagnose.sh
#!/bin/bash
echo "=== Docker Info ==="
docker info --format "{{.ServerVersion}} on {{.OSType}}"
echo ""
echo "=== Containers ==="
docker compose -f docker-compose.demo.yml ps
echo ""
echo "=== Container Logs (last 20 lines) ==="
docker compose -f docker-compose.demo.yml logs --tail=20 backend
echo ""
echo "=== Health Check ==="
curl -s http://localhost:8000/health | python -m json.tool
echo ""
echo "=== Disk Usage ==="
docker system df
DIAG
bash /tmp/diagnose.sh
```

### 8.3 完全重置

```bash
# 遇到无法解决的问题时，完全重置环境
docker compose -f docker-compose.demo.yml down -v  # 删除容器 + volumes
docker system prune -f                              # 清理悬空资源
rm -f data/cost_control.db data/cost_control.db-*   # 删除本地数据库
docker build -t cost-control-backend:demo -f Dockerfile .  # 重新构建
docker compose -f docker-compose.demo.yml up -d     # 重新启动
```

---

## 附录 A: 部署检查清单（One-Pager）

部署前请逐项确认：

- [ ] Docker ≥ 24.0 已安装
- [ ] 端口 80、8000、6379 可用
- [ ] `.env` 文件已创建（`cp .env.example .env`）
- [ ] `DEEPSEEK_API_KEY` 已配置（可选）
- [ ] 磁盘空间 ≥ 5 GB
- [ ] 镜像构建成功（`docker build` 无错误）
- [ ] 烟雾测试 L1-L4 全部通过
- [ ] 健康检查全部 `(healthy)`
- [ ] 浏览器可访问 `http://localhost` 和 `http://localhost:8000/docs`
- [ ] 回滚方案已准备（备份数据库）

---

## 附录 B: 快速启动卡（Quick Reference Card）

```bash
# 启动演示环境
docker compose -f docker-compose.demo.yml up -d

# 查看服务状态
docker compose -f docker-compose.demo.yml ps

# 查看后端日志
docker compose -f docker-compose.demo.yml logs -f backend

# 运行烟雾测试
for ep in /health /api/v1/version /api/v1/config /api/v1/budgets/overview /api/v1/models /metrics; do
  printf "%-35s " "$ep"
  curl -s -o /dev/null -w "%{http_code} (%{time_total}s)" "http://localhost:8000$ep"
  echo ""
done

# 停止并清理
docker compose -f docker-compose.demo.yml down -v
```

---

> **文档版本**: v1.0 · **最后更新**: 2026-06-17 · **基于**: Google SRE Book · Google Engineering Practices
