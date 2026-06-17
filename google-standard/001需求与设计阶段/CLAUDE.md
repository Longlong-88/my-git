## 设计阶段规范 (Google Standard — Design Phase)

### Design Doc 强制规则
- 任何非 trivial 变更（> 200 行新代码 或 涉及 API 变更）必须先有 Design Doc
- Design Doc 批准前禁止 executor 启动
- Design Doc 必须包含：Goals/Non-Goals、Alternatives Considered、SLO 定义、Rollout Plan

### 设计阶段代理流转
- Phase 1: analyst（deep-interview）→ 需求澄清
- Phase 2: architect → 架构设计（含 SRE 关注点）
- Phase 3: ralplan → 共识规划（planner + architect + critic）
- Phase 4: writer → Design Doc 生成
- Phase 5: code-reviewer → Design Doc 评审

### SRE 参与规则
- 每个 service 在设计阶段必须定义 SLO
- 缺失 SLO 定义的设计不能推进到实现
- SLO 模板：可用性 99.95%、P99 延迟 < Xms、错误率 < 0.1%

### 文档存放规则
- PRD → .omc/plans/prd-{功能名}.md
- 架构设计 → .omc/plans/architecture-{功能名}.md
- 实施计划 → .omc/plans/实现计划-{功能名}.md
- Design Doc → .omc/plans/design-doc-{功能名}.md