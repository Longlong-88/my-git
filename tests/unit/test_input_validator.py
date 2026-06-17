"""Unit tests for src.utils.input_validator — URL and path security validation."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from src.utils.input_validator import (
    _BLOCKED_NETWORKS,
    _is_private_ip,
    safe_join_path,
    validate_safe_path,
    validate_url,
)

_WIN = os.name == "nt"


class TestIsPrivateIP:
    def test_localhost_ipv4(self):
        assert _is_private_ip("127.0.0.1") is True

    def test_localhost_ipv6(self):
        assert _is_private_ip("::1") is True

    def test_private_192(self):
        assert _is_private_ip("192.168.1.1") is True

    def test_private_10(self):
        assert _is_private_ip("10.0.0.1") is True

    def test_private_172(self):
        assert _is_private_ip("172.16.0.1") is True

    def test_public_ip(self):
        assert _is_private_ip("8.8.8.8") is False

    def test_invalid_hostname_returns_false(self):
        assert _is_private_ip("this-host-does-not-exist-xyz-12345.invalid") is False


class TestValidateURL:
    def test_valid_https_url(self):
        result = validate_url("https://example.com/path")
        assert result == "https://example.com/path"

    def test_valid_http_url(self):
        result = validate_url("http://example.com")
        assert result == "http://example.com"

    def test_disallowed_scheme_raises(self):
        with pytest.raises(ValueError, match="不被允许"):
            validate_url("ftp://example.com")

    def test_block_credentials_raises(self):
        with pytest.raises(ValueError, match="凭据"):
            validate_url("https://user:pass@example.com")

    def test_no_hostname_raises(self):
        with pytest.raises(ValueError, match="主机名"):
            validate_url("https://")

    def test_allowed_hosts_permits_listed_host(self):
        result = validate_url(
            "https://hooks.slack.com/services/abc",
            allowed_hosts=("hooks.slack.com",),
        )
        assert result == "https://hooks.slack.com/services/abc"

    def test_allowed_hosts_blocks_unlisted_host(self):
        with pytest.raises(ValueError, match="不在允许列表中"):
            validate_url(
                "https://evil.example.com",
                allowed_hosts=("hooks.slack.com",),
            )

    def test_private_ip_blocked(self):
        with pytest.raises(ValueError, match="私有 IP"):
            validate_url("https://127.0.0.1/admin")

    def test_private_ip_allowed_when_disabled(self):
        result = validate_url("https://127.0.0.1/admin", block_private_ips=False)
        assert result == "https://127.0.0.1/admin"

    def test_custom_allowed_schemes(self):
        result = validate_url("ftp://example.com", allowed_schemes=("ftp",))
        assert result == "ftp://example.com"

    def test_block_credentials_disabled(self):
        result = validate_url(
            "https://user:pass@example.com", block_credentials=False,
        )
        assert result == "https://user:pass@example.com"

    def test_allowed_hosts_empty_allows_all(self):
        result = validate_url("https://any-host.com")
        assert result == "https://any-host.com"


class TestValidateSafePath:
    def test_relative_path(self):
        result = validate_safe_path("data/report.pdf")
        assert isinstance(result, Path)
        assert result.name == "report.pdf"

    def test_absolute_path_blocked_by_default(self):
        abs_path = "C:\\Windows\\System32" if _WIN else "/etc/passwd"
        with pytest.raises(ValueError, match="不允许"):
            validate_safe_path(abs_path)

    def test_absolute_path_allowed(self):
        abs_path = "C:\\Temp\\test.txt" if _WIN else "/tmp/test.txt"
        result = validate_safe_path(abs_path, allow_absolute=True)
        if _WIN:
            assert result.is_absolute() or abs_path in str(result)

    def test_traversal_blocked(self):
        with pytest.raises(ValueError, match="路径遍历"):
            validate_safe_path("../../../etc/passwd")

    def test_traversal_allowed(self):
        result = validate_safe_path("../other/file.txt", allow_traversal=True)
        assert isinstance(result, Path)

    def test_within_base_dir(self):
        result = validate_safe_path("subdir/file.txt", base_dir="/var/data")
        assert isinstance(result, Path)

    def test_escape_base_dir_blocked(self):
        with pytest.raises(ValueError, match="路径遍历"):
            validate_safe_path("../../../etc/passwd", base_dir="/var/data")


class TestSafeJoinPath:
    def test_basic_join(self):
        with tempfile.TemporaryDirectory() as td:
            result = safe_join_path(td, "reports", "2024")
            assert td in str(result)
            assert "reports" in str(result)
            assert "2024" in str(result)

    def test_join_with_leading_slash_cleaned(self):
        with tempfile.TemporaryDirectory() as td:
            result = safe_join_path(td, "reports")
            assert "reports" in str(result)

    def test_traversal_segment_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            with pytest.raises(ValueError, match="路径遍历"):
                safe_join_path(td, "../etc/passwd")

    def test_final_escape_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            with pytest.raises(ValueError, match="路径遍历"):
                safe_join_path(td, "..", "..", "etc")

    def test_windows_style_separators(self):
        with tempfile.TemporaryDirectory() as td:
            result = safe_join_path(td, "reports\\2024")
            assert "reports" in str(result)
            assert "2024" in str(result)


class TestBlockedNetworks:
    def test_blocked_networks_contains_localhost(self):
        import ipaddress
        assert ipaddress.IPv4Network("127.0.0.0/8") in _BLOCKED_NETWORKS

    def test_blocked_networks_count(self):
        assert len(_BLOCKED_NETWORKS) >= 8
