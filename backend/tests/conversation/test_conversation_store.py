"""Unit tests for InMemoryConversationStore."""

import pytest
from app.conversation.models import MessageRole
from app.conversation.store import InMemoryConversationStore
from app.core.exceptions import ResourceNotFoundException


def test_create_and_get_conversation():
    store = InMemoryConversationStore()
    conv = store.create_conversation(title="Test Chat")

    assert conv.conversation_id is not None
    assert conv.title == "Test Chat"
    assert len(conv.messages) == 0

    fetched = store.get_conversation(conv.conversation_id)
    assert fetched is not None
    assert fetched.conversation_id == conv.conversation_id


def test_add_and_retrieve_messages():
    store = InMemoryConversationStore()
    conv = store.create_conversation()

    msg1 = store.add_message(
        conversation_id=conv.conversation_id,
        role=MessageRole.USER,
        content="What is the leave policy?",
    )
    assert msg1.role == MessageRole.USER
    assert msg1.content == "What is the leave policy?"

    msg2 = store.add_message(
        conversation_id=conv.conversation_id,
        role=MessageRole.ASSISTANT,
        content="Employees receive 18 days of paid leave.",
    )
    assert msg2.role == MessageRole.ASSISTANT

    # Retrieve all
    messages = store.get_messages(conv.conversation_id)
    assert len(messages) == 2
    assert messages[0].content == "What is the leave policy?"
    assert messages[1].content == "Employees receive 18 days of paid leave."

    # Retrieve with limit
    recent = store.get_messages(conv.conversation_id, limit=1)
    assert len(recent) == 1
    assert recent[0].content == "Employees receive 18 days of paid leave."


def test_delete_and_clear_conversations():
    store = InMemoryConversationStore()
    conv1 = store.create_conversation(title="Chat 1")
    conv2 = store.create_conversation(title="Chat 2")

    assert len(store.list_conversations()) == 2

    # Delete conv1
    assert store.delete_conversation(conv1.conversation_id) is True
    assert store.get_conversation(conv1.conversation_id) is None
    assert len(store.list_conversations()) == 1

    # Delete non-existent
    assert store.delete_conversation("non-existent-id") is False

    # Clear
    store.clear()
    assert len(store.list_conversations()) == 0


def test_get_messages_non_existent_conversation_raises_404():
    store = InMemoryConversationStore()
    with pytest.raises(ResourceNotFoundException) as exc_info:
        store.get_messages("non-existent-uuid")
    assert "Conversation" in str(exc_info.value.message)
