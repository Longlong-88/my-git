## 投产流水线规则 (Production Release Pipeline)

### 前后端合并检测（强制）
- 每次前后端合并前必须执行 API 契约验证
- OpenAPI spec 与前端类型定义的差异 → Blocker 必须清零
- CORS 配置 + 环境变量审计 → 自动化检查
- 关键链路 E2E 契约测试 → 全部通过

### 构建与打包（Build Once, Deploy Anywhere）
- 同一份 Docker 镜像用于所有环境（通过环境变量注入差异）
- 镜像标签: {service}:v{MAJOR}.{MINOR}.{PATCH}-{git-commit-short}
- Trivy/Snyk 漏洞扫描: Critical/High → Blocker
- 制品清单随发布一起版本控制

### 本地部署验证
- docker-compose up 一键启动完整本地环境
- 冒烟测试套件在本地环境通过后才能进入 staging
- 数据库版本与生产一致 (如 PostgreSQL 16-alpine)

### 预发布环境
- Staging 环境 = 生产镜像 + staging 配置
- 验收测试: 功能 + 性能 + 安全 + 兼容性四象限全过
- Go/No-Go 决策: 全部绿灯 → GO, 任何红灯 → NO-GO

### 生产上线
- 渐进式发布: Canary(1%,6h) → Expansion(5%,24h) → Expansion(25%,24h) → Full(100%)
- 自动回滚条件: P99 > SLO*1.5 或 错误率 > 基线*2
- 每阶段有强制冷却期
- 回滚优先于原地修补 (Rollback First, Fix Later)

### Feature Flag 生命周期
- 短期 Flag 在功能全量稳定后 ≤ 2 周内清理
- 长期 Flag (Ops Toggle/Kill Switch) 标注保留原因
- 每周自动扫描过期 Flag, > 30 天自动创建清理 bug
- Flag 清理 CL 需要 code-reviewer 审查

### 发布后运维
- 关键 48h 密切监控: P99 延迟/错误率/QPS/Error Budget
- 发布后 1 周确认稳定 → Flag 清理计划
- 每次回滚必须写 Postmortem（72h 内完成）
- 生产冒烟测试只读不写

### 环境配置管理
- 数据库连接: 各环境独立, 通过环境变量注入
- 第三方服务 Key: 各环境独立, 不可共用
- Secrets: 通过 Secrets Manager 或 K8s Secrets 注入
- 日志级别: local=DEBUG, staging=INFO, production=WARN