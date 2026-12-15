"""Pydantic schemas and data models for conversational memory and multi-turn chat."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4
from pydantic import BaseModel, Field

from app.schemas.rag import RAGSource


class MessageRole(str, Enum):
    """Supported roles in a multi-turn conversation."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ChatMessage(BaseModel):
    """Represents an individual message turn in a conversation."""

    message_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique UUID for this message turn",
    )
    conversation_id: str = Field(
        ...,
        description="Parent conversation UUID",
    )
    role: MessageRole = Field(
        ...,
        description="Sender role ('user', 'assistant', 'system')",
    )
    content: str = Field(
        ...,
        description="Text content of the message",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC creation timestamp",
    )
    sources: List[RAGSource] = Field(
        default_factory=list,
        description="Document citations grounding this assistant message, if applicable",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Optional diagnostic/trace metadata",
    )


class Conversation(BaseModel):
    """Complete in-memory representation of a multi-turn conversation session."""

    conversation_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique UUID for the conversation",
    )
    title: str = Field(
        "New Conversation",
        description="Human-readable title or topic summary",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC creation timestamp",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC last update timestamp",
    )
    messages: List[ChatMessage] = Field(
        default_factory=list,
        description="Chronological list of message turns",
    )
    message_count: int = 0
    user_id: Optional[str] = Field(
        None,
        description="Owner user ID if authenticated",
    )


class ConversationSummary(BaseModel):
    """Concise metadata schema for listing conversations."""

    conversation_id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime
    user_id: Optional[str] = None


class CreateConversationRequest(BaseModel):
    """Request payload for creating a new conversation."""

    title: Optional[str] = Field(
        None,
        max_length=200,
        description="Optional title for the conversation session",
        example="Q3 Financials & Security Policy",
    )


class ConversationResponse(BaseModel):
    """Response payload representing full conversation details with messages."""

    conversation_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    messages: List[ChatMessage] = Field(default_factory=list)
    user_id: Optional[str] = None


class ConversationListResponse(BaseModel):
    """Response payload listing conversations."""

    total: int
    items: List[ConversationSummary] = Field(default_factory=list)


class MessageListResponse(BaseModel):
    """Response payload for querying messages in a conversation."""

    conversation_id: str
    total: int
    messages: List[ChatMessage] = Field(default_factory=list)
