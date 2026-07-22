"""企业级配置中心 — 统一 SettingsService，支持热重载。

从磁盘加载 YAML 配置，合并环境特定覆盖，应用 ``COST_CONTROL_*`` 环境变量，
解密 ``!enc:`` 前缀的敏感值，并将解析后的字典缓存在内存中以实现零 IO 访问。

Hot-reload is powered by ``watchfiles`` and can be disabled via
``COST_CONTROL_HOT_RELOAD=false``.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from src.core.config_encryption import decrypt_dict, mask_dict
from src.core.settings_history import SettingsHistory

logger = logging.getLogger("cost_control.settings")

_DEFAULT_BASE_DIR = Path(__file__).parent.parent.parent / "config"
_ENV_KEY = "COST_CONTROL_ENV"
_HOT_RELOAD_KEY = "COST_CONTROL_HOT_RELOAD"

# ── 已知配置段白名单（防止二进制垃圾数据被写入 YAML）──────────────────────
_KNOWN_SECTIONS = frozenset({
    "database", "ollama", "deepseek_api", "model_router",
    "hooks", "optimization", "dashboard", "logging", "budgets",
    "notifications", "advanced_analytics", "api", "cache", "auth",
    "organizations", "scheduled_reports", "agent", "rca", "monitoring",
    "license",  # Phase 13: License Key
})


class SettingsService:
    """Unified configuration access with hot-reload, versioning, and encryption.

    Typical usage::

        service = SettingsService(env="prod", base_path=Path("config"))
        await service.initialize()          # first load + start watcher
        db_cfg = service.get("database")
        all_cfg = service.get_all()
        await service.shutdown()            # stop watcher
    """

    def __init__(
        self,
        env: str | None = None,
        base_path: str | Path | None = None,
        db=None,
    ) -> None:
        self._env = env or os.environ.get(_ENV_KEY, "dev")
        self._base_path = Path(base_path) if base_path else _DEFAULT_BASE_DIR
        self._db = db
        self._history: SettingsHistory | None = None

        # resolved state
        self._config: dict = {}
        self._base_raw: dict = {}
        self._env_raw: dict = {}
        self._config_hash: str = ""
        self._loaded_at: str = ""

        # hot-reload
        self._hot_reload_enabled = os.environ.get(_HOT_RELOAD_KEY, "true").lower() not in ("0", "false", "no")
        self._watcher_task: asyncio.Task | None = None
        self._subscribers: list[Callable[[str, dict], None]] = []
        self._debounce_seconds: float = 3.0
        self._reload_lock = asyncio.Lock()

    # ---- properties ----------------------------------------------------------

    @property
    def env(self) -> str:
        return self._env

    @property
    def loaded_at(self) -> str:
        return self._loaded_at

    @property
    def config_hash(self) -> str:
        return self._config_hash

    # ---- lifecycle -----------------------------------------------------------

    async def initialize(self) -> None:
        """First load, init version history, and start the file watcher."""
        self._load_from_disk()
        history = self._ensure_history()
        if history is not None:
            history.save(self._config, self._env, comment="Initial load")
        if self._hot_reload_enabled:
            self._watcher_task = asyncio.create_task(self._watch_loop())
            logger.info("热重载监视器已启动：%s", self._base_path)

    async def shutdown(self) -> None:
        """Stop the file watcher task."""
        if self._watcher_task is not None:
            self._watcher_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._watcher_task
            self._watcher_task = None
            logger.info("热重载监视器已停止")

    # ---- public accessors ----------------------------------------------------

    def get(self, section: str, default: dict | None = None) -> dict:
        """Return a config section dict with defaults applied.

        Example::

            db_cfg = service.get("database", {"path": "data/db.sqlite"})
        """
        resolved = default or {}
        section_data = self._config.get(section, {})
        if isinstance(section_data, dict):
            resolved = {**resolved, **section_data}
        return resolved

    def get_all(self) -> dict:
        """Return the full merged configuration dict."""
        return dict(self._config)

    def get_masked(self) -> dict:
        """Return full config with encrypted values replaced by ``"***"``."""
        return mask_dict(self._config)

    # ---- reload --------------------------------------------------------------

    async def reload(self) -> dict:
        """Force a reload from disk, compare, persist version, notify subscribers.

        Returns a summary dict with ``changes_detected`` and ``sections_changed``.
        """
        async with self._reload_lock:
            old_hash = self._config_hash
            old_config = self._config

            self._load_from_disk()
            new_hash = self._config_hash

            sections_changed: list[str] = []
            if new_hash != old_hash:
                all_keys = set(old_config.keys()) | set(self._config.keys())
                for key in sorted(all_keys):
                    if json.dumps(old_config.get(key), sort_keys=True, default=str) != \
                       json.dumps(self._config.get(key), sort_keys=True, default=str):
                        sections_changed.append(key)

            if self._history is not None and sections_changed:
                self._history.save(self._config, self._env, comment=f"Auto-save: {len(sections_changed)} sections")

            if sections_changed:
                logger.info("配置已重新加载 -- %d 个段发生变更：%s", len(sections_changed), sections_changed)
                for section in sections_changed:
                    self._notify(section, self._config.get(section, {}))

            return {
                "changes_detected": len(sections_changed) > 0,
                "sections_changed": sections_changed,
                "previous_hash": old_hash,
                "current_hash": new_hash,
            }

    # ---- version management --------------------------------------------------

    def _ensure_history(self) -> SettingsHistory | None:
        """Lazily create SettingsHistory from self._db if not already set."""
        if self._history is None and self._db is not None:
            self._history = SettingsHistory(self._db)
        return self._history

    async def save_version(self, comment: str = "", created_by: str = "api") -> int:
        """Explicitly persist a version snapshot. Returns version id or -1."""
        history = self._ensure_history()
        if history is None:
            logger.warning("未配置数据库，版本未保存")
            return -1
        return history.save(self._config, self._env, comment=comment, created_by=created_by)

    async def list_versions(self, limit: int = 20) -> list:
        """Return recent version history entries."""
        history = self._ensure_history()
        if history is None:
            return []
        return history.list(env=self._env, limit=limit)

    async def rollback(self, version_id: int) -> dict:
        """Roll back to a specific version.

        Writes the stored config back to the env-specific YAML file and
        triggers a reload. Returns a result dict with ``success`` and
        ``sections_changed``.
        """
        history = self._ensure_history()
        if history is None:
            return {"success": False, "message": "Version history not available (no database)"}

        result = history.rollback(version_id)
        if result is None:
            return {"success": False, "message": f"Version {version_id} not found"}

        # 验证并原子写入 env-specific YAML 文件
        self._validate_sections(result.changes, source=f"rollback:{version_id}")
        env_file = self._base_path / f"settings.{self._env}.yaml"
        try:
            env_file.parent.mkdir(parents=True, exist_ok=True)
            self._atomic_write(env_file, result.changes)
        except OSError as exc:
            logger.exception("写入回滚配置到 %s 失败", env_file)
            return {"success": False, "message": f"Failed to write config file: {exc}"}

        # Reload to pick up the restored config
        reload_summary = await self.reload()
        return {
            "success": True,
            "version_id": version_id,
            "previous_hash": result.reverted_from,
            "current_hash": self._config_hash,
            "sections_changed": reload_summary["sections_changed"],
            "message": f"Rolled back to version {version_id}",
        }

    async def update_section(self, section: str, data: dict) -> dict:
        """Update a single config section and persist to the env-specific YAML file.

        Deep-merges *data* into the current config at *section*, writes the full
        merged config to ``settings.{env}.yaml``, then triggers a reload so the
        base + env + env-var + decrypt pipeline re-resolves everything.

        Returns a dict with ``success``, ``config_hash``, and ``message``.
        """
        # 1. Deep-merge under lock, then release before reload to avoid deadlock
        async with self._reload_lock:
            current_section = self._config.get(section, {})
            if isinstance(current_section, dict) and isinstance(data, dict):
                # Strip masked values so "***" doesn't overwrite encrypted secrets
                clean_data = {
                    k: v for k, v in data.items()
                    if v != "***"
                }
                merged_section = self._deep_merge(current_section, clean_data)
            else:
                merged_section = data

            # 2. Build the full config with the updated section
            full_config = dict(self._config)
            full_config[section] = merged_section

            # 3. 验证段名并原子写入 env-specific YAML 文件
            self._validate_sections(full_config, source=f"update_section:{section}")
            env_file = self._base_path / f"settings.{self._env}.yaml"
            try:
                env_file.parent.mkdir(parents=True, exist_ok=True)
                self._atomic_write(env_file, full_config)
            except OSError as exc:
                logger.exception("写入配置更新到 %s 失败", env_file)
                return {
                    "success": False,
                    "config_hash": self._config_hash,
                    "message": f"Failed to write config file: {exc}",
                }

            # Update env_raw so overlay semantics stay correct
            if isinstance(self._env_raw, dict):
                self._env_raw[section] = merged_section

        # 4. Reload OUTSIDE the lock to avoid deadlock (reload acquires its own lock)
        await self.reload()
        return {
            "success": True,
            "config_hash": self._config_hash,
            "message": f"Section '{section}' updated",
        }

    # ---- subscription --------------------------------------------------------

    def subscribe(self, callback: Callable[[str, dict], None]) -> None:
        """Register *callback* to be called on each changed section after reload.

        Callback signature: ``callback(section_name: str, new_value: dict) -> None``.
        """
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[str, dict], None]) -> None:
        """Remove a previously registered callback."""
        with contextlib.suppress(ValueError):
            self._subscribers.remove(callback)

    # ---- internal ------------------------------------------------------------

    def _load_from_disk(self) -> None:
        """Read base + env YAML files, merge, apply env overrides, decrypt."""
        base_path = self._base_path / "settings.yaml"
        env_path = self._base_path / f"settings.{self._env}.yaml"

        # Base config
        base_data: dict = {}
        if base_path.exists():
            with open(base_path, encoding="utf-8") as f:
                base_data = yaml.safe_load(f) or {}

        # Environment overlay — 过滤掉未知段名以防止二进制垃圾污染
        env_raw: dict = {}
        if env_path.exists():
            with open(env_path, encoding="utf-8") as f:
                env_raw = yaml.safe_load(f) or {}
        env_data = {
            k: v for k, v in env_raw.items()
            if k in _KNOWN_SECTIONS
        }
        if len(env_data) != len(env_raw):
            unknown_keys = set(env_raw.keys()) - set(env_data.keys())
            logger.warning(
                "settings.%s.yaml 包含 %d 个未知段已过滤: %s",
                self._env, len(unknown_keys), sorted(unknown_keys),
            )

        # Merge: env overrides base
        merged = self._deep_merge(base_data, env_data)

        # Environment variable overrides (highest priority)
        merged = self._apply_env_overrides(merged)

        # Decrypt !enc: values
        merged = decrypt_dict(merged)

        self._base_raw = base_data
        self._env_raw = env_data
        self._config = merged
        self._config_hash = hashlib.sha256(
            json.dumps(merged, sort_keys=True, default=str).encode()
        ).hexdigest()[:12]
        self._loaded_at = datetime.now(UTC).isoformat()

    async def _watch_loop(self) -> None:
        """Background task: watch config YAML files and trigger reload on change."""
        try:
            from watchfiles import awatch
        except ImportError:
            logger.warning("watchfiles 未安装，热重载已禁用")
            return

        try:
            async for changes in awatch(self._base_path, stop_event=asyncio.Event()):
                yaml_changes = [c for c in changes if str(c[1]).endswith((".yaml", ".yml"))]
                if not yaml_changes:
                    continue
                # Debounce: wait for quiet period
                await asyncio.sleep(self._debounce_seconds)
                logger.debug("检测到配置文件变更：%s", [c[1] for c in yaml_changes])
                await self.reload()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("配置文件监视器错误，热重载可能已过期")

    def _notify(self, section: str, value: dict) -> None:
        """Call all registered subscribers for a changed section."""
        for cb in self._subscribers:
            try:
                cb(section, value)
            except Exception:
                logger.exception("配置订阅者 %s 对段 %s 失败", cb, section)

    # ---- static helpers ------------------------------------------------------

    @staticmethod
    def _atomic_write(file_path: Path, data: dict) -> None:
        """原子写入 YAML：先写临时文件，成功后再 rename。

        防止进程崩溃或磁盘满时产生损坏的半截文件。
        """
        tmp_path = file_path.with_suffix(file_path.suffix + ".tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                yaml.safe_dump(
                    data, f,
                    default_flow_style=False,
                    allow_unicode=True,
                    sort_keys=False,
                )
            tmp_path.replace(file_path)
        except Exception:
            # 清理临时文件，避免残留
            with contextlib.suppress(OSError):
                tmp_path.unlink(missing_ok=True)
            raise

    @staticmethod
    def _validate_sections(data: dict, *, source: str = "unknown") -> None:
        """验证配置段名是否均为已知段，拒绝包含乱码键的写入。

        如果发现未知段，记录警告但不阻止写入——这允许未来新增配置段。
        真正的防护在 _load_from_disk 中：加载后过滤掉非白名单段。
        """
        unknown = {k for k in data if k not in _KNOWN_SECTIONS}
        if unknown:
            logger.warning(
                "配置文件写入包含未知段 (source=%s): %s — 将在下次加载时过滤",
                source, sorted(unknown),
            )

    @staticmethod
    def _deep_merge(base: dict, override: dict) -> dict:
        """Recursively merge *override* into *base*."""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = SettingsService._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    @staticmethod
    def _apply_env_overrides(settings: dict) -> dict:
        """Override settings from COST_CONTROL_* environment variables."""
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
        }
        for env_key, path in overrides.items():
            value: Any = os.environ.get(env_key)
            if value is not None:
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


# ---- module-level singleton --------------------------------------------------

_settings_service: SettingsService | None = None


def get_settings_service() -> SettingsService:
    """Return the module-level SettingsService singleton.

    Raises RuntimeError if not yet initialised — call ``init_settings_service()``
    first during application startup.
    """
    if _settings_service is None:
        raise RuntimeError("SettingsService not initialized. Call init_settings_service() during startup.")
    return _settings_service


def init_settings_service(
    env: str | None = None,
    base_path: str | Path | None = None,
    db=None,
) -> SettingsService:
    """Create and store the SettingsService singleton. Idempotent."""
    global _settings_service
    if _settings_service is None:
        _settings_service = SettingsService(env=env, base_path=base_path, db=db)
    return _settings_service


def reset_settings_service() -> None:
    """Clear the singleton (used in tests)."""
    global _settings_service
    _settings_service = None
