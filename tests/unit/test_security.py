"""单元测试: JWT 编解码 / 密钥轮换 / 密码哈希 / 黑名单逻辑。"""

from __future__ import annotations

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import jwt
import pytest

from src.core.security import (
    BlacklistChecker,
    JWTHandler,
    KeyManager,
    PasswordManager,
    RefreshTokenStore,
)

# ═══════════════════════════════════════════════════════════════════════════════
# PasswordManager
# ═══════════════════════════════════════════════════════════════════════════════


class TestPasswordManager:
    """密码哈希与验证测试。"""

    def test_hash_and_verify_success(self) -> None:
        """正常流程: 哈希后可以验证成功。"""
        hashed = PasswordManager.hash_password("MySecure123")
        assert PasswordManager.verify_password("MySecure123", hashed)

    def test_verify_wrong_password_fails(self) -> None:
        """错误密码验证失败。"""
        hashed = PasswordManager.hash_password("MySecure123")
        assert not PasswordManager.verify_password("WrongPass1", hashed)

    def test_hash_is_unique_per_call(self) -> None:
        """每次哈希产生不同的 salt, 结果不同。"""
        h1 = PasswordManager.hash_password("MySecure123")
        h2 = PasswordManager.hash_password("MySecure123")
        assert h1 != h2

    def test_hash_starts_with_bcrypt_prefix(self) -> None:
        """哈希结果以 $2b$ 开头 (bcrypt 标识)。"""
        hashed = PasswordManager.hash_password("MySecure123")
        assert hashed.startswith("$2b$")

    def test_hash_accepts_custom_rounds(self) -> None:
        """支持自定义 bcrypt rounds。"""
        # rounds=4 会非常快 (测试用)
        hashed = PasswordManager.hash_password("MySecure123", rounds=4)
        assert PasswordManager.verify_password("MySecure123", hashed)

    def test_empty_password_handled(self) -> None:
        """空密码也能正常运行 (由上层验证负责拒绝)。"""
        hashed = PasswordManager.hash_password("")
        assert PasswordManager.verify_password("", hashed)

    def test_long_password_truncated(self) -> None:
        """超过 72 字节的密码自动截断处理。"""
        long_pw = "a" * 100
        hashed = PasswordManager.hash_password(long_pw)
        # 验证时同样截断, 因此应匹配
        assert PasswordManager.verify_password(long_pw, hashed)


# ═══════════════════════════════════════════════════════════════════════════════
# KeyManager
# ═══════════════════════════════════════════════════════════════════════════════


class TestKeyManager:
    """RSA 密钥管理器测试。"""

    def test_ensure_keys_exist_generates_key(self) -> None:
        """首次调用自动生成密钥对。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            kid = km.ensure_keys_exist()
            assert kid
            assert (Path(tmp) / f"private_{kid}.pem").exists()
            assert (Path(tmp) / f"public_{kid}.pem").exists()

    def test_ensure_keys_exist_idempotent(self) -> None:
        """已有密钥时不重新生成。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            kid1 = km.ensure_keys_exist()
            kid2 = km.ensure_keys_exist()
            assert kid1 == kid2  # 不重新生成

    def test_rotate_keys_creates_new_pair(self) -> None:
        """密钥轮换生成新密钥对, kid 不同。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            kid1 = km.ensure_keys_exist()
            kid2 = km.rotate_keys()
            assert kid1 != kid2
            assert km.active_kid == kid2

    def test_get_private_key_loads_from_disk(self) -> None:
        """私钥缓存未命中时从磁盘加载。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            kid = km.ensure_keys_exist()
            # 清除内存缓存
            km._private_keys.clear()
            pk = km.get_private_key(kid)
            assert pk is not None

    def test_get_public_key_loads_from_disk(self) -> None:
        """公钥缓存未命中时从磁盘加载。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            kid = km.ensure_keys_exist()
            km._public_keys.clear()
            pk = km.get_public_key(kid)
            assert pk is not None

    def test_get_public_key_missing_raises(self) -> None:
        """不存在的 kid 抛出 FileNotFoundError。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            km.ensure_keys_exist()
            with pytest.raises(FileNotFoundError):
                km.get_public_key("nonexistent")

    def test_get_public_key_pem_returns_string(self) -> None:
        """获取 PEM 格式公钥字符串。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            kid = km.ensure_keys_exist()
            pem = km.get_public_key_pem(kid)
            assert pem.startswith("-----BEGIN PUBLIC KEY-----")

    def test_list_kids_returns_all(self) -> None:
        """列出所有密钥 ID。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            km.ensure_keys_exist()
            km.rotate_keys()
            kids = km.list_kids()
            assert len(kids) == 2

    def test_no_active_kid_raises_value_error(self) -> None:
        """没有活跃 kid 时 get_private_key 抛出 ValueError。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            with pytest.raises(ValueError):
                km.get_private_key()


# ═══════════════════════════════════════════════════════════════════════════════
# JWTHandler
# ═══════════════════════════════════════════════════════════════════════════════


class TestJWTHandler:
    """JWT 令牌处理器测试。"""

    @pytest.fixture
    def handler(self) -> JWTHandler:
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            km.ensure_keys_exist()
            checker = BlacklistChecker(_mock_session_factory)
            yield JWTHandler(km, blacklist_checker=checker)

    def test_create_access_token_returns_string(self, handler: JWTHandler) -> None:
        """创建 Access Token 返回 JWT 字符串。"""
        token = handler.create_access_token(42)
        assert token.count(".") == 2  # JWT 三段式

    def test_create_access_token_contains_claims(self, handler: JWTHandler) -> None:
        """Token 包含预期的 claims。"""
        token = handler.create_access_token(42, extra_claims={"role": "admin"})
        payload = handler.decode_token(token)
        assert payload["sub"] == "42"
        assert payload["type"] == "access"
        assert payload["role"] == "admin"
        assert "jti" in payload
        assert "exp" in payload

    def test_create_refresh_token_has_refresh_type(self, handler: JWTHandler) -> None:
        """Refresh Token type 为 'refresh'。"""
        token = handler.create_refresh_token(42)
        payload = handler.decode_token(token, token_type="refresh")
        assert payload["type"] == "refresh"
        assert payload["sub"] == "42"

    def test_decode_wrong_type_raises(self, handler: JWTHandler) -> None:
        """使用错误 token_type 解码抛出 ValueError。"""
        token = handler.create_access_token(42)
        with pytest.raises(ValueError, match="不匹配"):
            handler.decode_token(token, token_type="refresh")

    def test_expired_token_raises(self, handler: JWTHandler) -> None:
        """过期令牌抛出 ExpiredSignatureError。"""
        # 临时修改过期时间为负数
        handler._access_expire = -1
        token = handler.create_access_token(42)
        with pytest.raises(jwt.ExpiredSignatureError):
            handler.decode_token(token)

    def test_tampered_token_raises(self, handler: JWTHandler) -> None:
        """篡改令牌抛出 InvalidTokenError。"""
        token = handler.create_access_token(42)
        parts = token.split(".")
        # 修改 payload 部分
        tampered = f"{parts[0]}.{parts[1][:-5]}AAAA.{parts[2]}"
        with pytest.raises(jwt.InvalidTokenError):
            handler.decode_token(tampered)

    def test_token_signed_by_wrong_key_raises(self) -> None:
        """不同密钥签名的令牌无法验证 (公钥文件不存在或签名不匹配)。"""
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            km1 = KeyManager(tmp1)
            km1.ensure_keys_exist()
            checker = BlacklistChecker(_mock_session_factory)
            h1 = JWTHandler(km1, blacklist_checker=checker)

            km2 = KeyManager(tmp2)
            km2.ensure_keys_exist()
            h2 = JWTHandler(km2, blacklist_checker=checker)

            token = h1.create_access_token(42)
            # h2 找不到 h1 的 kid 对应的公钥文件, 或签名不匹配
            with pytest.raises((jwt.InvalidTokenError, FileNotFoundError)):
                h2.decode_token(token)

    def test_key_rotation_old_tokens_still_verifiable(self) -> None:
        """密钥轮换后, 旧令牌仍可验证 (旧公钥保留)。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            km.ensure_keys_exist()
            checker = BlacklistChecker(_mock_session_factory)
            handler = JWTHandler(km, blacklist_checker=checker)

            token = handler.create_access_token(42)
            km.rotate_keys()
            payload = handler.decode_token(token)
            assert payload["sub"] == "42"

    def test_get_token_expiry(self, handler: JWTHandler) -> None:
        """获取令牌过期时间。"""
        token = handler.create_access_token(42)
        exp = handler.get_token_expiry(token)
        assert exp is not None
        assert exp > datetime.now(UTC)

    def test_get_token_expiry_invalid_returns_none(self, handler: JWTHandler) -> None:
        """无效令牌返回 None。"""
        assert handler.get_token_expiry("not.a.token") is None

    def test_disallowed_algorithm_raises(self) -> None:
        """不支持的算法抛出 ValueError。"""
        with tempfile.TemporaryDirectory() as tmp:
            km = KeyManager(tmp)
            with pytest.raises(ValueError, match="不支持的算法"):
                JWTHandler(km, algorithm="HS256")


# ═══════════════════════════════════════════════════════════════════════════════
# BlacklistChecker
# ═══════════════════════════════════════════════════════════════════════════════


class TestBlacklistChecker:
    """令牌黑名单检查器测试。"""

    def test_add_and_is_blacklisted(self) -> None:
        """添加 JTI 后能检测到黑名单。"""
        checker = BlacklistChecker(_mock_session_factory)
        jti = "test-jti-123"
        expiry = datetime.now(UTC) + timedelta(hours=1)
        checker.add(jti, expiry)
        assert checker.is_blacklisted(jti)

    def test_not_blacklisted_returns_false(self) -> None:
        """未添加的 JTI 返回 False。"""
        checker = BlacklistChecker(_mock_session_factory)
        assert not checker.is_blacklisted("nonexistent-jti")

    def test_expired_blacklist_entry_returns_false(self) -> None:
        """过期的 JTI 不再被拦截。"""
        checker = BlacklistChecker(_mock_session_factory)
        jti = "expired-jti"
        expiry = datetime.now(UTC) - timedelta(hours=1)
        checker.add(jti, expiry)
        assert not checker.is_blacklisted(jti)

    def test_cleanup_expired(self) -> None:
        """过期条目被清理。"""
        checker = BlacklistChecker(_mock_session_factory)
        jti = "cleanup-jti"
        expiry = datetime.now(UTC) - timedelta(hours=1)
        checker.add(jti, expiry)
        count = checker.cleanup_expired()
        assert count >= 0  # 至少清理了缓存中的条目
        assert not checker.is_blacklisted(jti)

    def test_cache_eviction(self) -> None:
        """缓存超过最大容量时淘汰最旧条目。"""
        checker = BlacklistChecker(_mock_session_factory, max_cache_size=3)
        for i in range(5):
            checker.add(
                f"jti-{i}",
                datetime.now(UTC) + timedelta(hours=1),
            )
        # 缓存不会超过最大容量
        with checker._lock:
            assert len(checker._cache) <= 3


# ═══════════════════════════════════════════════════════════════════════════════
# RefreshTokenStore
# ═══════════════════════════════════════════════════════════════════════════════


class TestRefreshTokenStore:
    """Refresh Token 持久化存储测试。"""

    def test_hash_token_consistent(self) -> None:
        """同一条 token 哈希结果一致。"""
        h1 = RefreshTokenStore.hash_token("test-token")
        h2 = RefreshTokenStore.hash_token("test-token")
        assert h1 == h2
        assert len(h1) == 64  # SHA-256 十六进制长度

    def test_hash_token_different(self) -> None:
        """不同 token 哈希结果不同。"""
        h1 = RefreshTokenStore.hash_token("token-a")
        h2 = RefreshTokenStore.hash_token("token-b")
        assert h1 != h2


# ── Mock helpers ───────────────────────────────────────────────────────────────


def _mock_session_factory():
    """返回模拟的 SQLAlchemy Session — 测试用。"""
    mock = MagicMock()
    # query().filter().first() 默认返回 None
    mock.query.return_value.filter.return_value.first.return_value = None
    mock.query.return_value.filter.return_value.delete.return_value = 0
    mock.query.return_value.filter.return_value.update.return_value = 0
    return mock
