# AI Cost Control Expert — Claude Code 协作指南

> 让 Claude Code 理解项目的思维模式、开发习惯和协作偏好。

---

## 📌 项目快照

| 项目 | 说明 |
|------|------|
| 名称 | AI Cost Control Expert |
| 技术栈 | Python 3.12+ · FastAPI · React 19/TypeScript · SQLite |
| 前端 | React 19 + Vite + Tailwind CSS + Radix UI · Apple Glassmorphism |
| 架构 | 全栈分层架构（React → API → Service → Repository → DB） |
| 测试 | pytest · 1074 tests（unit + integration + contract） |
| 代码质量 | Ruff lint · Mypy type check · Pydantic v2 |
| 文档 | PRD 见 `.omc/plans/prd-产品需求.md` · 架构见 `.omc/plans/architecture-项目结构.md` |

---

## 🧠 我的开发思维

### 核心理念

- **先理解，再动手** — 在修改代码前先阅读相关模块，理解上下文后再行动
- **质量优先** — 类型安全、错误处理、测试覆盖是红线，不可妥协
- **渐进式构建** — 先做最小可行改动，验证后再扩展
- **文档同步** — 改代码的同时更新相关文档和注释，注释要中文且详细

### 我偏好的代码风格

- **Python**: 使用 `ruff` 格式化（双引号、100 行宽），类型注解齐全，代码简洁易于维护，用最少的代码实现功能，注释详细中文
- **导入顺序**: 标准库 → 第三方 → 本地模块，分组清晰
- **错误处理**: 使用自定义异常类 `AppException` 体系，统一 JSON 响应
- **命名**: 函数/变量用 `snake_case`，类用 `PascalCase`，常量用 `UPPER_CASE`
- **注释**: 公共函数写 docstring（""" 三引号），内部逻辑用行注释

### 我的沟通偏好

- 用**中文**交流需求与思路
- 复杂改动前先给出方案，让我确认再执行
- 遇到问题直接告诉我"有坑"，并给出替代方案

---

## 🔄 常见任务工作流

### 添加新功能

```
1. 阅读 PRD 确认需求 → 2. 阅读相关模块现有代码 → 
3. 给出实现方案让我确认 → 4. 编写代码 + 测试 → 
5. 运行 pytest 验证 → 6. 更新文档
```

### 修复 Bug

```
1. 复现问题定位根因 → 2. 给出修复方案 →
3. 修复 + 添加回归测试 → 4. pytest 全量通过
```

### 代码审查

- 关注：类型安全、异常处理、边界条件、性能影响
- 检查：是否有对应测试、是否破坏现有 API 契约

---

## 🏗️ 架构原则（Claude 请牢记）

### 分层依赖规则

```
api/        ← 路由层，只做参数解析和响应返回
services/   ← 业务编排层
core/       ← 核心领域逻辑，无外部依赖
schemas/    ← Pydantic 数据模型，纯定义
```

- **严禁**: 下层模块直接导入上层模块（如 core 导入 api）
- **允许**: 上层模块导入相邻下层（api → services → core）

### 数据库

- SQLite WAL 模式，默认路径 `data/cost_control.db`
- 所有数据库操作通过 `src/core/database.py` 的 `get_db()`
- 敏感字段（API Key 等）在日志和响应中必须脱敏

### 配置

- YAML 配置：`config/settings.yaml` 和 `config/pricing.yaml`
- 环境变量覆盖：`COST_CONTROL_*` 前缀
- 敏感信息走 `.env` 文件，不硬编码

---

## 🧪 测试规范

```bash
pytest                    # 全量运行（~964 tests）
pytest tests/unit         # 单元测试（288）
pytest tests/integration  # 集成测试（131）
pytest -k "test_name"     # 单个测试
```

- 新功能必须附带测试
- Bug 修复必须附带回归测试
- 测试命名：`test_<功能>_<场景>_<预期>`（如 `test_budget_alert_when_over_threshold`）

---

## 🚀 常用命令速查

```bash
# 本地开发
python app.py                      # 启动 API + Dashboard
python app.py --api                # 仅启动 API（:8000）
python app.py --dashboard          # 仅启动 Dashboard（:8501）

# Docker
docker compose up api dashboard    # 容器启动
docker compose up --build          # 重新构建后启动

# 代码质量
ruff check src/                    # Lint 检查
mypy src/                          # 类型检查

# 数据
python app.py --analyze            # 运行分析引擎
python app.py --report             # 生成 PDF 报告
python app.py --status             # 查看项目状态
python scripts/seed_demo_data.py   # 填充演示数据
```

---

## 📂 重要文件索引

```
📁 AI-Cost-Control-Expert/
├── CLAUDE.md                    # ← 当前文件：协作指南
├── README.md                    # 项目总览
├── app.py                       # 统一启动入口
├── pyproject.toml               # 项目元数据 + 工具配置
├── docker-compose.yml           # Docker 编排
│
├── .omc/
│   ├── plans/                   # PRD、架构设计、实现计划
│   │   ├── prd-产品需求.md
│   │   ├── architecture-项目结构.md
│   │   └── 实现计划-任务清单.md
│   ├── postmortems/             # 事后复盘
│   ├── research/                # 调研报告
│   └── logs/                    # 文档健康度报告
│
├── docs/
│   └── guides/                  # 操作指南、最佳实践
│
├── config/
│   ├── settings.yaml            # 运行时配置
│   └── pricing.yaml             # 模型定价配置
│
├── src/
│   ├── api/          (README.md) # FastAPI 路由（20 个域）
│   ├── core/         (README.md) # 核心基础设施
│   ├── dashboard/    (README.md) # Streamlit 仪表盘
│   ├── analysis/     (README.md) # 成本分析引擎
│   ├── services/     (README.md) # 业务服务层
│   ├── data/         (README.md) # 数据访问层
│   ├── monitoring/   (README.md) # 可观测性
│   ├── schemas/      (README.md) # Pydantic 模型
│   ├── agent/        (README.md) # 优化代理
│   ├── llm/          (README.md) # LLM 集成
│   ├── report/       (README.md) # 报告生成
│   ├── scheduler/    (README.md) # 定时任务
│   └── utils/        (README.md) # 工具函数
│
├── tests/                       # 测试套件
└── data/                        # 运行时数据（gitignored）
```

---

## 💡 对 Claude 的行为要求

1. **修改前先读** — 动文件之前先 `Read` 该文件和相关模块
2. **小步提交** — 每个改动有明确意图，不混入无关修改
3. **测试护航** — 任何代码变更后运行 `pytest` 验证不破坏现有功能
4. **告知风险** — 如果某个改动可能影响现有 API 或数据兼容性，提前说明
5. **保持风格** — 遵循项目已有的代码风格（类型注解、错误处理、命名规范）
6. **中文沟通** — 用中文解释技术方案和思路
7. **先方案后代码** — 涉及架构调整或多文件修改时，先给方案让我确认

---

> *最后更新：2026-06-17*
> *本文件与项目共同演进，随需求变化持续更新。*
