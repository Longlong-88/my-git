## 事后复盘阶段规则 (Google Standard)

### Blameless Postmortem（强制）
- P0/P1 事件 72 小时内完成复盘
- 复盘文档不含人名（只写角色: On-Call, CL Author, TL）
- 语言规范: 禁止 blame 词汇（"忘记"、"失误"、"犯错"、"错误地"）
  正确表述: "系统未配置 X 检测" "流程未包含 Y 检查" "自动化缺少 Z 验证"
- 文档公开: 保存到 .omc/postmortems/，面向全体成员可读

### 5 Whys 根因分析
- P0/P1 必须有 5 Whys（至少 5 层）
- 每层归因于系统/流程/工具缺陷
- 最终根因必须指向可修复的系统层面
- 每层 Why 之间逻辑严密，不可跳跃
- 最后一行结论: 根因 = 系统性缺陷总结

### Postmortem 文档结构
- 必须包含: Title, Summary, Impact, Timeline (精确到分钟), Detection,
  Root Cause (5 Whys), Trigger, Contributing Factors,
  What Went Well, What Went Wrong, Action Items, Lessons Learned
- Action Items 必须: owner + deadline (≤ 2 周) + bug tracking id
- Action Items 必须 SMART: Specific, Measurable, Achievable, Relevant, Time-bound

### 持续学习闭环
- Postmortem → 提取规则 → 更新 Review Checklist
- Postmortem → 提取模式 → 新增 CLAUDE.md 约束
- Postmortem → 识别自动化缺口 → 创建自动化检查 bug
- Action Items 完成率 < 80% → 告警 TL
- 季度性回顾所有 Postmortem，提取重复模式

### Postmortem 质量审查
- 时间线精确到分钟
- 5 Whys 归因于系统
- What Went Well 与 What Went Wrong 平衡
- Action Items 有 deadline
- 无 blame 词汇
- 文档质量由 code-reviewer 审查