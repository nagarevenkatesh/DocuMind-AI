"""Database connection management and health probe module."""

import asyncio
from typing import AsyncGenerator, Optional
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("database")

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def get_database_engine() -> Optional[AsyncEngine]:
    """Retrieve or lazily initialize the asynchronous SQLAlchemy engine."""
    global _engine, _session_factory
    settings = get_settings()

    if not settings.DATABASE_URL or not settings.DATABASE_URL.strip():
        return None

    if _engine is None:
        db_url = settings.DATABASE_URL.strip()
        # Ensure asyncpg / aiosqlite protocol prefixes if standard prefixes provided
        if db_url.startswith("postgresql://"):
            db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)
        elif db_url.startswith("sqlite://") and not db_url.startswith("sqlite+aiosqlite://"):
            db_url = db_url.replace("sqlite://", "sqlite+aiosqlite://", 1)

        try:
            _engine = create_async_engine(
                db_url,
                echo=False,
                pool_pre_ping=True,
                pool_size=settings.DATABASE_POOL_SIZE if "sqlite" not in db_url else 5,
                max_overflow=10 if "sqlite" not in db_url else 0,
            )
            _session_factory = async_sessionmaker(
                bind=_engine,
                autoflush=False,
                expire_on_commit=False,
                class_=AsyncSession,
            )
            logger.info("Initialized asynchronous database engine connection pool.")
        except Exception as e:
            logger.error(f"Failed to initialize database engine: {e}")
            _engine = None
            _session_factory = None

    return _engine


async def get_db_session() -> AsyncGenerator[Optional[AsyncSession], None]:
    """Provide a transactional asynchronous database session with guaranteed closure."""
    get_database_engine()
    if _session_factory is None:
        yield None
        return

    session: AsyncSession = _session_factory()
    try:
        yield session
        await session.commit()
    except Exception as exc:
        await session.rollback()
        logger.error(f"Database session transaction rolled back due to error: {exc}")
        raise exc
    finally:
        await session.close()


async def check_database_health(timeout_seconds: float = 2.0) -> str:
    """
    Perform a lightweight database connectivity check using 'SELECT 1'.
    Returns: 'healthy', 'unhealthy', or 'disabled'.
    """
    settings = get_settings()
    if not settings.DATABASE_URL or not settings.DATABASE_URL.strip():
        return "disabled"

    engine = get_database_engine()
    if engine is None:
        return "unhealthy"

    try:
        async with asyncio.timeout(timeout_seconds):
            async with engine.connect() as conn:
                result = await conn.execute(text("SELECT 1"))
                row = result.scalar()
                if row == 1:
                    return "healthy"
                return "unhealthy"
    except Exception as err:
        logger.warning(f"Database health check probe failed: {err}")
        return "unhealthy"


async def close_database() -> None:
    """Dispose of the database engine and release all pooled connections."""
    global _engine, _session_factory
    if _engine is not None:
        logger.info("Disposing database connection pool...")
        await _engine.dispose()
        _engine = None
        _session_factory = None
