"""Integration tests for Chat API Redis caching, conversational bypass, and invalidation."""

from unittest.mock import AsyncMock, patch
from httpx import AsyncClient
import pytest

from app.cache.cache_service import cache_service
from app.rag.llm_service import MockLLMService
from app.rag.rag_service import rag_service


@pytest.fixture
def enable_cache():
    """Enable cache service for integration tests and clean up after."""
    cache_service.is_enabled = True
    cache_service.reset_metrics()
    yield
    cache_service.is_enabled = None
    cache_service.reset_metrics()


@pytest.mark.asyncio
async def test_chat_query_cache_miss_then_hit(async_client: AsyncClient, enable_cache, monkeypatch):
    """
    Verify Cache-Aside flow in /api/v1/chat/query:
    1st request: Cache MISS -> executes RAG pipeline -> stores response in cache.
    2nd request: Cache HIT -> returns cached response directly.
    """
    in_memory_redis = {}
    upload = await async_client.post("/api/v1/documents/upload", files={
        "file": ("rotation.txt", b"The mandatory password rotation period is every 90 days.", "text/plain")
    })
    assert upload.status_code == 201
    monkeypatch.setattr(rag_service, "llm_service", MockLLMService(
        default_response="The mandatory password rotation period is every 90 days [S1]."
    ))

    async def mock_get(key):
        return in_memory_redis.get(key)

    async def mock_set(key, val, ex=None):
        in_memory_redis[key] = val
        return True

    with patch.object(cache_service, "get", side_effect=mock_get) as spy_get, \
         patch.object(cache_service, "set", side_effect=mock_set) as spy_set:

        payload = {
            "query": "What is the mandatory password rotation period?",
            "top_k": 3,
        }

        # First request (MISS)
        resp1 = await async_client.post("/api/v1/chat/query", json=payload)
        assert resp1.status_code == 200
        data1 = resp1.json()["data"]
        assert "answer" in data1
        assert data1["generation_mode"] == "llm"
        assert spy_get.call_count == 1
        assert spy_set.call_count == 1
        assert len(in_memory_redis) == 1

        # Second identical request (HIT)
        resp2 = await async_client.post("/api/v1/chat/query", json=payload)
        assert resp2.status_code == 200
        data2 = resp2.json()["data"]

        assert data1["answer"] == data2["answer"]
        assert spy_get.call_count == 2
        assert spy_set.call_count == 1  # set was NOT called again on HIT


@pytest.mark.asyncio
async def test_chat_query_conversational_bypass(async_client: AsyncClient, enable_cache):
    """
    Verify that conversational queries (conversation_id != None) completely bypass the cache.
    """
    with patch.object(cache_service, "get", new_callable=AsyncMock) as spy_get, \
         patch.object(cache_service, "set", new_callable=AsyncMock) as spy_set:
        created = await async_client.post("/api/v1/conversations", json={"title": "Cache bypass"})
        assert created.status_code == 201

        payload = {
            "query": "Which one is the most significant?",
            "conversation_id": created.json()["data"]["conversation_id"],
            "top_k": 3,
        }

        resp = await async_client.post("/api/v1/chat/query", json=payload)
        assert resp.status_code == 200

        # Neither get nor set should be called for conversational query
        assert spy_get.call_count == 0
        assert spy_set.call_count == 0


@pytest.mark.asyncio
async def test_chat_query_cache_stats_endpoint(async_client: AsyncClient):
    """Verify GET /api/v1/chat/cache/stats returns valid metrics envelope."""
    resp = await async_client.get("/api/v1/chat/cache/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "hits" in data["data"]
    assert "misses" in data["data"]
    assert "hit_rate" in data["data"]


@pytest.mark.asyncio
async def test_document_deletion_invalidates_cache(async_client: AsyncClient):
    """Verify that deleting a document triggers cache invalidation."""
    with patch.object(cache_service, "invalidate_all_rag_cache", new_callable=AsyncMock) as spy_invalidate:
        # Mock document delete
        with patch("app.services.document_service.document_service.delete_document", return_value=True):
            resp = await async_client.delete("/api/v1/documents/doc-to-delete-123")
            assert resp.status_code == 200
            assert spy_invalidate.call_count == 1


@pytest.mark.asyncio
async def test_redis_failure_does_not_fail_chat_request(async_client: AsyncClient, enable_cache):
    """Verify that Redis exceptions during chat query do not crash the endpoint (graceful fail-open)."""
    with patch.object(cache_service, "get", side_effect=Exception("Redis connection refused")):

        payload = {"query": "What is the policy?"}
        resp = await async_client.post("/api/v1/chat/query", json=payload)
        assert resp.status_code == 200
        assert "answer" in resp.json()["data"]
