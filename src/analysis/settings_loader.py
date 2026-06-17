"""加载和访问 settings.yaml 配置。

通过 python-dotenv 加载 .env，然后将 settings.yaml 与 COST_CONTROL_*
环境变量覆盖合并。提供按节访问器和 validate_config() 入口点，
在缺少关键值时快速失败。
"""

import os
from pathlib import Path
from typing import Any

import yaml

_PROJECT_ROOT = Path(__file__).parent.parent.parent
_DEFAULT_SETTINGS_PATH = _PROJECT_ROOT / "config" / "settings.yaml"
_DOTENV_LOADED = False


def _ensure_dotenv() -> None:
    """Load .env from the project root once per process."""
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return
    try:
        from dotenv import load_dotenv
        env_path = _PROJECT_ROOT / ".env"
        load_dotenv(env_path, override=False)
    except ImportError:
        pass
    _DOTENV_LOADED = True


def load_settings(path: str | None = None) -> dict:
    """Load the full settings.yaml file as a dict.

    When the SettingsService singleton is active, delegates to it so that
    in-memory caching, encryption, and multi-env merging take effect.
    Otherwise falls back to direct file reading (backward compat).
    """
    _ensure_dotenv()

    # Prefer the enterprise SettingsService singleton
    try:
        from src.core.settings_service import get_settings_service
        return get_settings_service().get_all()
    except RuntimeError:
        pass  # Singleton not initialised yet — fall back to file-based

    settings_path = path or os.environ.get(
        "COST_CONTROL_SETTINGS_PATH", str(_DEFAULT_SETTINGS_PATH)
    )
    with open(settings_path, encoding="utf-8") as f:
        settings = yaml.safe_load(f) or {}
    return _apply_env_overrides(settings)


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base dict, preserving base defaults."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _apply_env_overrides(settings: dict) -> dict:
    """Override settings from COST_CONTROL_* environment variables.

    Tuple values are path segments: ``("section", "key")`` or
    ``("section", "subsection", "key")`` for nested dicts.
    """
    overrides = {
        "DATABASE_URL": ("database", "url"),
        "COST_CONTROL_DB_PATH": ("database", "path"),
        "COST_CONTROL_LOG_FILE": ("logging", "file"),
        "COST_CONTROL_LOG_LEVEL": ("logging", "level"),
        "COST_CONTROL_API_HOST": ("api", "host"),
        "COST_CONTROL_API_PORT": ("api", "port"),
        "COST_CONTROL_DASHBOARD_PORT": ("dashboard", "port"),
        "COST_CONTROL_OLLAMA_HOST": ("ollama", "host"),
        "COST_CONTROL_REDIS_URL": ("cache", "l2", "url"),
        "COST_CONTROL_REDIS_PASSWORD": ("cache", "l2", "password"),
        "COST_CONTROL_SENTRY_DSN": ("monitoring", "sentry", "dsn"),
        "COST_CONTROL_PROMETHEUS_PORT": ("monitoring", "prometheus", "metrics_port"),
    }
    for env_key, path in overrides.items():
        value: Any = os.environ.get(env_key)
        if value is not None:
            # Walk into nested dicts to reach the leaf
            target = settings
            for segment in path[:-1]:
                target = target.setdefault(segment, {})
            key = path[-1]
            existing = target.get(key)
            if isinstance(existing, bool):
                value = value.lower() in ("1", "true", "yes")
            elif isinstance(existing, int):
                value = int(value)
            elif isinstance(existing, float):
                value = float(value)
            target[key] = value
    return settings


def get_optimization_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("optimization", { "anomaly_zscore_threshold": 2.5, "learning_window_days": 30, "auto_apply_threshold": 0.8, })
    return result


def get_model_router_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("model_router", { "local_threshold": 0.30, "flash_threshold": 0.70, "conservative_mode": False, })
    return result


def get_dashboard_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("dashboard", { "host": "localhost", "port": 8501, "theme": "light", "refresh_interval_seconds": 60, })
    return result


def get_ollama_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("ollama", { "host": "http://localhost:11434", "model": "deepseek-8b", "timeout": 60, })
    return result


def get_deepseek_api_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("deepseek_api", { "base_url": "https://api.deepseek.com", "api_key_env": "DEEPSEEK_API_KEY", "timeout": 120, })
    return result


def get_auto_report_config(path: str | None = None) -> dict[str, Any]:
    settings = load_settings(path)
    hooks: dict[str, Any] = settings.get("hooks", {})
    result: dict[str, Any] = hooks.get("session_end", {
        "auto_report_every_n_sessions": 10,
    })
    return result


def get_database_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("database", { "url": "", "path": "data/cost_control.db", "wal_mode": True, "busy_timeout_ms": 30000, "pool_size": 5, "pool_pre_ping": True, "echo_sql": False, })
    return result


def get_logging_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("logging", { "level": "INFO", "file": "data/cost_control.log", "max_size_mb": 10, "backup_count": 3, })
    return result


def get_budgets_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("budgets", { "default_monthly_limit_rmb": 100.0, "default_warning_pct": 80.0, "default_critical_pct": 100.0, "auto_create_global_budget": True, "check_on_every_session": True, "alert_cooldown_minutes": 60, })
    return result


def get_advanced_analytics_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("advanced_analytics", { "forecast_window_days": 30, "period_comparison": {"default_period": "week"}, "anomaly_detection": { "methods": ["zscore", "iqr", "moving_avg"], "ensemble_min_methods": 2, }, "cost_attribution": {"top_n_dimensions": 10}, })
    return result


def get_scheduled_reports_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    defaults = {"enabled": False, "jobs": []}
    raw = settings.get("scheduled_reports", {})
    defaults.update(raw)
    defaults["jobs"] = raw.get("jobs", [])
    return defaults


def get_cache_config(path: str | None = None) -> dict:
    """Load the cache section from settings.yaml with nested defaults."""
    settings = load_settings(path)
    defaults: dict = {
        "enabled": True,
        "l1": {"max_size": 1024, "default_ttl_seconds": 300},
        "l2": {
            "enabled": True,
            "url": "",
            "host": "localhost",
            "port": 6379,
            "db": 0,
            "password": "",
            "ssl": False,
            "default_ttl_seconds": 3600,
            "connection_pool_size": 10,
            "connection_timeout_seconds": 5,
            "socket_keepalive": True,
            "retry_max_attempts": 3,
        },
        "warmup": {"enabled": True, "keys": []},
        "monitoring": {
            "slow_threshold_ms": 100,
            "hit_rate_alert_threshold": 0.5,
            "latency_window_size": 1000,
        },
    }
    raw = settings.get("cache", {})
    return _deep_merge(defaults, raw)


VALID_LLM_PROVIDERS = frozenset({"ollama", "deepseek"})


def get_agent_config(path: str | None = None) -> dict:
    """加载 agent (Optimization Agent) 配置段，带默认值。"""
    settings = load_settings(path)
    defaults: dict = {
        "auto_approve_threshold": 0.85,
        "max_actions_per_plan": 10,
        "llm": {
            "enabled": True,
            "default_provider": "ollama",
            "max_context_tokens": 4000,
        },
    }
    raw = settings.get("agent", {})
    return _deep_merge(defaults, raw)


def get_rca_config(path: str | None = None) -> dict:
    """加载 rca (Root Cause Analysis) 配置段，带默认值。"""
    settings = load_settings(path)
    defaults: dict = {
        "lookback_days": 14,
        "min_confidence_auto": 0.6,
        "max_sessions_per_analysis": 10,
        "llm": {
            "enabled": True,
            "default_provider": "ollama",
            "confidence_boost": 0.15,
            "max_context_tokens": 3000,
        },
    }
    raw = settings.get("rca", {})
    return _deep_merge(defaults, raw)


def get_monitoring_config(path: str | None = None) -> dict[str, Any]:
    """加载 monitoring 配置段，带嵌套默认值。

    用于 API 启动时的 Prometheus / Sentry 初始化。
    """
    settings: dict[str, Any] = load_settings(path)
    defaults: dict[str, Any] = {
        "prometheus": {"enabled": True, "metrics_port": 9090},
        "grafana": {"dashboard_dir": "config/grafana/dashboards/"},
        "sentry": {
            "enabled": False,
            "dsn": "",
            "traces_sample_rate": 0.1,
            "profiles_sample_rate": 0.1,
            "environment": "development",
        },
    }
    raw: dict[str, Any] = settings.get("monitoring", {})
    return _deep_merge(defaults, raw)


def get_notifications_config(path: str | None = None) -> dict:
    settings = load_settings(path)
    result: dict[str, Any] = settings.get("notifications", { "console": {"enabled": True, "min_level": "warning"}, "slack": {"enabled": False, "webhook_url_env": "SLACK_WEBHOOK_URL", "channel": "#cost-alerts", "bot_name": "Cost Control Bot", "min_level": "critical"}, "email": {"enabled": False, "smtp_host": "smtp.example.com", "smtp_port": 587, "smtp_use_tls": True, "username_env": "COST_ALERT_EMAIL_USER", "password_env": "COST_ALERT_EMAIL_PASS", "from_addr": "cost-alerts@example.com", "to_addrs": "admin@example.com", "min_level": "critical"}, "daily_spike": {"enabled": True, "threshold_multiplier": 3.0, "lookback_days": 7}, })
    return result


# ── Startup validation ──────────────────────────────────────────────────────


def validate_config(path: str | None = None) -> list[str]:
    """Validate critical config on startup. Returns a list of warnings.

    Call this at application entry points (API, dashboard, CLI) to fail
    early when required environment variables are missing.

    Returns:
        List of warning strings. Empty list means all checks passed.
    """
    warnings: list[str] = []
    settings = load_settings(path)

    # DeepSeek API key
    api_cfg = settings.get("deepseek_api", {})
    api_key_env = api_cfg.get("api_key_env", "DEEPSEEK_API_KEY")
    if not os.environ.get(api_key_env):
        warnings.append(
            f"Missing {api_key_env} environment variable. "
            "API cost tracking for DeepSeek models will fail. "
            "Set it in .env or your environment."
        )

    # Slack webhook (only if Slack notifications enabled)
    notif = settings.get("notifications", {})
    slack_cfg = notif.get("slack", {})
    if slack_cfg.get("enabled"):
        webhook_env = slack_cfg.get("webhook_url_env", "SLACK_WEBHOOK_URL")
        if not os.environ.get(webhook_env):
            warnings.append(
                f"Slack notifications enabled but {webhook_env} is not set."
            )

    # Email credentials (only if email notifications enabled)
    email_cfg = notif.get("email", {})
    if email_cfg.get("enabled"):
        user_env = email_cfg.get("username_env", "COST_ALERT_EMAIL_USER")
        pass_env = email_cfg.get("password_env", "COST_ALERT_EMAIL_PASS")
        if not os.environ.get(user_env):
            warnings.append(
                f"Email notifications enabled but {user_env} is not set."
            )
        if not os.environ.get(pass_env):
            warnings.append(
                f"Email notifications enabled but {pass_env} is not set."
            )

    # Sentry DSN 缺失但启用了 Sentry
    mon_cfg: dict[str, Any] = settings.get("monitoring", {})
    sentry_cfg: dict[str, Any] = mon_cfg.get("sentry", {})
    if sentry_cfg.get("enabled") and not sentry_cfg.get("dsn"):
        warnings.append(
            "Sentry error tracking is enabled but Sentry DSN is empty. "
            "Set COST_CONTROL_SENTRY_DSN or monitoring.sentry.dsn in settings.yaml."
        )

    # Database path writable
    db_cfg = settings.get("database", {})
    db_path = _PROJECT_ROOT / db_cfg.get("path", "data/cost_control.db")
    if db_path.exists() and not os.access(db_path, os.R_OK | os.W_OK):
        warnings.append(f"Database file not readable/writable: {db_path}")

    return warnings
