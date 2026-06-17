## 代码评审规范 (Google Standard — Code Review Phase)

### 强制规则
- 任何 CL 未经 reviewer 批准不得合入
- 至少 1 名 Owner + 1 名 Readability Holder
- 作者不能审批自己的 CL
- 24 小时内响应（评审者给予初步反馈）

### 评审 Checklist（10 项）
1. 设计合理吗？ — 整体思路
2. 功能正确吗？ — 逻辑错误、边界条件
3. 测试充分吗？ — Small + Medium test 覆盖
4. 复杂度合理吗？ — KISS 原则
5. 命名清晰吗？ — Google Style
6. 有注释吗？ — 只注释"为什么"
7. 风格规范吗？ — Linter 自动检查
8. 有安全/隐私问题吗？ — security-reviewer 专项审查
9. 文档同步更新了吗？ — README/API 文档
10. 向后兼容吗？ — Proto/proto 兼容性、API 不变性

### 评审输出分类
- **Blocking**：必须修复才能合入
- **Suggestion**：建议优化，非强制
- **Praise**：做得好的地方

### 评审者行为准则
- Review 是 knowledge sharing，不是 gatekeeping
- 明确区分 blocking vs suggestion
- 评审者是最终仲裁者，分歧升级到 TL
- 每小时最多审 300~500 行（质量优先于数量）

### 审查者角色映射
- code-reviewer (Opus) = Readability Holder
- security-reviewer (Sonnet) = 安全审查
- CCG (三方) = 高风险变更的交叉验证

### OWNERS 实效化
- code-reviewer 在审批时检查受影响的目录是否匹配 OWNERS 规则
- OWNERS 规则配置：src/auth/ → @tech-lead, @senior-dev