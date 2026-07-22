"""Input validation utilities — URL (SSRF prevention) and path (traversal prevention).

Usage::

    from src.utils.input_validator import validate_url, validate_safe_path

    validate_url("https://hooks.slack.com/services/...", allowed_hosts=["hooks.slack.com"])
    validate_safe_path("/var/data/report.pdf", base_dir="/var/data")
"""

from __future__ import annotations

import ipaddress
import socket
from pathlib import Path
from urllib.parse import urlparse

# Reserved / internal networks blocked by default for SSRF prevention
_BLOCKED_NETWORKS = [
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("169.254.0.0/16"),
    ipaddress.IPv4Network("0.0.0.0/8"),
    ipaddress.IPv6Network("::1/128"),
    ipaddress.IPv6Network("fc00::/7"),
]


def _is_private_ip(host: str) -> bool:
    """Check if a hostname resolves to a private/internal IP address."""
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        try:
            addr = ipaddress.ip_address(socket.gethostbyname(host))
        except (socket.gaierror, OSError):
            return False

    return any(addr in net for net in _BLOCKED_NETWORKS)  # type: ignore[operator]


def validate_url(
    url: str,
    *,
    allowed_schemes: tuple[str, ...] = ("https", "http"),
    allowed_hosts: tuple[str, ...] = (),
    block_private_ips: bool = True,
    block_credentials: bool = True,
) -> str:
    """Validate a URL against SSRF risks.

    Args:
        url: The URL to validate.
        allowed_schemes: Permitted URL schemes.
        allowed_hosts: Permitted hostnames (if set, all others are blocked).
        block_private_ips: Reject URLs that resolve to private IP ranges.
        block_credentials: Reject URLs containing userinfo (user:pass@host).

    Returns:
        The validated URL string.

    Raises:
        ValueError: If the URL fails any security check.
    """
    parsed = urlparse(url)

    if parsed.scheme not in allowed_schemes:
        raise ValueError(f"URL 协议 '{parsed.scheme}' 不被允许")

    if block_credentials and parsed.username is not None:
        raise ValueError("URL 不得包含凭据（userinfo）")

    hostname = parsed.hostname
    if hostname is None:
        raise ValueError("URL 必须包含有效的主机名")

    if allowed_hosts and hostname not in allowed_hosts:
        raise ValueError(f"主机 '{hostname}' 不在允许列表中")

    if block_private_ips and _is_private_ip(hostname):
        raise ValueError(f"主机 '{hostname}' 解析为私有 IP 地址")

    return url


def validate_safe_path(
    user_path: str,
    *,
    base_dir: str | None = None,
    allow_absolute: bool = False,
    allow_traversal: bool = False,
) -> Path:
    """Validate a file path against path traversal attacks.

    Args:
        user_path: The user-supplied path to validate.
        base_dir: If set, the resolved path must be within this directory.
        allow_absolute: Allow absolute paths (default: False).
        allow_traversal: Allow parent directory references '..' (default: False).

    Returns:
        Resolved ``Path`` object.

    Raises:
        ValueError: If the path fails any security check.
    """
    p = Path(user_path)

    if p.is_absolute() and not allow_absolute:
        raise ValueError("不允许绝对路径")

    if not allow_traversal:
        # Check for '..' in the original path — simplest traversal indicator
        parts = str(p).replace("\\", "/").split("/")
        if ".." in parts:
            raise ValueError("检测到路径遍历（'..' 组件）")

    if base_dir:
        base = Path(base_dir).resolve()
        target = (base / p).resolve()
        if not str(target).startswith(str(base) + ("\\" if "\\" in str(base) else "/")):
            raise ValueError("路径越过了基础目录")

    return p.resolve() if allow_absolute else p


def safe_join_path(base_dir: str, *segments: str) -> Path:
    """Safely join path segments under a base directory.

    Each segment is stripped of leading/trailing separators and validated
    for traversal attempts.

    Raises:
        ValueError: If any segment attempts path traversal.
    """
    base = Path(base_dir).resolve()
    result = base
    for seg in segments:
        clean = seg.strip("/").strip("\\").replace("\\", "/")
        if ".." in clean.split("/"):
            raise ValueError(f"路径段中存在路径遍历：{seg}")
        result = result / clean

    resolved = result.resolve()
    if not str(resolved).startswith(str(base) + ("\\" if "\\" in str(base) else "/")):
        raise ValueError("结果路径越过了基础目录")

    return resolved


# ── SQL Identifier Validation ───────────────────────────────────────────────

_SQL_IDENTIFIER_RE = __import__("re").compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def validate_sql_identifier(name: str, *, allowed: frozenset[str] | None = None) -> str:
    """Validate an SQL identifier (column/table name) against injection risks.

    Only allows alphanumeric + underscore identifiers. Optionally restricts
    to a whitelist of allowed names.

    Args:
        name: The identifier to validate.
        allowed: Optional frozenset of permitted names. If provided, name must be in it.

    Returns:
        The validated identifier.

    Raises:
        ValueError: If the identifier is invalid or not in the allowed set.
    """
    if not _SQL_IDENTIFIER_RE.match(name):
        raise ValueError(f"非法的 SQL 标识符：'{name}'（仅允许字母、数字和下划线）")

    if allowed is not None and name not in allowed:
        raise ValueError(f"SQL 标识符 '{name}' 不在允许列表中")

    return name
