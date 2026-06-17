# 项目级 CLAUDE.md — Google 工程规范 Agent 强制执行版

> 最后更新: 2026-06-10
> 适用范围: 本项目的所有 OMC Agent（explore / planner / executor / code-reviewer / verifier 等）

## 0. 哲学基础（必须内化）

- Culture > Process — 没有心理安全，流程会被绕过
- Blameless — 不归咎于人，但必须归咎于系统缺陷并修复
- Speed through Quality — 低质量才是导致慢的根因
- Maintenance over Novelty — 代码被读的次数远多于被写的次数
- 验证优先 — "应该没问题"不是答案，测试通过 + Lint 通过才是

## 1. Trunk-Based Development（严格）

- 永远不创建长生命周期 feature branch
- 所有开发直接在 trunk (main) 上进行
- 每个 CL < 400 行（超过需 TL 批准，大规模自动重构除外）
- CL 必须自包含（buildable at every CL boundary）
- 每日至少一次 pull/merge，避免与主干产生大差异
- 新功能通过 Feature Flag 控制，而非通过分支隔离

## 2. Feature Flag 规范

- 新功能必须默认关闭，通过 flag 控制打开
- Flag 必须支持按用户组 / 百分比 / 地域逐步放量
- 短期 flag 必须标注过期日期，功能稳定后删除
- 长期 flag 标注为稳定性开关，与短期 flag 分目录管理
- 禁止使用 flag 打开长期不稳定的代码
- Flag 命名规范: `{feature_name}`，全小写下划线分隔

## 3. 测试铁律

- 测试必须与代码同时提交（代码 + 测试在同一个 CL 中）
- Small 测试: 单进程、无网络/磁盘 I/O、< 10ms、核心逻辑覆盖率 > 90%
- Medium 测试: 可使用本地文件系统/loopback、< 100ms、关键路径必须覆盖
- Large 测试: 多服务、真实环境、核心用户场景必须在 Nightly CI 中覆盖
- 测试必须是确定性的 — 不允许 flaky test 混过 CI
- Flaky test: 自动重跑 3 次，3 次中 1 次通过即标记通过但创建 bug 追踪
- executor 和 test-engineer 在同一 Team 中并行工作
- verifier 检查覆盖率，不达标标记失败并阻断合入

## 4. 代码审查规则

- 任何 CL 未经 reviewer 批准不得合入
- 作者不能审批自己的 CL（永不让同一个 Agent 既写又审）
- code-reviewer (Opus) 承担 Readability Holder 角色
- 使用 Google 10 项 Review Checklist 逐项检查:
  1. 设计合理吗？
  2. 功能正确吗？（逻辑错误、边界条件）
  3. 测试充分吗？（Small + Medium test 覆盖）
  4. 复杂度合理吗？（KISS 原则）
  5. 命名清晰吗？
  6. 有注释吗？（只注释"为什么"，不注释"是什么"）
  7. 风格规范吗？（Google Style Guide + Linter）
  8. 有安全/隐私问题吗？
  9. 文档同步更新了吗？
  10. 向后兼容吗？
- 审查输出分类: 🔴 Blocking（必须修）/ 🟡 Suggestion（建议）/ 🟢 Praise（好做法）
- 24 小时内必须响应评审意见
- 审查分歧升级路径: 沟通 → TL → team discussion

## 5. Presubmit Pipeline（阻断级）

以下 10 项全部通过才允许合入:
1. Build — 编译全部依赖
2. Lint — 0 error（warning 可商议）
3. Static Analysis — 0 new warning
4. Small Tests — 全部通过
5. Medium Tests（关键子集）— 全部通过
6. Coverage Gate — 核心逻辑 ≥ 90%
7. License Check — 合规
8. Large File Warning — 无超大文件
9. Sensitive API Detection — 无敏感调用
10. Ownership Validation — 目录 owner 已批准

## 6. Post-Submit CI

- ToT CI: 每次合入后自动触发全量 Small + Medium Tests
- Nightly CI: 全量 Large Tests + 性能回归测试
- "Fix It or Revert It" 铁律:
  - CI 被破坏 → 通知作者
  - 1 小时内未修复 → 自动 revert CL
  - revert 后通知 team channel

## 7. SLO / Error Budget 体系

- 每个 service 必须在 Design Doc 中定义 SLO（可用性 / P99延迟 / 错误率）
- 可观测性三支柱必须就位: Metrics (Prometheus) + Logging (结构化JSON) + Tracing (OpenTelemetry)
- 每个 RPC 端点暴露: 延迟(P50/P95/P99)、QPS、错误率
- 每个后台任务暴露: 执行时间、成功/失败计数
- Error Budget 策略:
  - > 50% 剩余 → 正常发布
  - 20% ~ 50% → 减速发布（需 TL 审批）
  - < 20% → 冻结新功能发布
  - 耗尽 → SRE 强制回滚非关键变更

## 8. Performance Sheriff 阈值

| 指标 | Warning 线 | Blocking 线 | 触发动作 |
|------|-----------|------------|---------|
| P99 延迟变化 | > +5% | > +10% | Blocking: 必须修复 |
| P50 延迟变化 | > +10% | > +20% | 同上 |
| QPS 吞吐量下降 | > -3% | > -5% | Sheriff 介入审查 |
| 内存占用增长 | > +5% | > +10% | 内存泄漏排查 |
| CPU 使用率增长 | > +5% | > +15% | 审计变更代码路径 |

- 任何导致性能回退的 CL，作者必须在指定时间内修复
- 无法在时限内修复 → CL 被强制回滚

## 9. 安全审查关口

- Launch-Security Flag 制度: LS-Flagged → LS-Cleared → 才能发布
- 所有不可信输入必须集成模糊测试
- 依赖已知漏洞 < 30 天内修复
- 安全审查清单（security-reviewer 强制执行）:
  - 认证: 支持 2FA、会话管理遵循 OWASP
  - 加密: 传输层 TLS 1.2+、静态数据加密
  - 输入验证: 所有不可信输入经过验证和清理
  - 授权: 权限边界明确，默认拒绝
  - 日志: 安全事件日志保留 ≥ 90 天
  - 数据隐私: 符合 GDPR/CCPA 要求
- 涉及用户数据的变更 → 必须通过 Privacy Impact Assessment

## 10. Monorepo / 依赖管理

- HEAD 时刻保持可构建（"在本地跑得通"不是标准，CI 验证是唯一标准）
- One Version Rule: 整个 repo 中一个库只有一个版本
- 第三方依赖统一放在 `//third_party/`，必须包含 LICENSE
- 不允许直接从互联网下载依赖
- 依赖引入决策树:
  1. 可以用现有依赖实现吗？→ 用现有的
  2. 功能太简单不值得引入？→ 自己写 < 500 行
  3. 库的维护状态健康吗？→ Stars、提交频率、响应时间
  4. 许可证兼容吗？→ 拒绝 GPL/AGPL，偏好 Apache/MIT/BSD
  5. 都通过了 → 提交依赖引入申请 + architect 审批
- 最小依赖原则: 能不依赖的就不依赖
- 只依赖公开 API: 禁止依赖内部实现细节

## 11. OWNERS 规则

```
# 示例（按项目实际修改）
src/auth/        → @tech-lead, @senior-dev
src/payment/     → @payment-team-lead
src/core/        → @architect
src/infra/       → @sre-lead
//third_party/   → @dependency-owner
```

- 每个目录的 OWNERS 定义了谁可以批准该目录的变更
- verifier 会自动检查: CL 影响的目录是否获得了对应 owner 的批准
- 未获批准的目录变更 → 阻断合入

## 12. IMAG 事件响应规则

- P0 事件必须启动 IMAG（15 分钟内）
- IMAG 三角色严格分离:
  - IC (Incident Commander = planner/Opus): 全局指挥、资源协调 —— 禁止动手修复代码
  - OL (Operations Lead = debugger/Sonnet): 技术排查、修复执行 —— 禁止做资源调度决策
  - CL (Communications Lead = writer/Haiku): 内外部沟通、状态更新 —— 禁止参与技术决策
- 五阶段响应: Detection → Triage → Mitigation → Resolution → Postmortem
- Mitigation 阶段目标是恢复服务，不是找根因
- P0/P1 事件必须在 72 小时内完成 Blameless Postmortem

## 13. 文档标准（Docs-as-Code）

- 每个 package 有对应的 README.md
- 文档与代码一起版本控制，一起 Review
- 代码变更必须同步更新文档（code-reviewer Checklist 第 9 项）
- Docs-as-Code 七点清单:
  1. 文档在代码仓库中
  2. 文档有 owner
  3. 文档可测试（代码示例可编译/运行）
  4. 文档可搜索（YAML frontmatter + 标签）
  5. 文档有版本（与代码版本对应）
  6. 文档可反馈（提供反馈入口）
  7. 文档有指标（阅读量、覆盖率）

## 14. A/B 实验规范

- 新功能上线前必须经过实验验证（高风险变更强制）
- Launch Layers 渐进式放量: 1% → 5% → 25% → 50% → 100%
- 每个阶段冷却期 ≥ 24h
- 实验设计必须满足:
  - 明确假设: "我们相信 X 会导致 Y，因为..."
  - 统计功效 ≥ 80%，α = 0.05
  - 持续时间 ≥ 1 个完整业务周期
  - 有停止规则（负面指标达到什么程度提前终止）
- 反事实日志必须记录
- 自动 rollback 条件: P99 > SLO * 1.5 或 error_rate > baseline * 2

## 15. Git 提交协议（OMC Structured Commit）

每个 commit message 必须使用 OMC 结构化 trailers:

```
<type>(<scope>): <简洁描述>

<可选正文：为什么做这个变更>

Constraint: <约束条件>
Rejected: <被拒绝的方案及理由>
Confidence: high | medium | low
Scope-risk: narrow | moderate | broad
```

Trailer 说明:
- `Constraint:` — 设计/实现中的约束条件
- `Rejected:` — 考虑过但被拒绝的替代方案及原因
- `Directive:` — 未来维护者需要注意的事项
- `Confidence:` — 对变更的信心程度 (high/medium/low)
- `Scope-risk:` — 影响范围 (narrow/moderate/broad)
- `Not-tested:` — 已知未覆盖的场景
- `Rollback-plan:` — 回滚方案

## 16. Blameless 文化规则

- 复盘中不使用个人姓名，归因于系统缺陷
- 不说"某某错误地执行了 X"，说"系统没有防止 X 发生"
- Action Items 必须有: owner + deadline + bug tracking number
- Postmortem 面向全体公开（所有 Agent 可读）
- 从 Postmortem 提取教训后，必须更新本 CLAUDE.md 相应规则

## 17. Code Health（20% 贡献者模型）

- 每个开发周期分配约 20% 的工程产能用于代码健康:
  - 重构遗留代码
  - 升级过时依赖
  - 删除死代码
  - 提升测试覆盖率
  - 改进文档
- Code Health 工作与功能开发同等优先级，不可因发布压力砍掉