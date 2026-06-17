## 生产运维阶段规则 (Google Standard)

### SLO / Error Budget（强制）
- 每个 service 必须在 Design Doc 中定义 SLO
- SLO 包含: availability, latency_p99, error_rate
- Error Budget 耗尽 → 冻结新功能发布
- Multi-Burn-Rate Alerts: 1h 燃尽 2% 或 6h 燃尽 5% → Page

### 可观测性三支柱（强制）
- 每个 RPC 端点暴露: latency(P50/P95/P99), QPS, error_rate
- 每个后台任务暴露: duration, success/failure count
- 结构化日志 (JSON): 每条包含 timestamp, trace_id, severity, message
- 安全事件日志保留 ≥ 90 天
- 禁止记录敏感数据到日志 (密码/Token/PII)
- 分布式追踪: OpenTelemetry, 自适应采样 (正常 1%, 错误 100%)

### On-Call 制度
- Primary: 1 周轮值, 不参与新功能开发
- Secondary: 备份, 可参与低风险工作
- Page 前提: 需要人工判断 + 不能 5 分钟内自动化解决
- 每个告警必须有 Playbook (排查步骤 + 缓解措施 + 升级路径)
- Handoff: 每次值班后完成书面交接报告

### Performance Sheriff
- 轮值周期 1~2 周
- 每日性能回归检查
- 阈值: P99 > +5% Warning, > +10% Blocking
- "Fix It or Revert It": Blocking 级回归限时修复, 否则强制回滚
- 产出每日 Sheriff 报告

### Error Budget 策略
- > 50% 剩余 → 正常发布
- 20~50% → 减速发布 (需 TL 审批)
- < 20% → 冻结新功能发布
- 耗尽 → SRE 强制回滚非关键变更
- 恢复 > 50% → 自动解冻

### 告警配置
- 症状告警优先于原因告警
- 告警频率 < 1 次/周 (理想), > 3 次/天需降噪
- 每个告警绑定 Playbook 链接
- 无 Playbook 的告警降级为 Ticket (不 Page)