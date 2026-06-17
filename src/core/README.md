# Core — 核心基础设施

核心领域逻辑，无外部模块依赖。提供数据库、安全、缓存、配置等基础能力。

## 模块

| 文件 | 功能 |
|------|------|
| `database.py` | SQLite 数据库连接管理（WAL 模式） |
| `security.py` | JWT 认证、密钥管理、令牌黑名单 |
| `cache.py` | 内存缓存（TTL/LRU） |
| `cost_calculator.py` | 成本计算引擎 |
| `pricing_config.py` | 模型定价配置 |
| `token_counter.py` | Token 计数 |
| `models.py` | ORM 基础模型 |
| `exceptions.py` | 核心异常定义 |
| `permissions.py` | RBAC 权限系统 |
| `rate_limiter.py` | 请求限流 |
| `audit.py` | 审计日志 |
| `config_encryption.py` | 配置敏感字段加密 |
| `structured_logging.py` | 结构化日志（JSON 格式） |
| `log_export.py` | 日志导出（Loki/ELK） |
| `query_analyzer.py` | 查询分析 |
| `data_retention.py` | 数据保留策略 |
| `settings_models.py` | 动态设置模型 |
| `settings_service.py` | 动态设置服务（热重载） |
| `settings_history.py` | 设置历史版本管理 |

## 依赖规则

core 层不依赖 api、services、dashboard 等上层模块。只依赖 schemas 和 utils。
