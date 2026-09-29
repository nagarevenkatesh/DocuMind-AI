"""In-memory conversation store for multi-turn chat sessions and message history."""

import threading
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, List, Optional
from uuid import uuid4

from app.conversation.models import ChatMessage, Conversation, MessageRole
from app.core.exceptions import ResourceNotFoundException
from app.core.logging import get_logger
from app.schemas.rag import RAGSource

logger = get_logger("conversation.store")


class BaseConversationStore(ABC):
    """Abstract interface for conversation session storage."""

    @abstractmethod
    def create_conversation(
        self,
        title: Optional[str] = None,
        conversation_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Conversation:
        """Create and store a new conversation session."""
        pass

    @abstractmethod
    def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        """Retrieve conversation by UUID."""
        pass

    @abstractmethod
    def list_conversations(self, user_id: Optional[str] = None) -> List[Conversation]:
        """List stored conversations."""
        pass

    @abstractmethod
    def add_message(
        self,
        conversation_id: str,
        role: MessageRole,
        content: str,
        sources: Optional[List[RAGSource]] = None,
        metadata: Optional[Dict] = None,
    ) -> ChatMessage:
        """Append a message turn to a conversation."""
        pass

    @abstractmethod
    def get_messages(
        self, conversation_id: str, limit: Optional[int] = None
    ) -> List[ChatMessage]:
        """Retrieve message history for a conversation."""
        pass

    @abstractmethod
    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation by UUID."""
        pass

    @abstractmethod
    def clear(self) -> None:
        """Purge all conversations from store."""
        pass


class InMemoryConversationStore(BaseConversationStore):
    """
    Thread-safe in-memory conversation storage for development and testing.
    Kept behind BaseConversationStore interface for future PostgreSQL replacement.
    """

    def __init__(self) -> None:
        self._conversations: Dict[str, Conversation] = {}
        self._lock = threading.Lock()

    def create_conversation(
        self,
        title: Optional[str] = None,
        conversation_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Conversation:
        conv_id = conversation_id or str(uuid4())
        conv_title = title.strip() if title and title.strip() else "New Conversation"

        conv = Conversation(
            conversation_id=conv_id,
            title=conv_title,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            messages=[],
            user_id=user_id,
        )

        with self._lock:
            self._conversations[conv_id] = conv

        logger.info(f"Created conversation '{conv_id}' [user={user_id}] with title '{conv_title}'.")
        return conv

    def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        with self._lock:
            return self._conversations.get(conversation_id)

    def list_conversations(self, user_id: Optional[str] = None) -> List[Conversation]:
        with self._lock:
            all_convs = list(self._conversations.values())
            if user_id:
                filtered = [c for c in all_convs if c.user_id == user_id or c.user_id is None]
            else:
                filtered = all_convs

            # Return sorted by updated_at descending
            return sorted(
                filtered,
                key=lambda c: c.updated_at,
                reverse=True,
            )

    def add_message(
        self,
        conversation_id: str,
        role: MessageRole,
        content: str,
        sources: Optional[List[RAGSource]] = None,
        metadata: Optional[Dict] = None,
    ) -> ChatMessage:
        with self._lock:
            if conversation_id not in self._conversations:
                # Auto-create if not present
                self._conversations[conversation_id] = Conversation(
                    conversation_id=conversation_id,
                    title=f"Chat {conversation_id[:8]}",
                    created_at=datetime.now(timezone.utc),
                    updated_at=datetime.now(timezone.utc),
                    messages=[],
                )

            conv = self._conversations[conversation_id]
            msg = ChatMessage(
                message_id=str(uuid4()),
                conversation_id=conversation_id,
                role=role,
                content=content,
                timestamp=datetime.now(timezone.utc),
                sources=sources or [],
                metadata=metadata or {},
            )
            conv.messages.append(msg)
            conv.updated_at = datetime.now(timezone.utc)

            # Auto-title conversation from first user message if default
            if conv.title == "New Conversation" and role == MessageRole.USER:
                preview = content.strip().split("\n")[0][:50]
                conv.title = preview if preview else "New Conversation"

        logger.debug(
            f"Appended message [{msg.message_id}] role={role.value} to conversation '{conversation_id}'."
        )
        return msg

    def get_messages(
        self, conversation_id: str, limit: Optional[int] = None
    ) -> List[ChatMessage]:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if not conv:
                raise ResourceNotFoundException(
                    resource_type="Conversation",
                    resource_id=conversation_id,
                )
            messages = list(conv.messages)

        if limit is not None and limit > 0:
            return messages[-limit:]
        return messages

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._lock:
            if conversation_id in self._conversations:
                del self._conversations[conversation_id]
                logger.info(f"Deleted conversation '{conversation_id}'.")
                return True
            return False

    def clear(self) -> None:
        with self._lock:
            self._conversations.clear()
        logger.info("Cleared all conversation records from memory.")


# Global singleton store instance
conversation_store = InMemoryConversationStore()
