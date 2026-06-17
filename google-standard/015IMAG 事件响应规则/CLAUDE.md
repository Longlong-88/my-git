## IMAG 事件响应规则（Google Standard）

### 启动条件
- P0 事件必须启动完整 IMAG（IC + OL + CL + Scribe）
- P1 事件启动完整 IMAG（至少 IC + OL + CL）
- P2 事件启动轻量 IMAG（IC 兼 OL，CL 可选）
- P3/P4 不需要 IMAG（常规 On-Call 流程）

### 角色隔离（强制）
- IC (planner): 全局指挥、资源协调、最终决策。禁止调用 executor 写代码
- OL (executor+debugger): 技术排查、修复执行。禁止调用 planner 做调度
- CL (writer): 状态更新、沟通协调。禁止调用 planner/executor
- Scribe (tracer): 时间线记录、操作日志。只读权限

### IMAG 五阶段
1. Detection: IC 确认告警，CL 发送初始通知
2. Triage: 确认严重程度，决定是否启动/升级 IMAG
3. Mitigation: 先恢复服务（回滚/降级/限流），不找根因
4. Resolution: 确认恢复，监控至少 30 分钟
5. Postmortem: 72h 内完成 Blameless Postmortem

### 沟通规范
- CL 每 5-15 分钟发布状态更新（根据事件节奏）
- 状态更新模板：[时间] - [当前状态] - [下一步] - [预计恢复时间]
- 沟通频道：#incident-{服务名}（创建临时频道或使用现有频道）
- 所有利益方（Team TL、SRE、PM、受影响的上下游团队）必须收到通知

### Postmortem 规范
- P0/P1 必须在 72h 内完成
- Blameless: 归因于系统，不归咎于个人
- 5 Whys 根因分析
- 每个 Action Item 有 owner + deadline + tracking bug
- Postmortem 面向团队公开，所有人可评论

### DiRT 演练
- 每季度至少一次 DiRT 演练
- 模拟场景：数据中心故障、网络分区、依赖服务宕机、安全事件
- 演练后产出改进 Action Items
- 关键服务通过 DiRT 演练后才能获得部署许可