"""Integration tests for conversations REST API endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient
from app.conversation.store import conversation_store
from app.main import app


@pytest.fixture(autouse=True)
def clear_conversations():
    conversation_store.clear()
    yield
    conversation_store.clear()


@pytest.mark.asyncio
async def test_create_and_get_conversation_api():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Create conversation
        res = await client.post("/api/v1/conversations", json={"title": "Test Security Chat"})
        assert res.status_code == 201
        data = res.json()["data"]
        conv_id = data["conversation_id"]
        assert data["title"] == "Test Security Chat"
        assert data["message_count"] == 0

        # 2. Get conversation
        res_get = await client.get(f"/api/v1/conversations/{conv_id}")
        assert res_get.status_code == 200
        assert res_get.json()["data"]["conversation_id"] == conv_id

        # 3. List conversations
        res_list = await client.get("/api/v1/conversations")
        assert res_list.status_code == 200
        assert res_list.json()["data"]["total"] == 1


@pytest.mark.asyncio
async def test_delete_conversation_api():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Create
        res = await client.post("/api/v1/conversations", json={"title": "To Delete"})
        conv_id = res.json()["data"]["conversation_id"]

        # Delete
        del_res = await client.delete(f"/api/v1/conversations/{conv_id}")
        assert del_res.status_code == 200
        assert del_res.json()["data"]["deleted"] is True

        # Verify 404 on get
        get_res = await client.get(f"/api/v1/conversations/{conv_id}")
        assert get_res.status_code == 404


@pytest.mark.asyncio
async def test_get_non_existent_conversation_returns_404():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/v1/conversations/non-existent-uuid-1234")
        assert res.status_code == 404
        assert "not found" in res.json()["error"]["message"].lower()
