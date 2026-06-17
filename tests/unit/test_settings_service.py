"""Unit tests for the enterprise Settings Service.

Covers: encryption, config loading, multi-environment merging, hot-reload,
version history, rollback, backward compatibility, and edge cases.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from src.core.config_encryption import (
    decrypt,
    decrypt_dict,
    encrypt,
    generate_key,
    is_encrypted,
    mask_dict,
    mask_encrypted,
)
from src.core.settings_models import RollbackResult, SettingsVersion

# ============================================================================
# ConfigEncryption tests
# ============================================================================


class TestConfigEncryption:
    """Fernet encryption / decryption with !enc: prefix protocol."""

    def test_generate_key_is_base64(self):
        key = generate_key()
        assert isinstance(key, str)
        assert len(key) > 32
        # Should be valid base64
        import base64
        base64.urlsafe_b64decode(key + "==")

    def test_encrypt_returns_prefixed_string(self):
        result = encrypt("hello-world")
        assert result.startswith("!enc:")
        assert len(result) > len("!enc:")

    def test_encrypt_is_nondeterministic_but_both_decrypt(self):
        a = encrypt("secret")
        b = encrypt("secret")
        # Fernet includes a timestamp — ciphertexts differ
        assert a != b
        assert decrypt(a) == "secret"
        assert decrypt(b) == "secret"

    def test_decrypt_restores_original(self):
        cipher = encrypt("my-secret-value-123")
        plain = decrypt(cipher)
        assert plain == "my-secret-value-123"

    def test_decrypt_plaintext_passthrough(self):
        assert decrypt("plain-text") == "plain-text"
        assert decrypt("") == ""

    def test_is_encrypted_detects_prefix(self):
        assert is_encrypted("!enc:abc123") is True
        assert is_encrypted("plain") is False
        assert is_encrypted(42) is False
        assert is_encrypted(None) is False

    def test_mask_encrypted(self):
        assert mask_encrypted("!enc:secret") == "***"
        assert mask_encrypted("visible") == "visible"

    def test_decrypt_dict_recursive(self):
        cfg = {
            "db": {"password": encrypt("p@ss1")},
            "host": "localhost",
        }
        result = decrypt_dict(cfg)
        assert result["db"]["password"] == "p@ss1"
        assert result["host"] == "localhost"

    def test_mask_dict_recursive(self):
        cfg = {
            "db": {"password": encrypt("p@ss1")},
            "host": "localhost",
        }
        result = mask_dict(cfg)
        assert result["db"]["password"] == "***"
        assert result["host"] == "localhost"


# ============================================================================
# SettingsService — multi-env loading
# ============================================================================


class TestSettingsServiceMultiEnv:
    """Multi-environment YAML merging."""

    def test_loads_base_yaml(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        all_cfg = svc.get_all()
        assert isinstance(all_cfg, dict)
        assert "database" in all_cfg
        assert "api" in all_cfg

    def test_env_overlay_sets_dev_defaults(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        assert svc.env == "dev"
        db_cfg = svc.get("database")
        # Dev should have echo_sql = true
        assert db_cfg.get("echo_sql") is True

    def test_staging_env_loads_staging_file(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="staging")
        svc._load_from_disk()

        cache_cfg = svc.get("cache")
        l2 = cache_cfg.get("l2", {})
        assert l2.get("enabled") is True

    def test_prod_env_loads_prod_file(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="prod")
        svc._load_from_disk()

        notifications = svc.get("notifications")
        slack = notifications.get("slack", {})
        assert slack.get("enabled") is True

    def test_nonexistent_env_falls_back_to_base_only(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="ghost_env_xyz")
        svc._load_from_disk()
        # Should still work — just no env overlay
        assert "database" in svc.get_all()

    def test_get_with_default(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        result = svc.get("nonexistent_section", {"fallback": True})
        assert result == {"fallback": True}

    def test_get_all_is_copy(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        all1 = svc.get_all()
        all1["modified"] = "yes"
        assert "modified" not in svc.get_all()


# ============================================================================
# SettingsService — env var overrides
# ============================================================================


class TestEnvOverrides:
    """COST_CONTROL_* environment variables take highest priority."""

    def test_env_var_overrides_yaml_value(self, monkeypatch):
        from src.core.settings_service import SettingsService

        monkeypatch.setenv("COST_CONTROL_API_PORT", "9999")
        svc = SettingsService(env="dev")
        svc._load_from_disk()
        api_cfg = svc.get("api")
        assert api_cfg["port"] == 9999

    def test_env_var_bool_coercion(self, monkeypatch):
        from src.core.settings_service import SettingsService

        monkeypatch.setenv("COST_CONTROL_HOT_RELOAD", "true")
        svc = SettingsService(env="dev")
        svc._load_from_disk()
        assert svc._hot_reload_enabled is True

    def test_missing_env_var_does_not_override(self):
        from src.core.settings_service import SettingsService

        with mock.patch.dict(os.environ, {}, clear=True):
            svc = SettingsService(env="dev")
            svc._load_from_disk()
            api_cfg = svc.get("api")
            assert api_cfg["port"] == 8000  # YAML default

    def test_redis_url_three_level_override(self, monkeypatch):
        from src.core.settings_service import SettingsService

        monkeypatch.setenv("COST_CONTROL_REDIS_URL", "redis://custom:6380/1")
        svc = SettingsService(env="dev")
        svc._load_from_disk()
        cache_cfg = svc.get("cache")
        assert cache_cfg["l2"]["url"] == "redis://custom:6380/1"


# ============================================================================
# SettingsService — hot-reload
# ============================================================================


class TestHotReload:
    """Manual reload and change detection."""

    def test_reload_detects_no_change_when_files_unchanged(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        old_hash = svc.config_hash
        result = asyncio.run(svc.reload())
        assert result["changes_detected"] is False
        assert result["previous_hash"] == old_hash

    def test_force_reload_preserves_state(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        result = asyncio.run(svc.reload())
        assert result["previous_hash"] == svc.config_hash

    def test_hot_reload_disabled_via_env(self, monkeypatch):
        from src.core.settings_service import SettingsService

        monkeypatch.setenv("COST_CONTROL_HOT_RELOAD", "false")
        svc = SettingsService(env="dev")
        assert svc._hot_reload_enabled is False

    def test_hot_reload_enabled_by_default(self):
        from src.core.settings_service import SettingsService

        with mock.patch.dict(os.environ, {}, clear=True):
            svc = SettingsService(env="dev")
            assert svc._hot_reload_enabled is True

    def test_initialize_and_shutdown_no_watcher_when_disabled(self, monkeypatch):
        from src.core.settings_service import SettingsService

        monkeypatch.setenv("COST_CONTROL_HOT_RELOAD", "false")
        svc = SettingsService(env="dev")
        asyncio.run(svc.initialize())
        assert svc._watcher_task is None
        asyncio.run(svc.shutdown())


# ============================================================================
# SettingsService — subscription
# ============================================================================


class TestSubscription:
    """Callback subscription for config changes."""

    def test_subscribe_and_notify(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        received: list = []

        def _cb(section, value):
            received.append((section, value))

        svc.subscribe(_cb)
        svc._notify("database", {"path": "test.db"})
        assert len(received) == 1
        assert received[0][0] == "database"

    def test_unsubscribe(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        received: list = []

        def _cb(section, value):
            received.append(section)

        svc.subscribe(_cb)
        svc.unsubscribe(_cb)
        svc._notify("test", {})
        assert len(received) == 0

    def test_subscriber_error_does_not_break_others(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        good: list = []

        def _bad(section, value):
            raise RuntimeError("boom")

        def _good(section, value):
            good.append(section)

        svc.subscribe(_bad)
        svc.subscribe(_good)
        svc._notify("db", {})
        assert good == ["db"]


# ============================================================================
# SettingsVersion / RollbackResult models
# ============================================================================


class TestSettingsModels:
    """Pydantic-free internal models."""

    def test_settings_version_to_dict(self):
        v = SettingsVersion(
            id=1, env="dev", config_json='{"a": 1}',
            config_hash="abc123", created_at="2026-01-01T00:00:00",
            created_by="test", comment="test comment",
        )
        d = v.to_dict()
        assert d["id"] == 1
        assert d["env"] == "dev"
        assert d["config_hash"] == "abc123"
        assert "config_json" not in d  # Should NOT expose raw JSON

    def test_rollback_result_to_dict(self):
        r = RollbackResult(version_id=5, env="staging", changes={"db": {"path": "x"}}, reverted_from="oldhash")
        d = r.to_dict()
        assert d["version_id"] == 5
        assert d["env"] == "staging"
        assert d["changes"] == {"db": {"path": "x"}}


# ============================================================================
# Backward compatibility
# ============================================================================


class TestBackwardCompatibility:
    """Existing get_*_config() functions still work."""

    def test_load_settings_returns_dict(self):
        from src.analysis.settings_loader import load_settings
        result = load_settings()
        assert isinstance(result, dict)
        assert "database" in result

    def test_get_database_config(self):
        from src.analysis.settings_loader import get_database_config
        cfg = get_database_config()
        assert "path" in cfg
        assert "wal_mode" in cfg

    def test_get_optimization_config(self):
        from src.analysis.settings_loader import get_optimization_config
        cfg = get_optimization_config()
        assert "anomaly_zscore_threshold" in cfg

    def test_get_cache_config(self):
        from src.analysis.settings_loader import get_cache_config
        cfg = get_cache_config()
        assert "enabled" in cfg
        assert "l1" in cfg
        assert "l2" in cfg

    def test_get_notifications_config(self):
        from src.analysis.settings_loader import get_notifications_config
        cfg = get_notifications_config()
        assert "console" in cfg
        assert "slack" in cfg
        assert "email" in cfg


# ============================================================================
# SettingsHistory with temp database
# ============================================================================


class TestSettingsHistory:
    """Version history CRUD with a real temp database."""

    @pytest.fixture
    def db(self):
        from src.core.database import Database, reset_db
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db_path = tmp.name
        tmp.close()
        db = Database(db_path)
        yield db
        reset_db()
        with contextlib.suppress(PermissionError, OSError):
            Path(db_path).unlink(missing_ok=True)

    @pytest.fixture
    def history(self, db):
        from src.core.settings_history import SettingsHistory
        return SettingsHistory(db)

    def test_save_and_list(self, history):
        cfg = {"database": {"path": "test.db"}, "api": {"port": 8000}}
        vid = history.save(cfg, env="dev", comment="test save")
        assert vid > 0

        versions = history.list(env="dev")
        assert len(versions) >= 1
        assert versions[0].comment == "test save"

    def test_get_version_by_id(self, history):
        cfg = {"x": "y"}
        vid = history.save(cfg, env="dev", comment="get test")
        version = history.get(vid)
        assert version is not None
        assert version.env == "dev"
        loaded = json.loads(version.config_json)
        assert loaded["x"] == "y"

    def test_get_nonexistent_version(self, history):
        assert history.get(99999) is None

    def test_rollback_loads_config(self, history):
        cfg = {"database": {"path": "old.db"}, "api": {"port": 3000}}
        vid = history.save(cfg, env="dev", comment="rollback test")
        result = history.rollback(vid)
        assert result is not None
        assert result.version_id == vid
        assert result.changes["api"]["port"] == 3000

    def test_rollback_nonexistent_version(self, history):
        assert history.rollback(99999) is None

    def test_list_filtered_by_env(self, history):
        history.save({"env": "staging_data"}, env="staging", comment="staging save")
        history.save({"env": "dev_data"}, env="dev", comment="dev save")
        staging_versions = history.list(env="staging")
        assert all(v.env == "staging" for v in staging_versions)


# ============================================================================
# SettingsService with history (integration)
# ============================================================================


class TestSettingsServiceWithHistory:
    """SettingsService wired up with SettingsHistory."""

    @pytest.fixture
    def db(self):
        from src.core.database import Database, reset_db
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        db_path = tmp.name
        tmp.close()
        db = Database(db_path)
        yield db
        reset_db()
        with contextlib.suppress(PermissionError, OSError):
            Path(db_path).unlink(missing_ok=True)

    def test_save_version_via_service(self, db):
        from src.core.settings_service import SettingsService, reset_settings_service
        reset_settings_service()

        svc = SettingsService(env="dev", db=db)
        svc._load_from_disk()
        vid = asyncio.run(svc.save_version(comment="via service"))
        assert vid > 0

    def test_list_versions_via_service(self, db):
        from src.core.settings_service import SettingsService, reset_settings_service
        reset_settings_service()

        svc = SettingsService(env="dev", db=db)
        svc._load_from_disk()
        asyncio.run(svc.save_version(comment="v1"))
        asyncio.run(svc.save_version(comment="v2"))
        versions = asyncio.run(svc.list_versions(limit=10))
        assert len(versions) >= 2

    def test_rollback_via_service(self, db):
        from src.core.settings_service import SettingsService, reset_settings_service
        reset_settings_service()

        # Use a temp config dir to avoid overwriting real settings.dev.yaml
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            # Copy base settings.yaml into the temp dir
            import shutil
            shutil.copy(Path("config/settings.yaml"), tmp_path / "settings.yaml")

            svc = SettingsService(env="dev", base_path=tmp_path, db=db)
            svc._load_from_disk()
            vid = asyncio.run(svc.save_version(comment="pre-rollback"))
            result = asyncio.run(svc.rollback(vid))
            assert result["success"] is True
            assert result["version_id"] == vid


# ============================================================================
# Singleton lifecycle
# ============================================================================


class TestSingleton:
    """Module-level singleton: init, get, reset."""

    def test_get_raises_before_init(self):
        from src.core.settings_service import get_settings_service, reset_settings_service
        reset_settings_service()
        with pytest.raises(RuntimeError, match="not initialized"):
            get_settings_service()

    def test_init_and_get(self):
        from src.core.settings_service import (
            get_settings_service,
            init_settings_service,
            reset_settings_service,
        )
        reset_settings_service()
        svc = init_settings_service(env="dev")
        assert get_settings_service() is svc

    def test_init_is_idempotent(self):
        from src.core.settings_service import (
            init_settings_service,
            reset_settings_service,
        )
        reset_settings_service()
        s1 = init_settings_service(env="dev")
        s2 = init_settings_service(env="prod")
        assert s1 is s2
        assert s1.env == "dev"  # Second call ignored


# ============================================================================
# Deep merge edge cases
# ============================================================================


class TestDeepMerge:
    """Recursive dict merging used for YAML overlays."""

    def test_nested_merge_preserves_base_keys(self):
        from src.core.settings_service import SettingsService
        base = {"l2": {"enabled": True, "host": "localhost"}}
        override = {"l2": {"host": "redis.prod"}}
        result = SettingsService._deep_merge(base, override)
        assert result["l2"]["enabled"] is True
        assert result["l2"]["host"] == "redis.prod"

    def test_new_key_added(self):
        from src.core.settings_service import SettingsService
        base = {"a": 1}
        override = {"b": 2}
        result = SettingsService._deep_merge(base, override)
        assert result == {"a": 1, "b": 2}

    def test_override_scalar_replaces(self):
        from src.core.settings_service import SettingsService
        base = {"port": 8000}
        override = {"port": 9999}
        result = SettingsService._deep_merge(base, override)
        assert result["port"] == 9999


# ============================================================================
# Config hash and identity
# ============================================================================


class TestConfigIdentity:
    """Config hash and loaded_at tracking."""

    def test_loaded_at_is_set_after_load(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        assert svc.loaded_at
        assert "T" in svc.loaded_at  # ISO8601

    def test_config_hash_is_consistent(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        h1 = svc.config_hash
        svc._load_from_disk()
        h2 = svc.config_hash
        assert h1 == h2  # Same files = same hash

    def test_get_masked_never_leaks_encrypted(self):
        from src.core.settings_service import SettingsService

        svc = SettingsService(env="dev")
        svc._load_from_disk()
        masked = svc.get_masked()
        assert isinstance(masked, dict)
        # All values should be plain or "***", never !enc: prefixed
        for section in masked.values():
            if isinstance(section, dict):
                for val in section.values():
                    if isinstance(val, str):
                        assert not val.startswith("!enc:")
