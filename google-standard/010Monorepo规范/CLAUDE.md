## Monorepo 规则 (Google Standard)

### 构建规则
- HEAD 时刻保持可构建（Build Green at HEAD）
- 任何 CL 不能破坏主干构建
- CI 验证是构建成功的唯一标准
- 构建失败 1 小时内未修复 → 自动 revert CL
- Bazel 构建必须封闭（hermetic），禁止依赖本地环境

### One Version Rule（强制）
- 整个 repo 中一个第三方库只有一个版本
- 升级版本时必须同时更新所有使用者
- 禁止 fork、vendor、或任何绕开 OVR 的行为
- Bazel 全局构建自动检测版本冲突
- 例外: 编译器/JDK/Node.js 等基础设施工具链

### 第三方依赖管理
- 统一放在 //third_party/ 目录
- 按语言组织: //third_party/go/, //third_party/java/, //third_party/python/
- 每个库必须包含 LICENSE 文件
- 不允许直接从互联网下载（Bazel 规则显式声明）
- 依赖升级必须经过 Code Review
- 安全漏洞修复 SLO:
  - Critical: < 72h
  - High: < 7d
  - Medium: < 30d
- 依赖引入决策树（5 步评估）

### OWNERS 规则
- 每个核心目录有 OWNERS 列表
- 变更必须获得受影响目录 OWNERS 批准
- OWNERS 配置在 CLAUDE.md 中声明
- verifier 自动阻断未授权的目录修改

### LSC (Large-Scale Change)
- 大规模变更使用 ultrawork 模式
- 自动拆分为 < 400 行的 CL
- 每个 CL 必须证明语义等价性
- CL 路由到对应 OWNERS
- 原子化合入（全部通过后一次性合并）
- LSC 必须有回滚计划

### Code Search
- 利用全局搜索分析变更影响范围
- 跨团队变更前搜索所有消费者
- OWNERS 变更前搜索受影响目录