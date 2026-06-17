## 发布阶段规则 (Google Standard)

### 发布分支管理
- 从主干拉出 release 分支后冻结 feature 合入
- 只接受 blocker fix 的 cherry-pick
- cherry-pick 必须经过 code-reviewer 审批
- 分支命名: release/v{YYYY.MM.DD}-{描述} 或 release/v{YYYY}-Q{Q}-W{W}-Slot-{X}

### 渐进式发布 (Feature Flag)
- 新功能默认关闭（flag default: false）
- 放量阶段: 1% (6h) → 5% (24h) → 25% (24h) → 100%
- 每阶段有强制冷却期
- 自动回滚条件必须配置:
  - P99 延迟 > SLO * 1.5 → auto-rollback
  - 错误率 > baseline * 2 → auto-rollback
- Dogfood 阶段: 内部全员使用 ≥ 3 天后方可对外

### LaunchCal 发布协调
- 所有发布必须在 LaunchCal 中登记
- LaunchCal 记录保存到 .omc/releases/launchcal-{功能名}.md
- 发布窗口冲突自动检测，由 Launch Coordinator 裁决
- 跨团队影响的发布至少提前 1 周通知

### Git 提交协议
- 发布相关 commit 使用 OMC 结构化 trailers
- 必须包含: Constraint, Confidence, Scope-risk, Rollback-plan
- 发布 commit 需附加: LaunchCal, Verification, Related-DD

### Flag 生命周期管理
- 短期 flag 标注过期日期（功能稳定后 ≤ 2 周内删除）
- 长期 flag 标注为稳定性开关，记录保留原因
- tracer 每月扫描过期 flag，生成清理 bug
- 删除 flag 的 CL 需 code-reviewer 审批

### 回滚与恢复
- 回滚优先于原地修补（Rollback First, Fix Later）
- 自动回滚触发 → 通知 On-Call + 创建 Postmortem bug
- 回滚后 30 分钟内验证指标回归基线
- 回滚事件 72 小时内完成复盘