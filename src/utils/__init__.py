"""共享工具模块。"""

import json


def parse_json(value, default=None):
    """Parse a JSON string, returning *default* on failure."""
    if default is None:
        default = []
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return default
    return value if value is not None else default
