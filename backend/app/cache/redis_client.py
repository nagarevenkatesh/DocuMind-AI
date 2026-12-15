"""Async Redis client wrapper with connection pooling, timeout handling, and graceful fallbacks."""

from typing import Optional
import redis.asyncio as aioredis
from redis.exceptions import ConnectionError, RedisError, TimeoutError

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("cache.redis")


class RedisClient:
    """Manages asynchronous Redis connection pool and provides resilient client access."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self.settings = get_settings()
        self.redis_url = redis_url or self.settings.REDIS_URL
        self._client: Optional[aioredis.Redis] = None
        self._is_connected: bool = False

    async def get_client(self) -> Optional[aioredis.Redis]:
        """
        Retrieve or initialize the async Redis connection client.
        Returns None if Redis is disabled in configuration.
        """
        if not self.settings.REDIS_ENABLED:
            return None

        if self._client is not None:
            return self._client

        try:
            self._client = aioredis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_timeout=self.settings.REDIS_CONNECT_TIMEOUT_SECONDS,
                socket_connect_timeout=self.settings.REDIS_CONNECT_TIMEOUT_SECONDS,
                max_connections=20,
            )
            self._is_connected = True
            logger.info("Initialized async Redis client connection.")
            return self._client
        except Exception as err:
            logger.warning("Failed to initialize Redis client connection (%s).", type(err).__name__)
            self._client = None
            self._is_connected = False
            return None

    async def ping(self) -> bool:
        """
        Check if Redis instance is reachable and responsive.
        Returns True if PING succeeds, False otherwise.
        """
        if not self.settings.REDIS_ENABLED:
            return False

        try:
            client = await self.get_client()
            if client is None:
                return False
            res = await client.ping()
            return bool(res)
        except (ConnectionError, TimeoutError, RedisError, Exception) as err:
            logger.debug("Redis ping probe failed (%s).", type(err).__name__)
            return False

    async def close(self) -> None:
        """Close active Redis connections in the pool."""
        if self._client is not None:
            try:
                await self._client.aclose()
                logger.info("Closed Redis connection pool.")
            except Exception as err:
                logger.debug("Redis close failed (%s).", type(err).__name__)
            finally:
                self._client = None
                self._is_connected = False


# Global singleton instance
redis_client = RedisClient()
