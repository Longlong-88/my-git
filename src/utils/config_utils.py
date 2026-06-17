"""配置工具函数。"""

from __future__ import annotations

_SECRET_KEY_SUBSTRINGS = ("_env", "_key", "_password", "_secret", "_token", "api_key")


def redact_secrets(config: dict) -> dict:
    """Return a copy of *config* with sensitive values replaced by ``"***"``.

    Keys whose lowercased name contains any of the substrings in
    ``_SECRET_KEY_SUBSTRINGS`` are redacted.  Nested dicts and lists are
    handled recursively.
    """
    result: dict = {}
    for k, v in config.items():
        if isinstance(v, dict):
            result[k] = redact_secrets(v)
        elif isinstance(v, list):
            result[k] = [
                redact_secrets(item) if isinstance(item, dict) else item
                for item in v
            ]
        elif any(sub in k.lower() for sub in _SECRET_KEY_SUBSTRINGS):
            result[k] = "***"
        else:
            result[k] = v
    return result
