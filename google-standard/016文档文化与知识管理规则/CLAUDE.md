## 文档文化与知识管理规则（Google Standard）

### g3doc 标准（强制）
- 每个 package 有对应的 README.md
- 文档存在代码仓库中，与代码一起版本控制
- 文档变更需要 Code Review（像改代码一样改文档）
- 文档使用 Markdown 格式 + YAML frontmatter

### 文档分类
- README: 包概述、快速开始、关键概念 → 每个目录的根
- Design Doc: 架构设计、决策记录 → .omc/plans/
- API Reference: 接口定义、使用示例 → 从代码注释自动生成
- Go/Guide: 操作指南、最佳实践 → docs/guides/
- Postmortem: 事件复盘记录 → .omc/postmortems/

### Docs-as-Code 七点清单
1. 文档在代码仓库中
2. 文档有 owner（frontmatter author 字段）
3. 文档可测试（代码示例可编译/运行）
4. 文档可搜索（YAML frontmatter + 标签）
5. 文档有版本（与代码版本对应）
6. 文档可反馈（反馈入口）
7. 文档有指标（阅读量、搜索排名）

### go/links 等价体系（Obsidian Wiki-links）
- [[核心规范]] → 等价于 go/engineering-practices
- 简短易记、团队前缀、定期审查死链
- 链接目标不存在 → 1 周内修复或标注重定向

### 文档生命周期
- 创建 → 评审 → 发布 → 维护 → 废弃 → 归档
- 每月文档健康度检查（过期、死链、完整性）
- 90 天未更新 + 代码有变更 → 🟡 标记
- 180 天未更新 → 🟠 通知 owner 审查
- 365 天未更新 + 无维护者 → 🔴 建议归档

### 文档同步规则
- 代码变更（公开 API 修改）→ 必须同步更新文档
- 代码变更（Breaking Change）→ 🔴 Blocking: 必须更新文档才能合入
- Design Doc 进版本控制
- Postmortem 面向团队公开