"""PostgreSQL conversation and message persistence."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import selectinload

from app.conversation.models import ChatMessage, Conversation, MessageRole
from app.core.database import session_scope
from app.core.exceptions import ResourceNotFoundException
from app.core.models import ConversationRecord, MessageRecord
from app.schemas.rag import RAGSource


def _message(row: MessageRecord) -> ChatMessage:
    return ChatMessage(message_id=row.message_id, conversation_id=row.conversation_id, role=row.role,
                       content=row.content, timestamp=row.created_at, sources=row.sources_json or [],
                       metadata=row.metadata_json or {})


def _conversation(row: ConversationRecord, with_messages: bool = True, message_count: int | None = None) -> Conversation:
    messages = [_message(m) for m in row.messages] if with_messages else []
    return Conversation(conversation_id=row.conversation_id, title=row.title, created_at=row.created_at,
                        updated_at=row.updated_at, messages=messages, message_count=message_count if message_count is not None else len(messages), user_id=row.owner_id)


class PostgresConversationStore:
    async def create_conversation(self, user_id: str, title: str | None = None,
                                  conversation_id: str | None = None) -> Conversation:
        if not user_id or not user_id.strip():
            raise ValueError("A conversation owner is required.")
        row = ConversationRecord(conversation_id=conversation_id or str(uuid4()), owner_id=user_id,
                                 title=(title.strip() if title and title.strip() else "New Conversation"))
        async with session_scope() as session:
            session.add(row)
            await session.flush()
            # A new conversation has no messages. Avoid an async lazy load here.
            result = _conversation(row, with_messages=False)
        return result

    async def get_conversation(self, conversation_id: str, user_id: str) -> Conversation | None:
        from app.core.exceptions import ForbiddenException
        async with session_scope() as session:
            owner = await session.scalar(select(ConversationRecord.owner_id).where(
                ConversationRecord.conversation_id == conversation_id))
            if owner is not None and (not user_id or owner != user_id):
                raise ForbiddenException("You do not have permission to access this conversation.")
            row = await session.scalar(select(ConversationRecord).options(
                selectinload(ConversationRecord.messages)).where(
                    ConversationRecord.conversation_id == conversation_id,
                    ConversationRecord.owner_id == user_id)) if owner is not None else None
            return _conversation(row) if row else None

    async def list_conversations(self, user_id: str) -> list[Conversation]:
        async with session_scope() as session:
            rows = (await session.execute(select(ConversationRecord, func.count(MessageRecord.message_id))
                .outerjoin(MessageRecord, MessageRecord.conversation_id == ConversationRecord.conversation_id)
                .where(ConversationRecord.owner_id == user_id)
                .group_by(ConversationRecord.conversation_id)
                .order_by(ConversationRecord.updated_at.desc()))).all()
            return [_conversation(row, with_messages=False, message_count=count) for row, count in rows]

    async def add_message(self, conversation_id: str, role: MessageRole, content: str,
                          sources: list[RAGSource] | None = None, metadata: dict[str, Any] | None = None) -> ChatMessage:
        async with session_scope() as session:
            row = await session.scalar(select(ConversationRecord).options(selectinload(ConversationRecord.messages)).where(ConversationRecord.conversation_id == conversation_id))
            if row is None:
                raise ResourceNotFoundException(resource_type="Conversation", resource_id=conversation_id)
            message = MessageRecord(message_id=str(uuid4()), conversation_id=conversation_id, role=role.value,
                                    content=content, sources_json=[s.model_dump(mode="json") for s in (sources or [])],
                                    metadata_json=metadata or {}, created_at=datetime.now(timezone.utc))
            session.add(message)
            row.updated_at = message.created_at
            if row.title == "New Conversation" and role == MessageRole.USER:
                row.title = content.strip().split("\n")[0][:50] or "New Conversation"
            await session.flush()
            result = _message(message)
        return result

    async def record_turn(self, conversation_id: str, user_id: str, user_query: str,
                          assistant_answer: str, sources: list[RAGSource] | None = None,
                          metadata: dict[str, Any] | None = None) -> tuple[ChatMessage, ChatMessage]:
        """Write both sides of a turn in one owned-conversation transaction."""
        from app.core.exceptions import ForbiddenException
        async with session_scope() as session:
            row = await session.scalar(select(ConversationRecord).where(
                ConversationRecord.conversation_id == conversation_id))
            if row is None:
                raise ResourceNotFoundException(resource_type="Conversation", resource_id=conversation_id)
            if not user_id or row.owner_id != user_id:
                raise ForbiddenException("You do not have permission to access this conversation.")
            now = datetime.now(timezone.utc)
            common = metadata or {}
            user_row = MessageRecord(message_id=str(uuid4()), conversation_id=conversation_id,
                role=MessageRole.USER.value, content=user_query, sources_json=[], metadata_json=common,
                created_at=now)
            assistant_row = MessageRecord(message_id=str(uuid4()), conversation_id=conversation_id,
                role=MessageRole.ASSISTANT.value, content=assistant_answer,
                sources_json=[s.model_dump(mode="json") for s in (sources or [])],
                metadata_json=common, created_at=now.replace(microsecond=min(now.microsecond + 1, 999999)))
            session.add_all([user_row, assistant_row])
            row.updated_at = assistant_row.created_at
            if row.title == "New Conversation":
                row.title = user_query.strip().split("\n")[0][:50] or "New Conversation"
            await session.flush()
            return _message(user_row), _message(assistant_row)

    async def get_messages(self, conversation_id: str, user_id: str, limit: int | None = None) -> list[ChatMessage]:
        from app.core.exceptions import ForbiddenException
        async with session_scope() as session:
            owner = await session.scalar(select(ConversationRecord.owner_id).where(ConversationRecord.conversation_id == conversation_id))
            if owner is None:
                raise ResourceNotFoundException(resource_type="Conversation", resource_id=conversation_id)
            if not user_id or owner != user_id:
                raise ForbiddenException("You do not have permission to access this conversation.")
            query = select(MessageRecord).where(MessageRecord.conversation_id == conversation_id).order_by(MessageRecord.created_at)
            rows = list((await session.scalars(query)).all())
            if limit and limit > 0:
                rows = rows[-limit:]
            return [_message(row) for row in rows]

    async def delete_conversation(self, conversation_id: str) -> bool:
        async with session_scope() as session:
            row = await session.get(ConversationRecord, conversation_id)
            if row is None:
                return False
            await session.delete(row)
            return True

    async def clear(self) -> None:
        async with session_scope() as session:
            await session.execute(delete(ConversationRecord))


conversation_store = PostgresConversationStore()
