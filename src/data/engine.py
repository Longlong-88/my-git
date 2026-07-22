"""SQLAlchemy 引擎和会话工厂。

读取数据库配置并创建适配方言的引擎：
- 设置 DATABASE_URL 时使用 PostgreSQL
- 仅设置 COST_CONTROL_DB_PATH 时使用 SQLite（旧版/开发）
"""

import os
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB_PATH = str(PROJECT_ROOT / "data" / "cost_control.db")

_engine: Engine | None = None
_session_factory: sessionmaker | None = None


def _build_database_url() -> str:
    """Resolve the SQLAlchemy database URL from environment / config."""
    url = os.environ.get("DATABASE_URL", "")
    if url:
        return url

    db_path = os.environ.get("COST_CONTROL_DB_PATH", DEFAULT_DB_PATH)
    # Normalise backslashes for Windows paths in sqlite:/// URL
    db_path = db_path.replace("\\", "/")
    return f"sqlite:///{db_path}"


def _get_engine_kwargs(database_url: str) -> dict:
    """Return engine creation kwargs tuned per dialect."""
    kwargs: dict = {"echo": os.environ.get("COST_CONTROL_DB_ECHO", "").lower() == "true"}

    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        kwargs["pool_size"] = int(os.environ.get("COST_CONTROL_DB_POOL_SIZE", "5"))
        # Note: SQLite uses SingletonThreadPool when check_same_thread=False,
        # so pool_recycle/pool_timeout are not supported on this dialect.
    else:
        # PostgreSQL / other server dialects
        kwargs["pool_size"] = int(os.environ.get("COST_CONTROL_DB_POOL_SIZE", "10"))
        kwargs["max_overflow"] = int(os.environ.get("COST_CONTROL_DB_MAX_OVERFLOW", "5"))
        kwargs["pool_pre_ping"] = True
        kwargs["pool_recycle"] = int(os.environ.get("COST_CONTROL_DB_POOL_RECYCLE", "3600"))
        kwargs["pool_timeout"] = int(os.environ.get("COST_CONTROL_DB_POOL_TIMEOUT", "30"))

    return kwargs


def create_engine_from_config(database_url: str | None = None) -> Engine:
    """Create and return a SQLAlchemy Engine."""
    global _engine, _session_factory

    url = database_url or _build_database_url()
    kwargs = _get_engine_kwargs(url)

    engine = create_engine(url, **kwargs)

    # Enable WAL mode for SQLite
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record):  # noqa: ARG001
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    _engine = engine
    _session_factory = sessionmaker(bind=engine)
    return engine


def get_engine() -> Engine:
    """Return the global SQLAlchemy Engine (creating it if necessary)."""
    global _engine
    if _engine is None:
        create_engine_from_config()
    assert _engine is not None
    return _engine


def get_session() -> Session:
    """Return a new SQLAlchemy Session."""
    global _session_factory
    if _session_factory is None:
        get_engine()
    assert _session_factory is not None
    session: Session = _session_factory()
    return session


def get_dialect_name() -> str:
    """Return the current database dialect name (e.g. 'sqlite', 'postgresql')."""
    return get_engine().dialect.name


def reset_engine() -> None:
    """Dispose of the current engine (for testing)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
        _engine = None
    _session_factory = None
