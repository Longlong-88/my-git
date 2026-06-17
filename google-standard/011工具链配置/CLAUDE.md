## 工具链配置 (Google Standard)

### 开发环境
- 版本控制: Git + OMC 结构化提交协议
- 构建系统: Bazel / 项目标准构建工具
- IDE: 支持 Linter 和静态分析插件集成
- 推荐: VS Code + Go/TS/Python 插件 + 项目配置共享

### 必装工具（按语言）
#### Go
- go vet, staticcheck（静态分析）
- golangci-lint（Linter 聚合）
- dlv（调试器）

#### TypeScript / JavaScript
- ESLint + @google/eslint-config（Linter）
- Prettier（格式化）
- tsc --noEmit（类型检查）

#### Python
- pylint / ruff（Linter）
- mypy / pytype（类型检查）
- black（格式化）

### Pre-commit Hooks（强制）
- 随语言而定的 Linter
- Secret Detection (gitleaks)
- Large File Warning (> 1MB)
- 禁止: --no-verify 绕过 hooks

### CI Pipeline（Presubmit）
- Build (Bazel / Go build / tsc)
- Lint（语言特定）
- Static Analysis
- Small Tests（全部）
- Medium Tests（关键子集）
- Coverage Gate (≥ 阈值)
- License Check
- Dependency Vulnerability Scan

### 工具链健康指标（每周检查）
- CI 构建成功率 > 98%
- 平均 CI 时间 < 15min
- Flaky test 比率 < 0.5%
- Critical 漏洞 < 72h 修复
- 工具链配置文件 100% 在版本控制中

### 工具链文档
- 每个工具的用途、配置位置、使用方式在 CLAUDE.md 中声明
- 工具链初始化脚本: .omc/scripts/init-toolchain.sh
- 新成员入职工具链配置时间目标: < 30 分钟