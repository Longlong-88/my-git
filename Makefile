# AI 成本控制专家 — Makefile
# ============================================================================
# 常用开发命令。运行 `make help` 查看可用目标。

.PHONY: help install dev api dashboard test test-unit test-integration \
        test-frontend lint format typecheck build clean seed analyze \
        migrate docker-build docker-up check all

PYTHON := python
APP_FILE := app.py
FRONTEND_DIR := frontend

help: ## 显示此帮助信息
	@echo "AI 成本控制专家 — 开发命令"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| sort \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

# ── 环境安装 ──────────────────────────────────────────────────────────────────

install: ## 安装所有依赖（Python + 前端）
	$(PYTHON) -m pip install -e ".[dev]"
	cd $(FRONTEND_DIR) && npm ci

# ── 开发 ──────────────────────────────────────────────────────────────────────

dev: ## 启动 API 服务器 + 仪表盘（默认）
	$(PYTHON) $(APP_FILE)

api: ## 仅启动 API 服务器（端口 8000）
	$(PYTHON) $(APP_FILE) --api

dashboard: ## 仅启动 Streamlit 仪表盘（端口 8501）
	$(PYTHON) $(APP_FILE) --dashboard

# ── 测试 ──────────────────────────────────────────────────────────────────────

test: ## 运行全量测试（单元 + 集成）
	$(PYTHON) -m pytest tests/ -v

test-unit: ## 仅运行单元测试
	$(PYTHON) -m pytest tests/unit/ -v

test-integration: ## 仅运行集成测试
	$(PYTHON) -m pytest tests/integration/ -v

test-frontend: ## 运行前端测试套件
	cd $(FRONTEND_DIR) && npm test

# ── 代码质量 ──────────────────────────────────────────────────────────────────

lint: ## 运行 ruff 代码检查
	$(PYTHON) -m ruff check src/

format: ## 运行 ruff 格式化（原地修改）
	$(PYTHON) -m ruff format src/

format-check: ## 检查格式化但不应用更改
	$(PYTHON) -m ruff format --check src/

typecheck: ## 运行 mypy 类型检查
	$(PYTHON) -m mypy src/

check: lint format-check typecheck ## 运行所有代码质量检查（lint + format + mypy）

# ── 构建 ──────────────────────────────────────────────────────────────────────

build: ## 构建前端生产版本
	cd $(FRONTEND_DIR) && npm run build

# ── 数据与分析 ────────────────────────────────────────────────────────────────

seed: ## 填充演示数据到数据库
	$(PYTHON) scripts/seed_demo_data.py

analyze: ## 运行分析引擎
	$(PYTHON) $(APP_FILE) --analyze

report: ## 生成 PDF 报告
	$(PYTHON) $(APP_FILE) --report

migrate: ## 运行数据库迁移到最新版本
	$(PYTHON) $(APP_FILE) --migrate

migrate-check: ## 检查待处理的数据库迁移
	$(PYTHON) $(APP_FILE) --migrate-check

# ── Docker ───────────────────────────────────────────────────────────────────

docker-build: ## 构建 Docker 镜像
	docker compose build

docker-up: ## 通过 Docker Compose 启动所有服务
	docker compose up api dashboard

docker-all: ## 启动所有服务 + 分析器
	docker compose up

docker-down: ## 停止所有 Docker 服务
	docker compose down

# ── 维护 ──────────────────────────────────────────────────────────────────────

clean: ## 清理构建产物和缓存
	rm -rf __pycache__ .pytest_cache .mypy_cache .ruff_cache
	rm -rf $(FRONTEND_DIR)/dist $(FRONTEND_DIR)/node_modules/.vite
	rm -rf htmlcov coverage.xml .coverage
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

reset-db: ## 重置数据库（删除 + 重新迁移 + 播种数据）
	rm -f data/cost_control.db
	$(PYTHON) $(APP_FILE) --migrate
	$(PYTHON) scripts/seed_demo_data.py

status: ## 显示项目状态（数据库、配置、定价）
	$(PYTHON) $(APP_FILE) --status

all: check test build ## 完整 CI 流水线（检查 + 测试 + 构建）
