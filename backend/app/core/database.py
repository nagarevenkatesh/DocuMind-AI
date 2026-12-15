"""Required async PostgreSQL connection and transaction management."""

from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.core.config import get_settings
from app.core.exceptions import DocuMindException
from app.core.logging import get_logger

logger = get_logger("database")
_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


@lru_cache(maxsize=1)
def _migration_heads() -> frozenset[str]:
    """Read the checked-in Alembic heads without connecting to PostgreSQL."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    script_directory = ScriptDirectory.from_config(Config(str(config_path)))
    return frozenset(script_directory.get_heads())


async def _schema_is_current(connection) -> bool:
    revision_table = await connection.scalar(text("SELECT to_regclass('public.alembic_version')"))
    if revision_table is None:
        return False
    current = frozenset((await connection.scalars(text("SELECT version_num FROM alembic_version"))).all())
    return current == _migration_heads()


def _database_url() -> str:
    settings = get_settings()
    url = (settings.DATABASE_URL or "").strip()
    if not url:
        raise DocuMindException("PostgreSQL is required but DATABASE_URL is not configured.", code="DATABASE_UNAVAILABLE", status_code=503)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    if not url.startswith("postgresql+psycopg://"):
        raise DocuMindException("DATABASE_URL must use PostgreSQL with the psycopg driver.", code="DATABASE_CONFIGURATION_ERROR", status_code=503)
    return url


def get_database_engine():
    global _engine, _session_factory
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            _database_url(),
            pool_pre_ping=True,
            pool_size=settings.DATABASE_POOL_SIZE,
            max_overflow=settings.DATABASE_MAX_OVERFLOW,
            pool_timeout=settings.DATABASE_POOL_TIMEOUT_SECONDS,
            connect_args={"connect_timeout": settings.DATABASE_CONNECT_TIMEOUT_SECONDS},
        )
        _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


@asynccontextmanager
async def session_scope() -> AsyncGenerator[AsyncSession, None]:
    """Yield a session and commit once; every failure rolls back and propagates."""
    get_database_engine()
    assert _session_factory is not None
    async with _session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception as exc:
            await session.rollback()
            if isinstance(exc, OperationalError):
                raise DocuMindException("PostgreSQL is unavailable; the operation was not completed.",
                                        code="DATABASE_UNAVAILABLE", status_code=503) from exc
            raise


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency with an explicit transaction boundary."""
    async with session_scope() as session:
        yield session


async def initialize_database() -> None:
    """Fail startup if PostgreSQL is not configured or cannot be reached."""
    engine = get_database_engine()
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
            if not await _schema_is_current(connection):
                raise DocuMindException(
                    "PostgreSQL schema is missing or behind the checked-in migrations; review and run 'alembic upgrade head'.",
                    code="DATABASE_SCHEMA_NOT_READY", status_code=503,
                )
    except SQLAlchemyError as exc:
        logger.error("PostgreSQL startup check failed (%s).", type(exc).__name__)
        raise DocuMindException("PostgreSQL is unavailable; the service cannot start.", code="DATABASE_UNAVAILABLE", status_code=503) from exc


async def check_database_health() -> str:
    try:
        engine = get_database_engine()
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
            if not await _schema_is_current(connection):
                return "unhealthy"
        return "healthy"
    except Exception:
        return "unhealthy"


async def close_database() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
