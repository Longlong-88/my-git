"""第十阶段测试：Docker 容器化 — 约 20 个测试。"""

import os
from pathlib import Path

import pytest
import yaml

PROJECT_ROOT = Path(__file__).parent.parent.parent


@pytest.fixture
def sample_settings():
    return {
        "database": {"path": "data/cost_control.db", "wal_mode": True},
        "logging": {"level": "INFO", "file": "data/cost_control.log"},
        "api": {"host": "0.0.0.0", "port": 8000},
        "dashboard": {"port": 8501, "theme": "light"},
        "ollama": {"host": "http://localhost:11434"},
    }


# ── Dockerfile 测试 ────────────────────────────────────────────────────────

class TestDockerfile:
    def test_dockerfile_exists(self):
        path = PROJECT_ROOT / "Dockerfile"
        assert path.exists(), "Dockerfile not found"

    def test_dockerfile_has_required_directives(self):
        content = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
        assert "FROM python:3.12-slim" in content
        assert "USER appuser" in content
        assert "HEALTHCHECK" in content
        assert "EXPOSE 8000" in content
        assert "ENTRYPOINT" in content


# ── .dockerignore 测试 ─────────────────────────────────────────────────────

class TestDockerignore:
    def test_dockerignore_exists(self):
        path = PROJECT_ROOT / ".dockerignore"
        assert path.exists(), ".dockerignore not found"

    def test_dockerignore_covers_key_patterns(self):
        content = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8")
        assert "__pycache__" in content
        assert ".git" in content
        assert "tests" in content
        assert "venv" in content


# ── docker-compose.yml 测试 ────────────────────────────────────────────────

class TestDockerCompose:
    def test_compose_file_exists_and_valid_yaml(self):
        path = PROJECT_ROOT / "docker-compose.yml"
        assert path.exists(), "docker-compose.yml not found"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert "services" in data
        assert isinstance(data["services"], dict)

    def test_compose_has_backend_and_frontend(self):
        """验证 compose 包含 backend、frontend、redis 三个服务。"""
        data = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
        services = data["services"]
        assert "backend" in services
        assert "frontend" in services
        assert "redis" in services
        assert "ports" in services["backend"]
        assert "ports" in services["frontend"]
        assert "redis" in services["frontend"].get("depends_on", {}) or \
               "backend" in services["frontend"].get("depends_on", {})


# ── 入口点测试 ────────────────────────────────────────────────────────────

class TestEntrypoint:
    def test_entrypoint_exists(self):
        path = PROJECT_ROOT / "scripts" / "docker-entrypoint.sh"
        assert path.exists(), "docker-entrypoint.sh not found"

    def test_entrypoint_has_shebang_and_exec(self):
        content = (PROJECT_ROOT / "scripts" / "docker-entrypoint.sh").read_text(encoding="utf-8")
        first_line = content.strip().split("\n")[0]
        assert first_line.startswith("#!/"), f"Missing shebang: {first_line}"
        assert "exec " in content


# ── 环境变量覆盖测试 ──────────────────────────────────────────────────────

class TestEnvOverrides:
    """测试 settings_loader 中的 _apply_env_overrides 函数。"""

    def test_string_override(self, sample_settings, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_DB_PATH", "/custom/path/test.db")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides(sample_settings)
        assert result["database"]["path"] == "/custom/path/test.db"

    def test_int_coercion(self, sample_settings, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_API_PORT", "9000")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides(sample_settings)
        assert result["api"]["port"] == 9000
        assert isinstance(result["api"]["port"], int)

    def test_existing_value_type_preserved_for_unrelated_keys(self, sample_settings, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_DB_PATH", "/tmp/db.db")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides(sample_settings)
        assert result["database"]["path"] == "/tmp/db.db"
        # Other keys in the same section are untouched
        assert result["database"]["wal_mode"] is True

    def test_unknown_var_ignored(self, sample_settings, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_UNKNOWN_KEY", "some_value")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides(sample_settings)
        # No change to settings since UNKNOWN_KEY is not mapped
        assert result == sample_settings

    def test_non_cost_control_var_ignored(self, sample_settings, monkeypatch):
        monkeypatch.setenv("OTHER_VAR", "should_be_ignored")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides(sample_settings)
        assert result == sample_settings

    def test_env_var_not_set_no_change(self, sample_settings, monkeypatch):
        from src.analysis.settings_loader import _apply_env_overrides
        # Clean all COST_CONTROL_* env vars that may leak from other tests
        for key in list(os.environ):
            if key.startswith("COST_CONTROL_") or key == "DATABASE_URL":
                monkeypatch.delenv(key, raising=False)
        original = {k: dict(v) for k, v in sample_settings.items()}
        result = _apply_env_overrides(sample_settings)
        assert result == original

    def test_log_file_override(self, sample_settings, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_LOG_FILE", "/var/log/cost.log")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides(sample_settings)
        assert result["logging"]["file"] == "/var/log/cost.log"

    def test_log_level_override(self, sample_settings, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_LOG_LEVEL", "DEBUG")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides(sample_settings)
        assert result["logging"]["level"] == "DEBUG"

    def test_section_created_if_missing(self, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_OLLAMA_HOST", "http://ollama:11434")
        from src.analysis.settings_loader import _apply_env_overrides
        result = _apply_env_overrides({})
        assert "ollama" in result
        assert result["ollama"]["host"] == "http://ollama:11434"


# ── 配置加载器集成测试 ────────────────────────────────────────────────────

class TestSettingsLoaderIntegration:
    def test_load_settings_applies_env_override(self, monkeypatch):
        monkeypatch.setenv("COST_CONTROL_DB_PATH", "/override/path.db")
        from src.analysis.settings_loader import load_settings
        settings = load_settings()
        assert settings["database"]["path"] == "/override/path.db"

    def test_load_settings_returns_yaml_default_without_env(self):
        from src.analysis.settings_loader import load_settings
        settings = load_settings()
        assert "database" in settings
        assert "path" in settings["database"]
        assert "api" in settings
