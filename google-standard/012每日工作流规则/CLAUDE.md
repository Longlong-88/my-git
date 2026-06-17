## 每日工作流规则（Google Standard）

### 时间管理
- 上午 10:00-12:00 + 下午 14:00-15:30 为深度编码时间（保护心流）
- 会议集中在 15:30 后
- Code Review 安排在 13:00-14:00
- Code Health 时间安排在 16:00-17:00

### CL 规范
- 每个 CL < 400 行（超过需 TL 批准）
- CL 必须自包含，不破坏构建
- Feature Flag 包裹所有新功能（默认关闭）
- 使用 OMC structured commit message

### CI 规范
- 提交前本地验证：测试 + Lint 全部通过
- 合入后 30 分钟内检查 CI 状态
- CI 被破坏 → 1 小时内修复，否则自动 revert
- 每日至少一次 pull/merge

### Code Review 规范
- 每小时最多审 300~500 行
- 24h 内给予初步反馈
- Review 必须包含：🔴 Blocking / 🟡 Suggestion / 🟢 Praise
- 作者和审查者分离：不能自我审批

### On-Call 规则
- Primary On-Call 不参与新功能开发
- 告警 5 分钟内 Acknowledge
- P0 事件必须启动 IMAG（IC/OL/CL 角色分离）
- 值班结束必须完成 Handoff 交接

### Code Health
- 20% 工程产能用于代码健康
- 不可因发布压力砍掉 Code Health 预算
- 死代码检测和删除自动化
- 依赖升级纳入正常迭代