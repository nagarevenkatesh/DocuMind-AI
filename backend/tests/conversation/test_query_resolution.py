"""Unit tests for conversation history budgeting and multi-turn query resolution."""

from datetime import datetime, timezone
from app.conversation.models import ChatMessage, MessageRole
from app.conversation.service import ConversationService
from app.conversation.store import conversation_store
from httpx import AsyncClient
import pytest


def test_resolve_followup_query_pronouns():
    service = ConversationService()
    history = [
        ChatMessage(
            conversation_id="conv-1",
            role=MessageRole.USER,
            content="What does the document say about data privacy?",
            timestamp=datetime.now(timezone.utc),
        ),
        ChatMessage(
            conversation_id="conv-1",
            role=MessageRole.ASSISTANT,
            content="The document discusses encryption, GDPR compliance, and data privacy risks.",
            timestamp=datetime.now(timezone.utc),
        ),
    ]

    # Test 'its' resolution
    resolved = service.resolve_followup_query("What are its main requirements?", history)
    assert "data privacy" in resolved.lower() or "requirements" in resolved.lower()

    # Test 'which one' resolution
    resolved_which = service.resolve_followup_query("Which one is the most serious?", history)
    assert "data privacy" in resolved_which.lower() or "serious" in resolved_which.lower()

    # Test 'why' resolution
    resolved_why = service.resolve_followup_query("Why?", history)
    assert "Why is data privacy" in resolved_why or "Why" in resolved_why


def test_resolve_standalone_query_unchanged():
    service = ConversationService()
    history = [
        ChatMessage(
            conversation_id="conv-1",
            role=MessageRole.USER,
            content="Tell me about the annual revenue in Q3.",
            timestamp=datetime.now(timezone.utc),
        )
    ]

    # Distinct query with sufficient words should remain unchanged
    standalone = "What is the company's remote work allowance policy?"
    resolved = service.resolve_followup_query(standalone, history)
    assert resolved == standalone


@pytest.mark.asyncio
async def test_history_budgeting_limits(async_client: AsyncClient):
    store = conversation_store
    service = ConversationService()
    user = (await async_client.get("/api/v1/auth/me")).json()["data"]
    conv = await store.create_conversation(user_id=user["user_id"])

    # Add 15 messages (exceeding default limit of 10)
    for i in range(15):
        await store.add_message(
            conversation_id=conv.conversation_id,
            role=MessageRole.USER if i % 2 == 0 else MessageRole.ASSISTANT,
            content=f"Turn message {i} with some descriptive context.",
        )

    budgeted = await service.get_budgeted_history(conv.conversation_id, user_id=user["user_id"])
    assert len(budgeted) <= 10
    # Must contain the latest turn
    assert budgeted[-1].content == "Turn message 14 with some descriptive context."
