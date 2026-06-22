# 贡献指南 — Contributing Guide

感谢你对 AI Cost Control Expert 的关注！我们欢迎任何形式的贡献。

## 📋 行为准则

参与本项目即表示你同意遵守 [贡献者公约](./CODE_OF_CONDUCT.md)。

## 🚀 快速开始

```bash
# 1. Fork 并 Clone 仓库
git clone https://github.com/YOUR_USERNAME/ai-cost-control-expert.git
cd ai-cost-control-expert

# 2. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt
pip install -e ".[dev]"

# 4. 复制配置文件
cp .env.example .env
# 编辑 .env 填入你的配置

# 5. 运行测试确保一切正常
pytest
```

## 🔄 开发工作流

### 分支策略

- `main` — 稳定发布分支
- `develop` — 开发分支
- `feature/<功能名>` — 新功能
- `fix/<问题描述>` — Bug 修复
- `docs/<内容>` — 文档更新

### 提交流程

1. **创建 Feature 分支**
   ```bash
   git checkout -b feature/my-awesome-feature
   ```

2. **编写代码 + 测试**
   - 遵循项目代码风格（Ruff 格式化、Mypy 类型检查）
   - 新功能必须包含测试
   - Bug 修复必须包含回归测试

3. **本地验证**
   ```bash
   ruff check src/          # Lint 检查
   ruff format --check .    # 格式检查
   mypy src/                # 类型检查
   pytest                   # 全量测试
   ```

4. **提交代码**
   ```bash
   git add .
   git commit -m "feat(scope): 功能描述"
   ```

5. **推送并创建 PR**
   ```bash
   git push origin feature/my-awesome-feature
   # 在 GitHub 上创建 Pull Request
   ```

### Commit Message 格式

```
<type>(<scope>): <简短描述>

<详细说明>

Constraint: <约束条件>
Rejected: <被拒绝的替代方案>
Confidence: high | medium | low
Scope-risk: narrow | moderate | broad
Rollback-plan: <回滚方案>
```

类型（type）：
- `feat` — 新功能
- `fix` — Bug 修复
- `docs` — 文档
- `style` — 代码格式
- `refactor` — 重构
- `perf` — 性能优化
- `test` — 测试
- `chore` — 构建/工具

## 🧪 测试规范

```bash
pytest                          # 全量测试
pytest tests/unit               # 单元测试
pytest tests/integration        # 集成测试
pytest tests/performance        # 性能测试
pytest -k "test_name"           # 运行特定测试
pytest --cov=src --cov-report=html  # 覆盖率报告
```

### 测试命名约定

```
test_<功能>_<场景>_<预期结果>
```

示例：`test_budget_alert_when_over_threshold`

## 📐 代码风格

本项目使用 Ruff 进行代码检查和格式化：

- 双引号（`"`）
- 行宽 100 字符
- 导入顺序：标准库 → 第三方 → 本地模块
- 类型注解齐全
- 注释使用中文

详细规范见 [pyproject.toml](./pyproject.toml)。

## 🏗️ 架构约束

```
api/        ← 路由层，只做参数解析和响应返回
services/   ← 业务编排层
core/       ← 核心领域逻辑，无外部依赖
schemas/    ← Pydantic 数据模型
```

**严禁下层模块导入上层模块**（如 `core` 导入 `api`）。

详见 [CLAUDE.md](./CLAUDE.md)。

## 🐛 报告 Bug

在 GitHub Issues 中报告 Bug 时，请包含：

1. **环境信息**：OS、Python 版本、项目版本
2. **复现步骤**：详细的操作步骤
3. **预期行为**：你期望发生什么
4. **实际行为**：实际发生了什么
5. **日志/截图**：相关的错误日志或截图

## 💡 提出功能建议

1. 先在 Issues 中搜索是否已有类似建议
2. 使用 Feature Request 模板
3. 描述使用场景和期望的解决方案
4. 如果可能，给出实现思路

## 📄 许可

贡献的代码将在 MIT 许可下发布。
