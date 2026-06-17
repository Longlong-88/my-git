## 跨团队协作规则 (Google Standard)

### API-First（强制）
- 所有服务间通信使用 Protobuf 定义接口
- proto 定义必须先于实现
- proto 变更必须经过 architect 审批
- 不允许删除 field（使用 reserved 标记废弃）
- 不允许修改 field type 或 field number
- 新增 field 必须 optional
- 新增 service method 前需评估对现有消费者的影响

### 依赖管理
- 最小依赖原则: 能用现有的就不引入新的
- 只依赖公开 API: 禁止依赖内部实现细节
- One Version Rule: 整个 repo 一个库只有一个版本
- 只依赖稳定库: 禁止 alpha/beta
- 新依赖引入需要 architect 审批 + OWNERS 批准
- 依赖引入决策树 (5 步评估):
  1. 现有依赖能实现？→ 用现有的
  2. 功能太简单？(< 500 行) → 自己写
  3. 库维护健康？→ 检查 Stars/提交/响应
  4. 许可证兼容？→ 拒绝 GPL/AGPL
  5. 都通过 → 提交引入申请

### 跨团队沟通
- 跨团队变更提前 ≥ 1 周通知受影响方
- 接口变更需进行兼容性影响分析
- 所有设计决策有书面记录
- Breaking Change 提供迁移指南 + 迁移窗口
- 重要讨论公开到公共 channel（非私下 DM）

### OWNERS 规则
- 每个核心目录有 OWNERS 列表
- 跨目录变更需所有受影响目录 OWNERS 批准
- verifier Ownership Validation 自动阻断未授权变更
- OWNERS 配置在 CLAUDE.md 中声明:
  src/auth/     → @auth-tech-lead, @senior-auth-dev
  src/payment/  → @payment-tech-lead
  src/core/     → @architect

### Team 模式协作
- 跨模块功能使用 Team 模式
- executor-1: API Proto 定义
- executor-2: 服务端实现
- executor-3: 客户端实现
- 协调原则: API 契约先行，并行实现