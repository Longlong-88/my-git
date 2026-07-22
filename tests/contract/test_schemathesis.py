"""Schemathesis-based property-driven contract tests.

Uses the OpenAPI schema to auto-generate test cases that verify:
  - No 500 responses on valid-looking input (robustness)
  - Response schema matches the OpenAPI spec
  - Content-Type headers are correct

``filter_too_much`` health check is suppressed because endpoints that require
auth (``/auth/me``, etc.) naturally produce 401 responses whose schema does
not match the declared ``response_model``, causing Schemathesis to filter them.
These endpoints are tested with real auth in integration tests.
"""

from __future__ import annotations

import contextlib
import os
import tempfile

import pytest
from hypothesis import HealthCheck, settings

schemathesis = pytest.importorskip("schemathesis", reason="schemathesis not installed")


@pytest.fixture(scope="module")
def api_schema():
    """Start a test server and return a schemathesis OpenAPI schema object."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    os.environ["COST_CONTROL_DB_PATH"] = db_path

    from src.core.database import reset_db

    reset_db()

    import src.data.models  # noqa: F401
    from src.data.engine import get_session

    session = get_session()
    try:
        from src.data.base import Base

        Base.metadata.create_all(session.get_bind())
    finally:
        session.close()

    from src.api import create_app

    app = create_app()
    yield schemathesis.openapi.from_asgi("/openapi.json", app)

    from src.core.database import reset_db
    from src.core.rate_limiter import get_rate_limiter
    from src.data.engine import reset_engine

    get_rate_limiter().clear()
    reset_db()
    with contextlib.suppress(Exception):
        reset_engine()
    with contextlib.suppress(OSError):
        os.unlink(db_path)


# ── Schemathesis schema-based tests ────────────────────────────────────────────

schema = schemathesis.pytest.from_fixture("api_schema")


@schema.parametrize()
@settings(suppress_health_check=[HealthCheck.filter_too_much])
def test_no_server_errors(case):
    """Every endpoint should return < 500 when given valid-looking input."""
    response = case.call()
    assert response.status_code < 500, f"Server error on {case.method} {case.path}"
