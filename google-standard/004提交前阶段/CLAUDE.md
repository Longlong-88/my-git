## Pre-Submit 验证规范 (Google Standard — Pre-Submit Phase)

### Presubmit Pipeline（10 项，全部阻断级别）
1. **Build** — 编译全部依赖，无 error
2. **Lint** — 自动格式化检查，无 error
3. **Static Analysis** — Error Prone / ClangTidy 等，零 warning
4. **Small Tests** — 全部通过
5. **Medium Tests** — 关键子集全部通过
6. **Coverage Gate** — 核心逻辑 ≥ 90%，总覆盖率 ≥ 80%
7. **License Check** — 合规
8. **Large File Warning** — 无 > 1000 行新增文件
9. **Sensitive API Detection** — 无明文密码/硬编码密钥
10. **Ownership Validation** — 受影响目录 owner 已批准

### Flaky Test 处理
- 失败后自动重跑 3 次
- 3 次中 1 次通过 = 通过（标记 flaky）
- 连续 5 次 flaky → 升级为 BLOCKING
- 每个 flaky test 自动创建修复 bug，分配 test owner

### OWNERS 规则
- 每个关键目录定义 OWNERS 列表
- Presubmit 自动检测受影响目录的 owner 批准状态
- 未经批准 → 阻断合入

### 验证代理职责
- verifier: Presubmit Pipeline 执行者
- qa-tester: 测试套件运行 + flaky test 处理
- verifier + code-reviewer: 双重审批（OWNERS + Readability）

### 阻断/不阻断决策树
- 编译错误 → BLOCKING
- Lint error → BLOCKING
- 测试失败（确定性的） → BLOCKING
- 测试失败（flaky, < 5 次） → PASS (标记 flaky)
- 覆盖率不足 → BLOCKING