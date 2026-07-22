"""API 版本管理 — 版本信息端点、弃用头和版本协商。"""

from __future__ import annotations

from typing import Any

# Current stable API version
CURRENT_VERSION = "2.0.0"
CURRENT_VERSION_DATE = "2026-06-23"

# Supported API versions and their status
VERSIONS: dict[str, dict[str, Any]] = {
    "1": {
        "version": "1.0.0",
        "status": "stable",
        "release_date": "2026-06-01",
        "sunset_date": "2027-06-01",  # v1 至少支持 1 年
        "path_prefix": "/api/v1",
    },
    "2": {
        "version": "2.0.0",
        "status": "stable",
        "release_date": "2026-06-23",
        "sunset_date": None,  # v2 当前稳定版本
        "path_prefix": "/api/v2",
    },
}


def get_version_info() -> dict[str, Any]:
    """Return full API version metadata."""
    latest_stable = None
    for v in sorted(VERSIONS.keys()):
        if VERSIONS[v]["status"] == "stable":
            latest_stable = VERSIONS[v]["version"]

    return {
        "api_version": CURRENT_VERSION,
        "release_date": CURRENT_VERSION_DATE,
        "supported_versions": {
            k: {
                "version": v["version"],
                "status": v["status"],
                "path_prefix": v["path_prefix"],
                "release_date": v["release_date"],
                "sunset_date": v.get("sunset_date"),
            }
            for k, v in VERSIONS.items()
        },
        "latest_stable": latest_stable,
        "deprecated_versions": [
            k for k, v in VERSIONS.items() if v["status"] == "deprecated"
        ],
    }


def add_deprecation_header(
    response: Any,
    sunset_date: str | None = None,
    deprecation_date: str | None = None,
) -> None:
    """Add standard deprecation headers to a response.

    See: https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-deprecation-header
    """
    if deprecation_date:
        response.headers["Deprecation"] = deprecation_date
    else:
        response.headers["Deprecation"] = "true"

    if sunset_date:
        response.headers["Sunset"] = sunset_date
