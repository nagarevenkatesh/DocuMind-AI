"""PostgreSQL integration tests for durable conversation and message storage."""

import pytest
from httpx import AsyncClient

from app.conversation.models import MessageRole
from app.conversation.store import conversation_store
from app.core.exceptions import ResourceNotFoundException


@pytest.mark.asyncio
async def test_create_append_read_delete_conversation(async_client: AsyncClient):
    user = (await async_client.get("/api/v1/auth/me")).json()["data"]
    store = conversation_store
    conv = await store.create_conversation(user_id=user["user_id"], title="Test Chat")
    assert conv.conversation_id and conv.title == "Test Chat" and not conv.messages

    first = await store.add_message(conv.conversation_id, MessageRole.USER, "What is the leave policy?")
    second = await store.add_message(conv.conversation_id, MessageRole.ASSISTANT, "Employees receive 18 days.")
    assert first.role == MessageRole.USER
    assert second.content == "Employees receive 18 days."
    messages = await store.get_messages(conv.conversation_id, user_id=user["user_id"])
    assert [message.content for message in messages] == ["What is the leave policy?", "Employees receive 18 days."]
    assert len(await store.get_messages(conv.conversation_id, user_id=user["user_id"], limit=1)) == 1

    assert await store.delete_conversation(conv.conversation_id)
    assert await store.get_conversation(conv.conversation_id, user_id=user["user_id"]) is None
    assert not await store.delete_conversation("non-existent-id")


@pytest.mark.asyncio
async def test_missing_conversation_messages_returns_404(async_client: AsyncClient):
    user = (await async_client.get("/api/v1/auth/me")).json()["data"]
    with pytest.raises(ResourceNotFoundException):
        await conversation_store.get_messages("missing", user_id=user["user_id"])
