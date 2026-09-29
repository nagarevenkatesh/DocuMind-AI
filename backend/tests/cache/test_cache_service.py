"""Unit tests for CacheService operations, metrics, and error resilience."""

import json
from unittest.mock import AsyncMock, MagicMock
import pytest
from redis.exceptions import ConnectionError, RedisError

from app.cache.cache_service import CacheService
from app.cache.redis_client import RedisClient


@pytest.fixture
def mock_redis_client():
    """Create a mock Redis client for isolated unit testing."""
    client_mock = MagicMock(spec=RedisClient)
    client_mock.settings = MagicMock()
    client_mock.settings.REDIS_ENABLED = True
    client_mock.settings.REDIS_TTL_SECONDS = 300

    # Underlying async redis instance mock
    inner_redis = AsyncMock()
    client_mock.get_client = AsyncMock(return_value=inner_redis)
    client_mock.ping = AsyncMock(return_value=True)

    return client_mock, inner_redis


@pytest.mark.asyncio
async def test_cache_service_set_and_get_hit(mock_redis_client):
    """Verify storing and retrieving items resulting in a cache HIT."""
    client_mock, inner_redis = mock_redis_client
    cache_svc = CacheService(client=client_mock)
    cache_svc.settings.REDIS_ENABLED = True

    # Setup mock return for get
    sample_data = {"answer": "Passwords must be 14 chars.", "sources": []}
    inner_redis.get.return_value = json.dumps(sample_data)

    # Test set
    success = await cache_svc.set("rag:test_key", sample_data, ttl_seconds=60)
    assert success is True
    inner_redis.set.assert_awaited_once_with("rag:test_key", json.dumps(sample_data), ex=60)

    # Test get
    retrieved = await cache_svc.get("rag:test_key")
    assert retrieved == sample_data

    metrics = cache_svc.get_metrics()
    assert metrics["hits"] == 1
    assert metrics["misses"] == 0
    assert metrics["hit_rate"] == 1.0


@pytest.mark.asyncio
async def test_cache_service_get_miss(mock_redis_client):
    """Verify cache MISS tracking when key does not exist."""
    client_mock, inner_redis = mock_redis_client
    cache_svc = CacheService(client=client_mock)
    cache_svc.settings.REDIS_ENABLED = True

    inner_redis.get.return_value = None

    retrieved = await cache_svc.get("rag:non_existent_key")
    assert retrieved is None

    metrics = cache_svc.get_metrics()
    assert metrics["hits"] == 0
    assert metrics["misses"] == 1
    assert metrics["hit_rate"] == 0.0


@pytest.mark.asyncio
async def test_cache_service_delete_and_pattern(mock_redis_client):
    """Verify single delete and pattern-based non-blocking invalidation."""
    client_mock, inner_redis = mock_redis_client
    cache_svc = CacheService(client=client_mock)
    cache_svc.settings.REDIS_ENABLED = True

    # Test delete
    inner_redis.delete.return_value = 1
    deleted = await cache_svc.delete("rag:key_1")
    assert deleted is True

    # Test delete pattern using async scan generator
    async def mock_scan(match, count):
        for k in ["rag:k1", "rag:k2"]:
            yield k

    inner_redis.scan_iter = mock_scan
    inner_redis.delete.return_value = 2

    count = await cache_svc.invalidate_all_rag_cache()
    assert count == 2


@pytest.mark.asyncio
async def test_cache_service_redis_failure_resilience(mock_redis_client):
    """Verify that Redis exceptions fail open (return None/False) without crashing."""
    client_mock, inner_redis = mock_redis_client
    cache_svc = CacheService(client=client_mock)
    cache_svc.settings.REDIS_ENABLED = True

    inner_redis.get.side_effect = ConnectionError("Redis server connection lost")
    inner_redis.set.side_effect = ConnectionError("Redis write failed")

    # get should return None safely
    res_get = await cache_svc.get("rag:failing_key")
    assert res_get is None

    # set should return False safely
    res_set = await cache_svc.set("rag:failing_key", {"data": 123})
    assert res_set is False

    metrics = cache_svc.get_metrics()
    assert metrics["errors"] == 2


@pytest.mark.asyncio
async def test_cache_service_disabled_behavior():
    """Verify that when REDIS_ENABLED=False, all operations safely return None/False immediately."""
    client_mock = MagicMock(spec=RedisClient)
    client_mock.settings = MagicMock()
    client_mock.settings.REDIS_ENABLED = False

    cache_svc = CacheService(client=client_mock)
    cache_svc.is_enabled = False

    assert cache_svc.is_enabled is False
    assert await cache_svc.get("rag:any_key") is None
    assert await cache_svc.set("rag:any_key", {"a": 1}) is False
    assert await cache_svc.health_check() == "disabled"
