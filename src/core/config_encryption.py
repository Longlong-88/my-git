"""基于 Fernet 的对称加密，用于敏感配置值。

支持加密单个配置值，并在 YAML 中使用 ``!enc:`` 前缀标记。
加载时加密值会被透明解密。序列化时（如 API 响应）则掩码为 ``"***"``。

Usage as CLI helper::

    python -m src.core.config_encryption --encrypt "my-secret"
    python -m src.core.config_encryption --decrypt "!enc:gAAAAAB..."
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger("cost_control.config.encryption")

# ---- fernet singleton -------------------------------------------------------

_fernet_instance = None
_ENCRYPTION_KEY_ENV = "COST_CONTROL_ENCRYPTION_KEY"
_ENC_PREFIX = "!enc:"


def _get_fernet():
    """Return the singleton Fernet instance, creating it on first call.

    On dev environments (COST_CONTROL_ENV == dev) a temporary key is
    auto-generated with a warning. Production MUST have an explicit key.
    """
    global _fernet_instance
    if _fernet_instance is not None:
        return _fernet_instance  # type: ignore[unreachable]
    key_b64 = os.environ.get(_ENCRYPTION_KEY_ENV, "")
    if key_b64:
        try:
            from cryptography.fernet import Fernet
            _fernet_instance = Fernet(key_b64.encode())
            logger.info("配置加密密钥已从 %s 加载", _ENCRYPTION_KEY_ENV)
            return _fernet_instance
        except Exception:
            logger.exception("%s 无效，加密已禁用", _ENCRYPTION_KEY_ENV)

    # Dev / missing key: auto-generate
    from cryptography.fernet import Fernet
    auto_key = Fernet.generate_key()
    _fernet_instance = Fernet(auto_key)
    env = os.environ.get("COST_CONTROL_ENV", "dev")
    if env == "dev":
        logger.debug("自动生成临时加密密钥（仅开发环境）")
    else:
        logger.warning(
            "%s not set for env='%s'; auto-generated ephemeral key — "
            "encrypted values will not survive restarts.",
            _ENCRYPTION_KEY_ENV, env,
        )
    return _fernet_instance


def generate_key() -> str:
    """Generate a new Fernet key (base64), suitable for COST_CONTROL_ENCRYPTION_KEY."""
    from cryptography.fernet import Fernet
    return Fernet.generate_key().decode()


# ---- public API -------------------------------------------------------------


def encrypt(value: str) -> str:
    """Encrypt *value* and return the ``!enc:<ciphertext>`` string."""
    if value.startswith(_ENC_PREFIX):
        return value
    fernet = _get_fernet()
    token = fernet.encrypt(value.encode("utf-8"))
    return f"{_ENC_PREFIX}{token.decode()}"


def decrypt(value: str) -> str:
    """If *value* is ``!enc:``-prefixed, decrypt it; otherwise return as-is."""
    if not is_encrypted(value):
        return value
    fernet = _get_fernet()
    ciphertext = value[len(_ENC_PREFIX):]
    result: str = fernet.decrypt(ciphertext.encode()).decode("utf-8")
    return result


def is_encrypted(value: str) -> bool:
    """Return ``True`` if *value* starts with the ``!enc:`` prefix."""
    if not isinstance(value, str):
        return False  # type: ignore[unreachable]
    return value.startswith(_ENC_PREFIX)


def mask_encrypted(value: str) -> str:
    """Return ``"***"`` for encrypted values, otherwise the original value.

    Used when serializing the full config for API responses so that sensitive
    data is never leaked.
    """
    return "***" if is_encrypted(value) else value


def decrypt_dict(config: dict) -> dict:
    """Recursively walk *config* and decrypt all ``!enc:``-prefixed strings."""
    result = config.copy()
    for key, value in result.items():
        if isinstance(value, str) and is_encrypted(value):
            result[key] = decrypt(value)
        elif isinstance(value, dict):
            result[key] = decrypt_dict(value)
    return result


def mask_dict(config: dict) -> dict:
    """Recursively walk *config* and mask encrypted values as ``"***"``."""
    result: dict[str, Any] = {}
    for key, value in config.items():
        if isinstance(value, str) and is_encrypted(value):
            result[key] = "***"
        elif isinstance(value, dict):
            result[key] = mask_dict(value)
        else:
            result[key] = value
    return result


# ---- CLI --------------------------------------------------------------------


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Config Encryption Helper")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--encrypt", help="Encrypt a plain-text value")
    group.add_argument("--decrypt", help="Decrypt an !enc: prefixed value")
    group.add_argument("--generate-key", action="store_true", help="Generate a new Fernet key")
    args = parser.parse_args()

    from dotenv import load_dotenv
    load_dotenv()

    if args.generate_key:
        print(generate_key())
    elif args.encrypt:
        print(encrypt(args.encrypt))
    elif args.decrypt:
        print(decrypt(args.decrypt))
