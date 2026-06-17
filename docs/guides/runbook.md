# AI Cost Control Expert — 运维手册 (Runbook)

## 服务架构

```
Nginx (:80/:443) → API (:8000) + Dashboard (:8501) + Frontend SPA
                 → PostgreSQL / SQLite
                 → Redis (可选)
                 → Prometheus + Grafana (可选)
```

---

## 启动与停止

### 开发环境

```bash
python app.py --api          # 终端1: API (localhost:8000)
cd frontend && npm run dev   # 终端2: 前端 (localhost:5173)
```

### Docker 部署

```bash
docker compose up -d                  # 基础: nginx + api + dashboard
docker compose --profile full up -d   # 完整: +redis +analyzer
docker compose --profile monitoring up -d  # 监控: +prometheus +grafana
docker compose --profile production up -d  # 生产: 含 certbot (Let's Encrypt)

docker compose down                   # 停止所有服务
docker compose down -v                # 停止并清理数据卷（危险）
```

---

## 监控与健康检查

| 端点 | 说明 |
|------|------|
| `/health` | Nginx 健康检查 → API |
| `/api/v1/overview` | 业务概览 (Dashboards KPI) |
| `/api/v1/monitoring/status` | 监控系统状态 (Sentry, Redis, Prometheus) |
| `/metrics` | Prometheus 指标 (内网IP限制) |

```bash
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/overview
```

### Grafana 仪表盘

- `http://localhost:3000` (admin/admin)
- 3 个预配仪表盘: API Overview / Cost Metrics / Budget Alerts

---

## 日志

| 位置 | 说明 |
|------|------|
| `data/cost_control.log` | API 结构化日志 (JSON) |
| `docker logs <container>` | Docker 容器日志 |
| `/var/log/nginx/access.log` | Nginx JSON 访问日志 |
| `/var/log/nginx/error.log` | Nginx 错误日志 |

```bash
# 查看实时日志
tail -f data/cost_control.log
docker compose logs -f api
```

---

## 备份与恢复

### 手动备份

```bash
python scripts/backup_db.py                    # 备份到 data/backups/
python scripts/backup_db.py --retain 14        # 保留14天
python scripts/backup_db.py --output /backups/ # 指定输出目录
```

### 自动备份

APScheduler 每日 03:00 UTC 自动备份。通过设置关闭:

```yaml
# config/settings.yaml
scheduled_reports:
  backup_enabled: false
```

### 恢复

```bash
# SQLite
cp data/backups/cost_control_20260604_030000.db data/cost_control.db

# 或: 解压 .gz → 复制
gunzip data/backups/cost_control_20260604_030000.db.gz
```

---

## 数据保留策略

```bash
python scripts/data_retention.py               # 预览 (dry-run)
python scripts/data_retention.py --execute      # 执行清理
python scripts/data_retention.py --retain-sessions 180
```

默认保留:
- Sessions + 关联数据: 90 天
- 审计日志: 365 天
- 告警记录: 180 天

---

## 故障排查

### API 无法启动

```bash
# 检查配置
python app.py --status

# 检查数据库
python -c "from src.core.database import get_db; db=get_db(); print('OK')"

# 查看端口占用
netstat -tlnp | grep 8000
```

### 前端加载空白

1. 检查 API 是否运行: `curl http://localhost:8000/health`
2. 检查前端环境变量: `VITE_API_BASE_URL` 是否指向正确的 API 地址
3. 检查浏览器控制台 (F12) CORS 错误

### 数据异常/成本为0

```bash
# 运行分析引擎
python app.py --analyze

# 检查 Token Usage 表是否有数据
sqlite3 data/cost_control.db "SELECT COUNT(*) FROM token_usage;"
```

### Redis 连接失败

- 检查: `redis-cli ping`
- 非必须 — Redis 不可用时系统降级运行 (缓存穿透)
- 重启: `docker compose restart redis`

---

## 安全更新

```bash
# 依赖安全扫描
pip-audit
bandit -c .bandit -r src/ -ll

# 更新依赖
pip install --upgrade -r requirements.txt
```

---

## 扩容指引

- **API 层**: 水平扩展 (Nginx upstream 添加 api_backend 节点)
- **数据库**: SQLite → PostgreSQL 迁移后支持读写分离
- **Redis**: 哨兵模式或 Cluster
- **Nginx**: worker_processes auto, worker_connections 增大

---

> 最后更新: 2026-06-04
