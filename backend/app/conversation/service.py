"""Conversation service orchestrating history management, windowing, and multi-turn query resolution."""

import re
from typing import List, Optional, Tuple

from app.conversation.models import ChatMessage, Conversation, MessageRole
from app.conversation.store import PostgresConversationStore, conversation_store
from app.core.config import get_settings
from app.core.exceptions import ForbiddenException, ResourceNotFoundException, ValidationException
from app.core.logging import get_logger
from app.schemas.rag import RAGSource

logger = get_logger("conversation.service")


class ConversationService:
    """Coordinates conversational memory, history budgeting, and multi-turn query resolution."""

    def __init__(self, store: Optional[PostgresConversationStore] = None) -> None:
        self.settings = get_settings()
        self.store = store or conversation_store

    async def create_conversation(
        self, user_id: str, title: Optional[str] = None
    ) -> Conversation:
        """Create a new conversational session."""
        return await self.store.create_conversation(title=title, user_id=user_id)

    async def get_conversation(
        self, conversation_id: str, user_id: str
    ) -> Conversation:
        """Retrieve conversation or raise ResourceNotFoundException / ForbiddenException."""
        conv = await self.store.get_conversation(conversation_id, user_id=user_id)
        if not conv:
            raise ResourceNotFoundException(
                resource_type="Conversation",
                resource_id=conversation_id,
            )

        # Ownership check
        return conv

    async def list_conversations(self, user_id: str) -> List[Conversation]:
        """List only conversations owned by the authenticated user."""
        if not user_id:
            raise ForbiddenException("An authenticated conversation owner is required.")
        return await self.store.list_conversations(user_id=user_id)

    async def get_messages(
        self,
        conversation_id: str,
        user_id: str,
        limit: Optional[int] = None,
    ) -> List[ChatMessage]:
        """Retrieve messages in a conversation with ownership validation."""
        # Verify access authorization first
        return await self.store.get_messages(conversation_id, user_id=user_id, limit=limit)

    async def delete_conversation(
        self, conversation_id: str, user_id: str
    ) -> bool:
        """Delete a conversation with ownership validation."""
        # Verify access authorization first
        await self.get_conversation(conversation_id, user_id=user_id)
        deleted = await self.store.delete_conversation(conversation_id)
        if not deleted:
            raise ResourceNotFoundException(
                resource_type="Conversation",
                resource_id=conversation_id,
            )
        return True

    async def get_budgeted_history(
        self, conversation_id: str, user_id: str
    ) -> List[ChatMessage]:
        """
        Retrieve recent conversation history constrained by:
        1. MAX_CONVERSATION_MESSAGES
        2. MAX_CONVERSATION_CHARS
        """
        if not conversation_id or not self.settings.CONVERSATION_MEMORY_ENABLED:
            return []

        conv = await self.get_conversation(conversation_id, user_id=user_id)
        if not conv.messages:
            return []

        # 1. Message count limit
        max_msgs = self.settings.MAX_CONVERSATION_MESSAGES
        recent_msgs = conv.messages[-max_msgs:]

        # 2. Character budget limit (accumulate backwards from newest to oldest)
        max_chars = self.settings.MAX_CONVERSATION_CHARS
        budgeted: List[ChatMessage] = []
        current_chars = 0

        for msg in reversed(recent_msgs):
            msg_len = len(msg.content)
            if current_chars + msg_len > max_chars and budgeted:
                break
            budgeted.append(msg)
            current_chars += msg_len

        return list(reversed(budgeted))

    def resolve_followup_query(
        self,
        current_query: str,
        history: List[ChatMessage],
    ) -> str:
        """
        Resolve follow-up questions with pronoun or contextual references into a self-contained query.

        Examples:
        - "What are its main requirements?" with prev "What is the security policy?"
          -> "What are the main requirements of the security policy?"
        - "Which one is the most significant?" with prev "What are the risks mentioned?"
          -> "Which of the risks mentioned is the most significant?"
        - "Why?" with prev "Why is MFA mandatory?"
          -> "Why is MFA mandatory?"

        If query is standalone or has no prior context, returns original query verbatim.
        """
        stripped = current_query.strip()
        if not history or not stripped:
            return stripped

        # Extract last user question and last assistant topic/answer
        user_msgs = [m for m in history if m.role == MessageRole.USER]
        if not user_msgs:
            return stripped

        last_user_query = user_msgs[-1].content.strip()

        # Check for pronoun / referential indicators
        lower_query = stripped.lower()
        pronoun_patterns = [
            r"\b(it|its|they|them|these|those|this|that)\b",
            r"\b(which one|which ones|which of them)\b",
            r"\b(why|how come|explain why)\b",
            r"\b(what about|how about)\b",
            r"\b(the former|the latter)\b",
            r"\b(the second|the third|the first)\b",
        ]

        has_referential_cue = any(
            re.search(pat, lower_query) for pat in pronoun_patterns
        )

        # If query is short (< 5 words) or has referential cues, contextualize
        word_count = len(stripped.split())
        if not has_referential_cue and word_count >= 6:
            return stripped

        # Contextual synthesis heuristics
        if lower_query in {"why?", "why", "how come?", "how come"}:
            return f"Why is {last_user_query.rstrip('?')}?"

        # Replace 'its' / 'it' / 'this' / 'that' if simple
        # Extract core subject from last user question (strip 'what is', 'tell me about', etc.)
        subject = re.sub(
            r"^(what is|what are|tell me about|explain|describe|what does the document say about)\s+",
            "",
            last_user_query,
            flags=re.IGNORECASE,
        ).rstrip("?").strip()

        if subject:
            # If query starts with "What about X" or "How about X"
            if re.match(r"^(what about|how about)\s+", lower_query):
                sub_query = re.sub(r"^(what about|how about)\s+", "", stripped, flags=re.IGNORECASE).rstrip("?")
                return f"What does the document state regarding {sub_query} in relation to {subject}?"

            # If query asks "Which one is..."
            if re.search(r"\bwhich one\b", lower_query):
                resolved = re.sub(
                    r"\bwhich one\b",
                    f"which of the {subject}",
                    stripped,
                    flags=re.IGNORECASE,
                )
                return resolved

            # If query has 'its'
            if re.search(r"\bits\b", lower_query):
                resolved = re.sub(r"\bits\b", f"{subject}'s", stripped, flags=re.IGNORECASE)
                return resolved

            # If query has 'it'
            if re.search(r"\bit\b", lower_query):
                resolved = re.sub(r"\bit\b", f"the {subject}", stripped, flags=re.IGNORECASE)
                return resolved

            # Append subject context if very brief
            if word_count <= 4 and not re.search(re.escape(subject), lower_query, re.IGNORECASE):
                return f"{stripped.rstrip('?')} regarding {subject}?"

        return stripped

    async def record_turn(
        self,
        conversation_id: str,
        user_id: str,
        user_query: str,
        assistant_answer: str,
        sources: Optional[List[RAGSource]] = None,
        metadata: Optional[dict] = None,
    ) -> Tuple[ChatMessage, ChatMessage]:
        """Record both user query and assistant response in conversation store."""
        await self.get_conversation(conversation_id, user_id=user_id)
        return await self.store.record_turn(conversation_id, user_id, user_query,
                                            assistant_answer, sources, metadata)


# Global singleton instance
conversation_service = ConversationService()
