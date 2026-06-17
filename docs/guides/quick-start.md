# AI Cost Control Expert — 快速启动指南

## 环境要求

- **Python** 3.12+ (推荐 3.14)
- **Node.js** 20+ (前端开发)
- **npm** 10+

## 一、后端启动

```bash
cd E:\developer\AI-Cost-Control-Expert

# 1. 创建虚拟环境 (首次)
python -m venv .venv
.venv\Scripts\activate    # Windows
# source .venv/bin/activate  # macOS/Linux

# 2. 安装依赖
pip install -e .
pip install -e ".[dev]"

# 3. 初始化数据库 + 演示数据
python scripts/seed_demo_data.py

# 4. 启动 API 服务
python app.py --api
# API 文档: http://localhost:8000/docs
# Swagger UI 使用 Apple 浅色主题

# 5. (可选) 同时启动 Dashboard
python app.py --api --dashboard
# Dashboard: http://localhost:8501

# 6. (可选) 启动 Docker 版本
docker compose up api dashboard
```

## 二、前端启动

```bash
cd E:\developer\AI-Cost-Control-Expert\frontend

# 1. 安装依赖 (首次)
npm install

# 2. 启动开发服务器
npm run dev
# 前端: http://localhost:5173
# 确保后端 API 在 :8000 运行

# 3. 生产构建
npm run build
# 输出: frontend/dist/
```

## 三、运行测试

```bash
# 后端全量测试 (433 tests)
pytest

# 分类运行
pytest tests/unit          # 单元测试 (288)
pytest tests/integration   # 集成测试 (131)
pytest -k "test_name"      # 单个测试

# 代码质量
ruff check src/            # Lint 检查
mypy src/                  # 类型检查

# 前端类型检查
cd frontend && npx tsc --noEmit
```

## 四、实用命令

```bash
# 查看项目状态
python app.py --status

# 运行分析引擎
python app.py --analyze

# 生成 PDF 报告
python app.py --report

# 一键清理所有缓存 (Windows)
start clear_cache.bat

# 一键无缓存启动 (Windows)
start start.bat
```

## 五、项目配置

| 配置项 | 环境变量 | 默认值 |
|--------|---------|--------|
| API 端口 | `COST_CONTROL_API_PORT` | 8000 |
| Dashboard 端口 | `COST_CONTROL_DASHBOARD_PORT` | 8501 |
| 数据库路径 | `COST_CONTROL_DB_PATH` | data/cost_control.db |
| 日志级别 | `COST_CONTROL_LOG_LEVEL` | INFO |

配置文件: `config/settings.yaml` (dev/staging/prod 覆盖)

## 六、前端开发注意事项

1. **API 字段名对齐**: 后端 Pydantic 模型用 `snake_case`，前端直接使用相同字段名访问 JSON
2. **国际化**: 新增文本需同时更新 `src/i18n/locales/zh.json` 和 `en.json`
3. **Glass UI**: 使用 `glass-surface` CSS 类 + CSS 变量 (`--glass-bg`, `--glass-border` 等)
4. **数据请求**: 统一使用 TanStack Query `useQuery` + `useMutation`
5. **主题**: Apple 浅色主题，CSS 变量定义在 `src/index.css`
