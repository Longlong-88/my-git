# AI Cost Control Expert — 灾备方案与运维手册

> Phase 4 交付物 · 最后更新: 2026-06-23

---

## 1. 备份策略

### 1.1 备份对象

| 对象 | 类型 | 频率 | 保留 | 位置 |
|------|------|------|------|------|
| SQLite 数据库 (`cost_control.db`) | 全量 | 每日 03:00 | 30 天 | 本地 `backups/` |
| PostgreSQL 数据库 | 全量 pg_dump | 每日 03:00 | 30 天 | 本地 `backups/` |
| Docker 卷 (`redis_data`, `backend_data`) | 全量 | 每日 03:00 | 30 天 | 本地 `backups/` |
| Grafana 仪表盘 JSON | 文件同步 | 每次变更 | Git 版本控制 | `config/grafana/dashboards/` |
| Prometheus TSDB | 不备份 | — | — | 指标可重新采集 |
| Loki 日志块 | 不备份 | — | — | 日志可重新采集 |

### 1.2 备份方式

**自动化 (crontab + backup.sh):**

```bash
# 服务器 crontab
0 3 * * * cd /opt/cost-control && bash scripts/backup.sh --s3 >> backups/cron.log 2>&1
```

**环境变量:**

```bash
BACKUP_S3_BUCKET="cost-control-backups"      # S3 桶名
BACKUP_S3_ENDPOINT="https://s3.example.com"  # 可选 S3 兼容端点
BACKUP_RETAIN_DAYS="30"                      # 本地保留天数
DATABASE_URL="postgresql://user:pass@host:5432/cost_control"  # PG 连接串
```

### 1.3 备份验证

每次备份自动执行:
1. **tar 归档完整性检查** — 确保 gzip 文件未损坏
2. **SHA256 校验和** — 保存到 `backups/backup-YYYYMMDD_HHMMSS.sha256`
3. **内容预览** — 记录归档内容到日志

---

## 2. 恢复流程

### 2.1 快速恢复 (SQLite)

```bash
# 查看可用备份
ls -lh backups/cost-control-backup-*.tar.gz

# 验证备份完整性
bash scripts/backup.sh --verify backups/cost-control-backup-20260623_030000.tar.gz

# 交互式恢复 (会先创建恢复前快照)
bash scripts/backup.sh --restore backups/cost-control-backup-20260623_030000.tar.gz

# CI 自动恢复 (跳过确认)
bash scripts/backup.sh --restore backups/cost-control-backup-20260623_030000.tar.gz --yes
```

### 2.2 Python 恢复工具 (推荐)

```bash
# 仅验证备份完整性
python scripts/restore_db.py backups/cost-control-backup-20260623_030000.tar.gz --verify-only

# 恢复 SQLite
python scripts/restore_db.py data/backups/cost_control_20260623.db.gz

# 恢复到不同路径
python scripts/restore_db.py data/backups/cost_control_20260623.db.gz --target-db /tmp/test_restore.db

# 恢复 PostgreSQL
python scripts/restore_db.py data/backups/cost_control_20260623.sql.gz --db-url postgresql://...
```

### 2.3 恢复后验证

恢复完成后检查:
```bash
# 查看应用健康状态
curl http://localhost:8000/health

# 检查数据库表数
sqlite3 data/cost_control.db "SELECT count(*) FROM sqlite_master WHERE type='table'"

# 重启服务确保缓存一致
docker compose -f docker-compose.prod.yml restart backend
```

---

## 3. RTO / RPO 目标

| 指标 | 目标 | 说明 |
|------|------|------|
| **RPO** (数据恢复点) | < 24 小时 | 最近一次日备份 |
| **RTO** (服务恢复时间) | < 30 分钟 | 包含恢复 + 验证 + 重启 |
| **备份频率** | 每日 | 凌晨 03:00 低峰期 |
| **最大数据丢失** | 24 小时 | 两次备份之间的增量数据 |

---

## 4. 灾难场景与应对

### 场景 1: 数据库文件损坏

**症状:** API 返回 500 错误，日志显示 "database disk image is malformed"

**步骤:**
```bash
# 1. 检查数据库完整性
sqlite3 data/cost_control.db "PRAGMA integrity_check"

# 2. 如损坏，从最近备份恢复
bash scripts/backup.sh --restore $(ls -t backups/cost-control-backup-*.tar.gz | head -1) --yes

# 3. 验证恢复
curl -s http://localhost:8000/api/v1/monitoring/health | jq .

# 4. 通知团队
# 通过 Slack/Email 发送恢复状态
```

### 场景 2: 服务器磁盘故障

**症状:** 服务全线不可用，SSH 无法连接

**步骤:**
```bash
# 1. 在新的服务器上部署 Docker 环境
# 2. 从 Git 拉取最新代码
git clone <repo-url> && cd AI-Cost-Control-Expert

# 3. 从 S3 下载最近备份
aws s3 cp s3://cost-control-backups/$(aws s3 ls s3://cost-control-backups/ | sort | tail -1 | awk '{print $4}') backups/

# 4. 配置环境变量
cp .env.production.example .env.production
# 编辑 .env.production

# 5. 恢复数据库
bash scripts/backup.sh --restore backups/cost-control-backup-latest.tar.gz --yes

# 6. 启动服务
docker compose -f docker-compose.prod.yml up -d

# 7. 验证
curl -s http://localhost:8000/health
```

### 场景 3: 误删数据

**症状:** 用户报告数据缺失，管理员确认误操作

**步骤:**
```bash
# 1. 从备份恢复到临时数据库 (不影响当前运行)
python scripts/restore_db.py backups/cost-control-backup-20260623_030000.tar.gz \
    --target-db /tmp/recovered.db

# 2. 从恢复的数据库提取需要的数据
sqlite3 /tmp/recovered.db "SELECT * FROM sessions WHERE id='xxx'"

# 3. 手动插入或通过 API 恢复数据
```

### 场景 4: Docker 容器全部故障

```bash
# 1. 停止所有容器
docker compose -f docker-compose.prod.yml down

# 2. 检查卷完整性
docker volume ls | grep cc_

# 3. 拉取最新镜像
docker compose -f docker-compose.prod.yml pull

# 4. 重新启动
docker compose -f docker-compose.prod.yml up -d

# 5. 检查各容器健康状态
docker compose -f docker-compose.prod.yml ps
```

---

## 5. 备份监控告警

Prometheus 告警规则 (已集成):
- **NoBackup24h** — 过去 24 小时内未生成备份文件
- 由 `backup.sh` 退出码自动触发 SLI 指标更新

手动检查:
```bash
# 检查最近备份时间
find backups/ -name "cost-control-backup-*.tar.gz" -mtime -1 | wc -l

# 预期: >= 1 (过去 24 小时至少一个备份)
```

---

## 6. 灾备演练计划

### 6.1 演练频率

| 演练类型 | 频率 | 参与人 | 预计时间 |
|----------|------|--------|----------|
| 桌面推演 (Tabletop) | 每月 | 开发 + 运维 | 30 分钟 |
| 数据库恢复演练 | 每季度 | 运维 | 1 小时 |
| 全栈恢复演练 | 每半年 | 全部 | 2 小时 |

### 6.2 数据库恢复演练清单

- [ ] 从最近备份恢复到临时数据库
- [ ] 执行 `PRAGMA integrity_check` 验证
- [ ] 关键表行数一致性检查
- [ ] API 健康检查通过
- [ ] 前端页面正常加载
- [ ] 记录演练耗时 (RTO)

### 6.3 全栈恢复演练清单

- [ ] 全新 VPS 上部署 Docker
- [ ] 克隆代码 + 配置环境变量
- [ ] 从 S3 下载备份并恢复
- [ ] 启动全部服务
- [ ] 端到端验证 (API + 前端 + WebSocket)
- [ ] 记录完整恢复时间

---

## 7. 数据保留策略

备份数据保留: 30 天本地 + S3 存档

```bash
# 手动触发清理
python scripts/data_retention.py --sessions 90 --audit-logs 365 --alerts 180
```

生产数据清理:
- 会话: 保留 90 天
- 审计日志: 保留 365 天
- 告警记录: 保留 180 天
- 上报 PDF: 保留至手动删除

---

> **参考**: 12-Factor App — [ix. Disposability](https://12factor.net/disposability)
