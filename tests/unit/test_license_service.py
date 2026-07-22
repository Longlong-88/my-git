"""商业核心 — License Key 生成/验证单元测试。

覆盖: generate_license_key / verify_license_key
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from src.core.security import get_jwt_handler


@pytest.fixture(autouse=True)
def _setup_auth(db):
    import os
    import tempfile

    from src.core.security import init_auth_system
    from src.data.engine import get_session as data_get_session
    key_dir = os.path.join(tempfile.gettempdir(), "test_license_keys")
    os.makedirs(key_dir, exist_ok=True)
    init_auth_system(session_factory=data_get_session, key_dir=key_dir)


def _get_keys():
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat

    handler = get_jwt_handler()
    kid = handler.key_manager.active_kid
    key_obj = handler.key_manager.get_private_key(kid)
    private_pem = key_obj.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode()
    public_pem = handler.key_manager.get_public_key_pem(kid)
    return private_pem, public_pem


class TestLicenseKeyGeneration:
    def test_generate_basic(self):
        from src.services.license_service import generate_license_key
        pk, _ = _get_keys()
        expires = datetime.now(UTC) + timedelta(days=365)
        key = generate_license_key(pk, "TestCorp", "test@corp.com", expires)
        assert isinstance(key, str)
        assert key.count(".") == 2

    def test_claims_embedded(self):
        import base64
        import json

        from src.services.license_service import generate_license_key
        pk, _ = _get_keys()
        expires = datetime.now(UTC) + timedelta(days=90)
        key = generate_license_key(pk, "ACME", "a@acme.com", expires, max_projects=5, max_models=3, max_users=10)
        b64 = key.split(".")[1]
        b64 += "=" * ((4 - len(b64) % 4) % 4)
        claims = json.loads(base64.urlsafe_b64decode(b64))
        assert claims["sub"] == "ACME <a@acme.com>"
        assert claims["limits"]["max_projects"] == 5


class TestLicenseKeyVerification:
    def test_valid_passes(self):
        from src.services.license_service import generate_license_key, verify_license_key
        pk, pub = _get_keys()
        expires = datetime.now(UTC) + timedelta(days=30)
        key = generate_license_key(pk, "VCo", "v@co.com", expires)
        payload = verify_license_key(pub, key)
        assert payload["sub"] == "VCo <v@co.com>"

    def test_expired_raises(self):
        from src.services.license_service import (
            LicenseValidationError,
            generate_license_key,
            verify_license_key,
        )
        pk, pub = _get_keys()
        past = datetime.now(UTC) - timedelta(days=1)
        key = generate_license_key(pk, "Old", "o@old.com", past)
        with pytest.raises(LicenseValidationError):
            verify_license_key(pub, key)

    def test_tampered_raises(self):
        from src.services.license_service import (
            LicenseValidationError,
            generate_license_key,
            verify_license_key,
        )
        pk, pub = _get_keys()
        expires = datetime.now(UTC) + timedelta(days=30)
        key = generate_license_key(pk, "Tmp", "t@tmp.com", expires)
        tampered = key.split(".")[0] + ".dGFtcGVyZWQ." + key.split(".")[2]
        with pytest.raises(LicenseValidationError):
            verify_license_key(pub, tampered)

    def test_wrong_key_raises(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives.serialization import (
            Encoding,
            PublicFormat,
        )

        from src.services.license_service import (
            LicenseValidationError,
            generate_license_key,
            verify_license_key,
        )
        pk, _ = _get_keys()
        wk = rsa.generate_private_key(65537, 2048)
        wp = wk.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo).decode()
        expires = datetime.now(UTC) + timedelta(days=30)
        key = generate_license_key(pk, "WCo", "w@co.com", expires)
        with pytest.raises(LicenseValidationError):
            verify_license_key(wp, key)

    def test_garbage_raises(self):
        from src.services.license_service import LicenseValidationError, verify_license_key
        _, pub = _get_keys()
        with pytest.raises(LicenseValidationError):
            verify_license_key(pub, "garbage")

    def test_empty_raises(self):
        from src.services.license_service import LicenseValidationError, verify_license_key
        _, pub = _get_keys()
        with pytest.raises(LicenseValidationError):
            verify_license_key(pub, "")
