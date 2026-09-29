"""Cache service providing safe, resilient get/set/delete operations and hit rate observability."""

import json
from typing import Any, Dict, List, Optional
from redis.exceptions import RedisError

from app.cache.cache_keys import get_rag_global_pattern
from app.cache.redis_client import RedisClient, redis_client
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("cache.service")


class CacheService:
    """
    High-level cache abstraction providing:
    - Safe JSON serialization / deserialization
    - Resilient fallback on Redis disconnection or failure
    - Cache hit/miss/error metrics tracking
    - Pattern-based bulk invalidation
    """

    def __init__(self, client: Optional[RedisClient] = None) -> None:
        self.settings = get_settings()
        self.redis_client = client or redis_client
        self._enabled_override: Optional[bool] = None

        # In-memory observability counters
        self._hits: int = 0
        self._misses: int = 0
        self._errors: int = 0

    @property
    def is_enabled(self) -> bool:
        """Check if Redis caching is enabled in settings or explicitly overridden."""
        if self._enabled_override is not None:
            return self._enabled_override
        return bool(self.settings.REDIS_ENABLED)

    @is_enabled.setter
    def is_enabled(self, value: Optional[bool]) -> None:
        """Override enabled state for testing or dynamic configuration."""
        self._enabled_override = value

    @is_enabled.deleter
    def is_enabled(self) -> None:
        """Reset enabled state override."""
        self._enabled_override = None

    async def get(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve and deserialize JSON object from Redis by key.
        Returns None on cache miss, disabled cache, or Redis failure.
        """
        if not self.is_enabled:
            return None

        try:
            client = await self.redis_client.get_client()
            if client is None:
                return None

            raw_val = await client.get(key)
            if raw_val is None:
                self._misses += 1
                logger.debug(f"Cache MISS for key: '{key}'")
                return None

            data = json.loads(raw_val)
            self._hits += 1
            logger.debug(f"Cache HIT for key: '{key}'")
            return data

        except (RedisError, Exception) as err:
            self._errors += 1
            logger.warning(f"Redis get error for key '{key}' (failing open): {err}")
            return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: Optional[int] = None,
    ) -> bool:
        """
        Serialize and store object in Redis with expiration TTL.
        Returns True on success, False on disabled cache or failure.
        """
        if not self.is_enabled:
            return False

        effective_ttl = ttl_seconds if ttl_seconds is not None else self.settings.REDIS_TTL_SECONDS

        try:
            client = await self.redis_client.get_client()
            if client is None:
                return False

            serialized = json.dumps(value, ensure_ascii=False)
            await client.set(key, serialized, ex=effective_ttl)
            logger.debug(f"Cache SET for key: '{key}' (TTL={effective_ttl}s)")
            return True

        except (RedisError, Exception) as err:
            self._errors += 1
            logger.warning(f"Redis set error for key '{key}' (failing open): {err}")
            return False

    async def delete(self, key: str) -> bool:
        """Delete a single key from Redis."""
        if not self.is_enabled:
            return False

        try:
            client = await self.redis_client.get_client()
            if client is None:
                return False

            res = await client.delete(key)
            return bool(res > 0)

        except (RedisError, Exception) as err:
            self._errors += 1
            logger.warning(f"Redis delete error for key '{key}': {err}")
            return False

    async def delete_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching the specified pattern using non-blocking SCAN.
        Returns count of keys successfully removed.
        """
        if not self.is_enabled:
            return 0

        deleted_count = 0
        try:
            client = await self.redis_client.get_client()
            if client is None:
                return 0

            keys_to_delete: List[str] = []
            async for k in client.scan_iter(match=pattern, count=100):
                keys_to_delete.append(k)

            if keys_to_delete:
                deleted_count = await client.delete(*keys_to_delete)
                logger.info(f"Invalidated {deleted_count} cache keys matching pattern '{pattern}'")

            return deleted_count

        except (RedisError, Exception) as err:
            self._errors += 1
            logger.warning(f"Redis delete_pattern error for pattern '{pattern}': {err}")
            return 0

    async def invalidate_all_rag_cache(self) -> int:
        """Invalidate all cached RAG query responses across all documents and users."""
        pattern = get_rag_global_pattern()
        return await self.delete_pattern(pattern)

    async def health_check(self) -> str:
        """
        Check operational health of the Redis cache backend.
        Returns: 'healthy', 'unhealthy', or 'disabled'.
        """
        if not self.is_enabled:
            return "disabled"

        is_alive = await self.redis_client.ping()
        return "healthy" if is_alive else "unhealthy"

    def get_metrics(self) -> Dict[str, Any]:
        """Return runtime cache observability metrics."""
        total = self._hits + self._misses
        hit_rate = (self._hits / total) if total > 0 else 0.0

        return {
            "enabled": self.is_enabled,
            "hits": self._hits,
            "misses": self._misses,
            "errors": self._errors,
            "total_requests": total,
            "hit_rate": round(hit_rate, 4),
            "hit_rate_percentage": f"{hit_rate * 100:.1f}%",
        }

    def reset_metrics(self) -> None:
        """Reset internal metrics counters."""
        self._hits = 0
        self._misses = 0
        self._errors = 0


# Global singleton cache service
cache_service = CacheService()
