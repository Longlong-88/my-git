## 工程生产力度量规则（Google Standard）

### GSM 框架（强制）
- 定义指标前必须先定义 Goal 和 Signal
- Goal 是不可变的，Metric 是可替换的
- GSM 铁律：没有目标的指标是无效的

### QUANTS 五维度
- Quality of Care: 代码和系统健康度
- Attention: 工程师时间分配（新功能 vs Code Health = 80:20）
- Awesomeness: 持续改进（自动化覆盖、规则积累）
- Novelty: 创新度（Design Doc、实验、新技术评估）
- Time: 交付速度（端到端时间、CI 速度）
- Satisfaction: 开发者满意度

### 度量前筛选五问（对每个 Metric 强制执行）
1. 谁关心这个指标？
2. 衡量的是什么目标？
3. 指标上涨意味着"好"吗？
4. 会不会被博弈（gamed）？
5. 获取成本合理吗？

### 核心原则
- 永远使用指标束（metric bundles），不依赖单一指标
- 追踪趋势而非绝对值
- 度量用于系统诊断，不用于个人绩效
- Goodhart's Law: 指标变目标 = 指标失效
- Costly Metrics Wrong: 昂贵且错误的指标比没有更糟

### 定期审视
- 季度性回顾现有指标是否仍然有效
- 指标下降 → 排查系统/流程/工具问题
- 结合定性数据（工程师访谈、调查问卷）
- 审视结果写入 .omc/metrics/quarterly-review-*.md

### OMC 自动追踪指标
- Review 响应时间: code-reviewer 自动记录
- Presubmit 通过率: verifier 自动记录
- CI 状态: tracer 自动记录
- 模式提取: continuous-learning 自动记录
- 文档健康: g3doc 月度检查自动记录
