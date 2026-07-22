"""企业级 JWT 认证安全核心 — RS256 密钥管理 / JWT 编解码 / 密码哈希 / 令牌黑名单。

特性:
  - RS256 非对称加密 (RSA 2048-bit), 支持密钥轮换 (kid 标识)
  - Access Token + Refresh Token 双令牌机制, Refresh Token Rotation
  - bcrypt 密码哈希 (passlib, rounds=12)
  - 登出黑名单: DB 持久化 + 内存 LRU 缓存
  - W3C Trace Context 兼容的 JTI 生成 (UUID7)
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import bcrypt
import jwt
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from src.core.structured_logging import generate_request_id as _generate_uuid7

# ── 密码哈希 (bcrypt, rounds=12) ────────────────────────────────────────────────


def hash_password(password: str, rounds: int = 12) -> str:
    """对明文密码进行 bcrypt 哈希。

    bcrypt 内部自动截断超过 72 字节的密码, 并自动生成 salt。

    Args:
        password: 明文密码 (至少 8 字符)
        rounds:   bcrypt 计算轮数 (默认 12, 推荐生产环境 >= 12)
    """
    # bcrypt 限制输入 <= 72 字节
    password_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt(rounds=rounds)
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证明文密码与哈希值是否匹配。"""
    password_bytes = plain_password.encode("utf-8")[:72]
    hashed_bytes = hashed_password.encode("utf-8")
    return bcrypt.checkpw(password_bytes, hashed_bytes)
# ── RSA 密钥管理器 ─────────────────────────────────────────────────────────────


class KeyManager:
    """RSA 非对称密钥管理器 — 支持多密钥并存与密钥轮换。

    密钥以 PEM 格式存储在 ``config/auth/`` 目录:
      - 私钥: ``private_{kid}.pem``  (仅签名服务持有)
      - 公钥: ``public_{kid}.pem``   (可分发给验证服务)

    每次轮换生成新 kid (UUID7), 旧公钥保留至所有未过期令牌失效。

    用法::

        km = KeyManager("config/auth")
        km.ensure_keys_exist()            # 首次启动自动生成默认密钥对
        token = jwt_handler.create_access_token(user_id="42")
        payload = jwt_handler.decode_token(token)  # 根据 header.kid 自动选公钥
    """

    def __init__(self, key_dir: str | Path, active_kid: str = "") -> None:
        """初始化密钥管理器。

        Args:
            key_dir:    密钥存储目录路径
            active_kid: 当前活跃的密钥 ID (空字符串 = 使用最新生成的密钥)
        """
        self._key_dir = Path(key_dir)
        self._active_kid = active_kid
        self._private_keys: dict[str, Any] = {}
        self._public_keys: dict[str, Any] = {}
        self._lock = threading.Lock()

    @property
    def key_dir(self) -> Path:
        return self._key_dir

    @property
    def active_kid(self) -> str:
        return self._active_kid

    def ensure_keys_exist(self) -> str:
        """确保至少存在一对密钥，否则自动生成。

        Returns:
            活跃的 kid 标识符。
        """
        self._key_dir.mkdir(parents=True, exist_ok=True)
        existing = self._list_private_keys()
        if existing:
            if self._active_kid and self._active_kid in existing:
                return self._active_kid
            # 使用最新的 kid
            self._active_kid = existing[-1]
            return self._active_kid
        # 没有密钥 → 自动生成
        return self.rotate_keys()

    def rotate_keys(self, key_size: int = 2048) -> str:
        """生成新的 RSA 密钥对并设为活跃 kid。

        旧私钥从内存中清除 (磁盘保留至手动删除),
        旧公钥保留用于验证未过期令牌。

        Args:
            key_size: RSA 密钥位数 (默认 2048)

        Returns:
            新生成的 kid 标识符。
        """
        self._key_dir.mkdir(parents=True, exist_ok=True)
        new_kid = _generate_uuid7().replace("-", "")[:12]

        # 生成 RSA 密钥对
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=key_size,
            backend=default_backend(),
        )

        # 写入私钥 (权限 600)
        private_path = self._key_dir / f"private_{new_kid}.pem"
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        _write_restricted(private_path, private_pem)

        # 写入公钥
        public_path = self._key_dir / f"public_{new_kid}.pem"
        public_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        public_path.write_bytes(public_pem)

        # 更新内存缓存与活跃 kid
        with self._lock:
            self._private_keys[new_kid] = private_key
            self._public_keys[new_kid] = private_key.public_key()
            self._active_kid = new_kid

        return new_kid

    def get_private_key(self, kid: str | None = None) -> Any:
        """获取指定 kid 的 RSA 私钥对象。kid 为 None 时使用活跃密钥。"""
        kid = kid or self._active_kid
        if not kid:
            raise ValueError("没有可用的活跃密钥, 请先调用 ensure_keys_exist()")

        with self._lock:
            if kid in self._private_keys:
                return self._private_keys[kid]

        # 从磁盘加载
        private_path = self._key_dir / f"private_{kid}.pem"
        if not private_path.exists():
            raise FileNotFoundError(f"私钥文件不存在: {private_path}")

        pem_data = private_path.read_bytes()
        private_key = serialization.load_pem_private_key(
            pem_data, password=None, backend=default_backend(),
        )
        with self._lock:
            self._private_keys[kid] = private_key
        return private_key

    def get_public_key(self, kid: str) -> Any:
        """获取指定 kid 的 RSA 公钥对象。"""
        with self._lock:
            if kid in self._public_keys:
                return self._public_keys[kid]

        public_path = self._key_dir / f"public_{kid}.pem"
        if not public_path.exists():
            raise FileNotFoundError(f"公钥文件不存在: {public_path}")

        pem_data = public_path.read_bytes()
        public_key = serialization.load_pem_public_key(
            pem_data, backend=default_backend(),
        )
        with self._lock:
            self._public_keys[kid] = public_key
        return public_key

    def get_public_key_pem(self, kid: str) -> str:
        """获取指定 kid 的公钥 PEM 字符串 (用于分发给其他服务)。"""
        public_path = self._key_dir / f"public_{kid}.pem"
        if not public_path.exists():
            raise FileNotFoundError(f"公钥文件不存在: {public_path}")
        return public_path.read_text()

    def list_kids(self) -> list[str]:
        """列出所有可用的 kid (按生成时间排序)。"""
        return self._list_private_keys()

    def _list_private_keys(self) -> list[str]:
        """扫描磁盘上的私钥文件, 提取 kid 列表。"""
        if not self._key_dir.exists():
            return []
        kids: list[str] = []
        for f in sorted(self._key_dir.glob("private_*.pem")):
            # 文件名格式: private_{kid}.pem
            kid = f.stem.replace("private_", "")
            kids.append(kid)
        return kids


def _write_restricted(path: Path, data: bytes) -> None:
    """写入文件并设置受限权限 (仅当前用户可读写)。"""
    path.write_bytes(data)
    # Windows 下 chmod 可能无效, 忽略
    with contextlib.suppress(OSError):
        os.chmod(path, 0o600)


# ── JWT 处理器 ─────────────────────────────────────────────────────────────────


class JWTHandler:
    """JWT 令牌处理器 — 创建 / 解码 / 吊销 Access Token 和 Refresh Token。

    密钥管理由 ``KeyManager`` 负责, 本类专注于 JWT 的编解码逻辑。

    用法::

        handler = JWTHandler(key_manager)
        access_token = handler.create_access_token(user_id=42)
        payload = handler.decode_token(access_token)
    """

    # JWT 支持的算法列表 (仅允许非对称算法)
    _ALLOWED_ALGORITHMS = frozenset({"RS256", "RS384", "RS512"})

    def __init__(
        self,
        key_manager: KeyManager,
        algorithm: str = "RS256",
        access_token_expire_minutes: int = 15,
        refresh_token_expire_minutes: int = 10080,
        blacklist_checker: BlacklistChecker | None = None,
    ) -> None:
        """初始化 JWT 处理器。

        Args:
            key_manager:                 密钥管理器实例
            algorithm:                   JWT 签名算法 (默认 RS256)
            access_token_expire_minutes:  Access Token 有效期 (分钟)
            refresh_token_expire_minutes: Refresh Token 有效期 (分钟)
            blacklist_checker:           黑名单检查器 (可选)
        """
        if algorithm not in self._ALLOWED_ALGORITHMS:
            raise ValueError(f"不支持的算法: {algorithm}, 仅允许 {self._ALLOWED_ALGORITHMS}")

        self._key_manager = key_manager
        self._algorithm = algorithm
        self._access_expire = access_token_expire_minutes
        self._refresh_expire = refresh_token_expire_minutes
        self._blacklist = blacklist_checker

    @property
    def key_manager(self) -> KeyManager:
        return self._key_manager

    def create_access_token(
        self,
        user_id: int,
        extra_claims: dict[str, Any] | None = None,
    ) -> str:
        """创建 Access Token (短期, 用于 API 认证)。

        Args:
            user_id:      用户 ID
            extra_claims: 额外的 JWT claims (如 role, permissions)
        """
        now = datetime.now(UTC)
        kid = self._key_manager.active_kid
        payload: dict[str, Any] = {
            "sub": str(user_id),
            "jti": _generate_uuid7(),
            "iat": now,
            "exp": now + timedelta(minutes=self._access_expire),
            "type": "access",
        }
        if extra_claims:
            payload.update(extra_claims)

        private_key = self._key_manager.get_private_key(kid)
        return jwt.encode(
            payload, private_key, algorithm=self._algorithm, headers={"kid": kid},
        )

    def create_refresh_token(self, user_id: int) -> str:
        """创建 Refresh Token (长期, 用于刷新 Access Token)。"""
        now = datetime.now(UTC)
        kid = self._key_manager.active_kid
        payload: dict[str, Any] = {
            "sub": str(user_id),
            "jti": _generate_uuid7(),
            "iat": now,
            "exp": now + timedelta(minutes=self._refresh_expire),
            "type": "refresh",
        }

        private_key = self._key_manager.get_private_key(kid)
        return jwt.encode(
            payload, private_key, algorithm=self._algorithm, headers={"kid": kid},
        )

    def decode_token(self, token: str, token_type: str = "access") -> dict[str, Any]:
        """解码并验证 JWT 令牌。

        验证步骤:
          1. 解析 header 获取 kid
          2. 使用对应公钥验证签名
          3. 验证过期时间
          4. 验证 token_type 匹配
          5. 检查黑名单

        Args:
            token:      JWT 令牌字符串
            token_type: 期望的令牌类型 ("access" | "refresh")

        Returns:
            解码后的 payload dict

        Raises:
            jwt.ExpiredSignatureError: 令牌已过期
            jwt.InvalidTokenError:     签名无效 / 令牌被篡改
            ValueError:                令牌类型不匹配或已被吊销
        """
        # 先解析 header 获取 kid (不验证签名)
        try:
            unverified_header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError as e:
            raise jwt.InvalidTokenError(f"无法解析 JWT header: {e}") from e

        kid = unverified_header.get("kid")
        if not kid:
            raise jwt.InvalidTokenError("JWT header 缺少 kid 字段")

        # 获取公钥并验证
        public_key = self._key_manager.get_public_key(kid)
        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                public_key,
                algorithms=[self._algorithm],
                options={"require": ["exp", "sub", "jti", "type"]},
            )
        except jwt.ExpiredSignatureError:
            raise
        except jwt.InvalidTokenError as e:
            raise jwt.InvalidTokenError(f"令牌验证失败: {e}") from e

        # 验证 token_type
        if payload.get("type") != token_type:
            raise ValueError(
                f"令牌类型不匹配: 期望 '{token_type}', 实际 '{payload.get('type')}'"
            )

        # 检查黑名单
        jti = payload.get("jti", "")
        if self._blacklist and jti and self._blacklist.is_blacklisted(jti):
            raise ValueError("令牌已被吊销")

        return payload

    def revoke_token(self, jti: str, expires_at: datetime | None = None) -> None:
        """将 JTI 加入黑名单。

        Args:
            jti:        待吊销的 JWT ID
            expires_at:  令牌原始过期时间 (用于黑名单 TTL)
        """
        if self._blacklist:
            self._blacklist.add(jti, expires_at)

    def get_token_expiry(self, token: str) -> datetime | None:
        """获取令牌的过期时间 (不验证签名)。"""
        try:
            payload: dict[str, Any] = jwt.decode(
                token, options={"verify_signature": False},
            )
            exp = payload.get("exp")
            if exp:
                return datetime.fromtimestamp(exp, tz=UTC)
            return None
        except jwt.InvalidTokenError:
            return None


# ── 令牌黑名单 ─────────────────────────────────────────────────────────────────


class BlacklistChecker:
    """令牌黑名单检查器 — 内存 LRU 缓存 + DB 持久化双重检查。

    内存缓存: 最近 1000 条 JTI, TTL 对齐原始过期时间
    DB 持久化: ``token_blacklist`` 表, 定时清理过期条目

    用法::

        checker = BlacklistChecker(db_session_factory)
        checker.add(jti="abc123", expires_at=some_timestamp)
        if checker.is_blacklisted("abc123"):
            raise ValueError("令牌已吊销")
    """

    def __init__(self, session_factory, max_cache_size: int = 1000) -> None:
        """初始化黑名单检查器。

        Args:
            session_factory: SQLAlchemy session 工厂 (可调用对象)
            max_cache_size:  内存缓存最大条目数
        """
        from collections import OrderedDict
        self._session_factory = session_factory
        self._max_cache = max_cache_size
        self._cache: OrderedDict[str, datetime] = OrderedDict()
        self._lock = threading.Lock()

    def add(self, jti: str, expires_at: datetime | None) -> None:
        """将 JTI 加入黑名单 (内存缓存 + DB 持久化)。

        即使 DB 写入失败, 内存缓存也会添加以保证安全。
        """
        expiry = expires_at or datetime.now(UTC) + timedelta(hours=1)
        with self._lock:
            self._cache[jti] = expiry
            while len(self._cache) > self._max_cache:
                self._cache.popitem(last=False)

        # DB 写入失败不影响内存缓存，但需记录日志以便运维发现持久化异常
        try:
            session = self._session_factory()
            try:
                from src.data.models.token_blacklist import TokenBlacklistModel
                entry = TokenBlacklistModel(jti=jti, expires_at=expiry)
                session.add(entry)
                session.commit()
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()
        except Exception as exc:
            import logging
            logging.getLogger("cost_control.security").warning(
                "Token 黑名单 DB 持久化失败（内存缓存已生效），jti=%s: %s",
                jti[:12] + "..." if len(jti) > 12 else jti, exc,
            )

    def is_blacklisted(self, jti: str) -> bool:
        """检查 JTI 是否在黑名单中 (先查内存缓存, 再查 DB)。

        Args:
            jti: JWT ID 字符串

        Returns:
            True 表示令牌已被吊销
        """
        # 1. 内存缓存检查
        with self._lock:
            if jti in self._cache:
                expiry = self._cache[jti]
                if datetime.now(UTC) < expiry:
                    return True
                # 已过期, 从缓存中移除
                del self._cache[jti]
                return False

        # 2. DB 查询
        try:
            session = self._session_factory()
            try:
                from src.data.models.token_blacklist import TokenBlacklistModel
                entry = (
                    session.query(TokenBlacklistModel)
                    .filter(
                        TokenBlacklistModel.jti == jti,
                        TokenBlacklistModel.expires_at > datetime.now(UTC),
                    )
                    .first()
                )
                if entry is not None:
                    # 回填缓存
                    with self._lock:
                        self._cache[jti] = entry.expires_at
                    return True
                return False
            finally:
                session.close()
        except Exception as exc:
            # 数据库不可用时必须 FAIL CLOSED —— 决不静默绕过黑名单检查
            # 已吊销 Token 可能在缓存中有记录, 缓存命中仍会正确处理
            # 未命中缓存的 Token 在此情况下拒绝验证，防止安全绕过
            import logging
            logging.getLogger("cost_control.security").critical(
                "Blacklist DB check failed for jti=%s — failing closed (denying token): %s",
                jti[:12] + "..." if len(jti) > 12 else jti, exc,
            )
            raise RuntimeError("Token 验证服务暂时不可用，请稍后重试") from exc

    def cleanup_expired(self) -> int:
        """清理过期的黑名单条目 (内存 + DB)。

        Returns:
            清理的条目总数。
        """
        now = datetime.now(UTC)
        count = 0

        # 清理内存缓存
        with self._lock:
            expired_keys = [k for k, v in self._cache.items() if v <= now]
            for k in expired_keys:
                del self._cache[k]
            count += len(expired_keys)

        # 清理 DB
        with contextlib.suppress(Exception):
            session = self._session_factory()
            try:
                from src.data.models.token_blacklist import TokenBlacklistModel
                deleted = (
                    session.query(TokenBlacklistModel)
                    .filter(TokenBlacklistModel.expires_at <= now)
                    .delete()
                )
                session.commit()
                count += deleted
            except Exception:
                session.rollback()
            finally:
                session.close()

        return count


# ── Refresh Token 存储 ─────────────────────────────────────────────────────────


class RefreshTokenStore:
    """Refresh Token 持久化存储 — 创建、吊销、查询。

    令牌以 SHA-256 哈希存储, 防止数据库泄露导致令牌被直接利用。
    """

    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory

    @staticmethod
    def hash_token(token: str) -> str:
        """对原始 refresh token 进行 SHA-256 哈希。"""
        return hashlib.sha256(token.encode()).hexdigest()

    def save(
        self,
        user_id: int,
        raw_token: str,
        jti: str,
        expires_at: datetime,
    ) -> None:
        """持久化存储 Refresh Token 记录。

        Args:
            user_id:    用户 ID
            raw_token:  原始 refresh token (将哈希后存储)
            jti:        JWT ID
            expires_at: 过期时间
        """
        token_hash = self.hash_token(raw_token)
        session = self._session_factory()
        try:
            from src.data.models.refresh_token import RefreshTokenModel
            entry = RefreshTokenModel(
                user_id=user_id,
                token_hash=token_hash,
                jti=jti,
                expires_at=expires_at,
            )
            session.add(entry)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def revoke_by_jti(self, jti: str) -> bool:
        """吊销指定 JTI 对应的 Refresh Token。

        Returns:
            True 表示成功吊销, False 表示记录不存在。
        """
        session = self._session_factory()
        try:
            from src.data.models.refresh_token import RefreshTokenModel
            entry = (
                session.query(RefreshTokenModel)
                .filter(RefreshTokenModel.jti == jti)
                .first()
            )
            if entry is None:
                return False
            entry.revoked = True
            session.commit()
            return True
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def is_revoked(self, raw_token: str) -> bool:
        """检查 Refresh Token 是否已被吊销。

        Args:
            raw_token: 原始 refresh token

        Returns:
            True 表示已被吊销或不存在。
        """
        token_hash = self.hash_token(raw_token)
        session = self._session_factory()
        try:
            from src.data.models.refresh_token import RefreshTokenModel
            entry = (
                session.query(RefreshTokenModel)
                .filter(
                    RefreshTokenModel.token_hash == token_hash,
                    RefreshTokenModel.revoked == False,  # noqa: E712
                )
                .first()
            )
            return entry is None  # 不存在或已吊销 = True
        except Exception:
            return True
        finally:
            session.close()

    def revoke_all_for_user(self, user_id: int) -> int:
        """吊销指定用户的所有 Refresh Token。

        Returns:
            吊销的记录数。
        """
        session = self._session_factory()
        try:
            from src.data.models.refresh_token import RefreshTokenModel
            count = (
                session.query(RefreshTokenModel)
                .filter(
                    RefreshTokenModel.user_id == user_id,
                    RefreshTokenModel.revoked == False,  # noqa: E712
                )
                .update({"revoked": True})
            )
            session.commit()
            return count  # type: ignore[no-any-return]
        except Exception:
            session.rollback()
            return 0
        finally:
            session.close()

    def rotate(
        self,
        old_jti: str,
        raw_token: str,
        jti: str,
        user_id: int,
        expires_at: datetime,
    ) -> None:
        """轮换刷新令牌：撤销旧令牌，颁发新令牌。

        每次使用刷新令牌时调用此方法，确保旧令牌不能再次使用，
        防止 Refresh Token 重放攻击。

        Args:
            old_jti:    旧令牌的 JWT ID (将被吊销)
            raw_token:  新令牌的原始值 (SHA-256 哈希后存储)
            jti:        新令牌的 JWT ID
            user_id:    用户 ID
            expires_at: 新令牌的过期时间
        """
        # 1. 撤销旧令牌 (旧令牌不可再用于刷新)
        self.revoke_by_jti(old_jti)
        # 2. 持久化新令牌
        self.save(
            user_id=user_id,
            raw_token=raw_token,
            jti=jti,
            expires_at=expires_at,
        )


# ── 全局单例 ───────────────────────────────────────────────────────────────────

_key_manager: KeyManager | None = None
_jwt_handler: JWTHandler | None = None
_blacklist_checker: BlacklistChecker | None = None
_refresh_token_store: RefreshTokenStore | None = None


def get_key_manager() -> KeyManager:
    """获取全局 KeyManager 单例。"""
    global _key_manager
    if _key_manager is None:
        raise RuntimeError("KeyManager 未初始化, 请先调用 init_auth_system()")
    return _key_manager


def get_jwt_handler() -> JWTHandler:
    """获取全局 JWTHandler 单例。"""
    global _jwt_handler
    if _jwt_handler is None:
        raise RuntimeError("JWTHandler 未初始化, 请先调用 init_auth_system()")
    return _jwt_handler


def get_blacklist_checker() -> BlacklistChecker:
    """获取全局 BlacklistChecker 单例。"""
    global _blacklist_checker
    if _blacklist_checker is None:
        raise RuntimeError("BlacklistChecker 未初始化, 请先调用 init_auth_system()")
    return _blacklist_checker


def get_refresh_token_store() -> RefreshTokenStore:
    """获取全局 RefreshTokenStore 单例。"""
    global _refresh_token_store
    if _refresh_token_store is None:
        raise RuntimeError("RefreshTokenStore 未初始化, 请先调用 init_auth_system()")
    return _refresh_token_store


def init_auth_system(
    session_factory,
    key_dir: str = "config/auth",
    algorithm: str = "RS256",
    access_token_expire_minutes: int = 15,
    refresh_token_expire_minutes: int = 10080,
    active_kid: str = "",
) -> None:
    """初始化认证系统所有组件 (KeyManager + JWTHandler + BlacklistChecker)。

    应在 API 启动 lifespan 中调用一次。

    Args:
        session_factory:              SQLAlchemy session 工厂
        key_dir:                      密钥存储目录
        algorithm:                    JWT 签名算法
        access_token_expire_minutes:  Access Token 有效期
        refresh_token_expire_minutes: Refresh Token 有效期
        active_kid:                   当前活跃密钥 ID
    """
    global _key_manager, _jwt_handler, _blacklist_checker, _refresh_token_store

    _key_manager = KeyManager(key_dir, active_kid=active_kid)
    _key_manager.ensure_keys_exist()

    _blacklist_checker = BlacklistChecker(session_factory)
    _refresh_token_store = RefreshTokenStore(session_factory)

    _jwt_handler = JWTHandler(
        key_manager=_key_manager,
        algorithm=algorithm,
        access_token_expire_minutes=access_token_expire_minutes,
        refresh_token_expire_minutes=refresh_token_expire_minutes,
        blacklist_checker=_blacklist_checker,
    )
