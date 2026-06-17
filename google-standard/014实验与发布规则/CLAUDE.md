## A/B 实验与渐进式发布规则（Google Standard）

### 实验设计（强制）
- 新功能上线前必须经过实验验证（或 explicit waiver）
- 实验设计必须包含：假设、主要指标、保护性指标、样本量计算
- 持续时间 ≥ 1 个完整业务周期
- 必须预注册（preregistration）——实验设计在启动前存档
- 高风险实验必须经过 Experiment Council 审批

### Launch Layers（渐进式发布）
- Canary: 1%, 6-24h
- Expansion 1: 5%, 24h
- Expansion 2: 25%, 24-48h
- Expansion 3: 50%, 48h
- Full: 100%
- 每阶段有冷却期，自动 rollback 条件强制执行

### 自动 Rollback 条件
- 错误率 > baseline * 1.5 → 自动回滚
- P99 延迟 > SLO * 1.3 → 自动回滚
- 保护性指标出现统计显著退化 → 人工评估
- 主要指标出现统计显著负面 → 立即终止实验

### Counterfactual Logging
- 所有实验必须记录反事实数据
- 日志保留 ≥ 90 天
- 用户 ID 必须哈希（隐私保护）
- 支持离线重放分析

### 实验伦理
- 禁止 Peeking（实验未结束不要反复检查 p 值）
- 禁止 P-hacking（数据挖掘找显著结果）
- 必须报告效应量和置信区间（不只是 p 值）
- 必须考虑新奇效应和长期效应
- 实验结论面向团队公开

### Feature Flag 管理
- 新功能默认关闭（default: false）
- 短期 Flag 标注过期日期（功能上线后删除）
- 长期 Flag 标注为稳定性开关
- 禁止使用 Flag 打开长期不稳定的代码
- Flag 支持的维度：用户组、百分比、地域