## 实现阶段规范 (Google Standard — Implementation Phase)

### Trunk-Based Development
- 永远不创建长生命周期 feature branch
- 每个 CL < 400 行（超过需 TL 批准）
- CL 自包含，不破坏构建
- 每日至少一次 pull/merge

### Feature Flag
- 新功能必须默认关闭，通过 flag 控制
- Flag 支持按百分比/用户组/地域放量
- 短期 flag 标注过期日期（功能稳定后 3 个月内删除）
- 自动回滚条件：延迟 > SLO * 1.5 或错误率 > 基线 * 2

### 测试铁律
- 测试与代码同时提交（test-engineer 与 executor 并行工作）
- Small tests 核心逻辑覆盖率 > 90%
- Medium tests 覆盖所有关键路径
- Flaky test 自动重跑 3 次，标记不阻塞，但创建修复 bug

### 静态分析
- Linter must pass: Java(Error Prone) / Python(Pylint+Pytype) / Go(go vet+staticcheck) / TS(ESLint)
- Lint 不通过 → CL 不能合入

### 代码健康（Code Health）
- 20% 工程产能用于代码健康：重构、升级依赖、删除死代码
- 每完成 5 个功能 CL 后，提示分配 1 个 CL 给代码健康
- 死代码超过 6 个月自动触发清理 CL

### 第三方依赖引入
- 依赖引入决策树：现有依赖能做吗？→ 自己写 < 500 行 → 维护状态？→ 许可证兼容？
- 新依赖必须 architect 审批