"""API endpoints for managing multi-turn conversational chat sessions."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status

from app.conversation.models import (
    ConversationListResponse,
    ConversationResponse,
    ConversationSummary,
    CreateConversationRequest,
    MessageListResponse,
)
from app.conversation.service import conversation_service
from app.core.logging import get_logger
from app.core.security import TokenData, get_optional_user
from app.schemas.common import GenericResponse

logger = get_logger("conversations_api")
router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post(
    "",
    response_model=GenericResponse[ConversationResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new conversation session",
    description="Initialize a new stateful conversational document chat session.",
)
async def create_conversation(
    request: Optional[CreateConversationRequest] = None,
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[ConversationResponse]:
    """Create a new conversational session."""
    title = request.title if request else None
    user_id = current_user.user_id if current_user else None
    conv = conversation_service.create_conversation(title=title, user_id=user_id)
    response_data = ConversationResponse(
        conversation_id=conv.conversation_id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(conv.messages),
        messages=conv.messages,
        user_id=conv.user_id,
    )
    return GenericResponse(data=response_data, message="Conversation created successfully.")


@router.get(
    "",
    response_model=GenericResponse[ConversationListResponse],
    status_code=status.HTTP_200_OK,
    summary="List all active conversations",
    description="Retrieve summary metadata for active conversation sessions.",
)
async def list_conversations(
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[ConversationListResponse]:
    """List stored conversations. Filtered by user if authenticated."""
    user_id = current_user.user_id if current_user else None
    conversations = conversation_service.list_conversations(user_id=user_id)
    summaries = [
        ConversationSummary(
            conversation_id=c.conversation_id,
            title=c.title,
            message_count=len(c.messages),
            created_at=c.created_at,
            updated_at=c.updated_at,
            user_id=c.user_id,
        )
        for c in conversations
    ]
    data = ConversationListResponse(total=len(summaries), items=summaries)
    return GenericResponse(data=data)


@router.get(
    "/{conversation_id}",
    response_model=GenericResponse[ConversationResponse],
    status_code=status.HTTP_200_OK,
    summary="Get conversation details",
    description="Retrieve full details and chronological message history for a specific conversation.",
    responses={
        200: {"description": "Conversation details retrieved successfully."},
        403: {"description": "Forbidden: Requesting user does not own this conversation."},
        404: {"description": "Conversation not found."},
    },
)
async def get_conversation(
    conversation_id: str,
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[ConversationResponse]:
    """Retrieve full details of a specific conversation with ownership authorization."""
    requesting_user_id = current_user.user_id if current_user else None
    conv = conversation_service.get_conversation(conversation_id, requesting_user_id=requesting_user_id)
    response_data = ConversationResponse(
        conversation_id=conv.conversation_id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(conv.messages),
        messages=conv.messages,
        user_id=conv.user_id,
    )
    return GenericResponse(data=response_data)


@router.get(
    "/{conversation_id}/messages",
    response_model=GenericResponse[MessageListResponse],
    status_code=status.HTTP_200_OK,
    summary="Get conversation messages",
    description="Retrieve message turns for a conversation with optional limit parameter.",
    responses={
        200: {"description": "Messages retrieved successfully."},
        403: {"description": "Forbidden: Requesting user does not own this conversation."},
        404: {"description": "Conversation not found."},
    },
)
async def get_conversation_messages(
    conversation_id: str,
    limit: Optional[int] = Query(None, ge=1, le=100, description="Max messages to return"),
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[MessageListResponse]:
    """Retrieve message history for a specific conversation with ownership authorization."""
    requesting_user_id = current_user.user_id if current_user else None
    messages = conversation_service.get_messages(
        conversation_id, limit=limit, requesting_user_id=requesting_user_id
    )
    data = MessageListResponse(
        conversation_id=conversation_id,
        total=len(messages),
        messages=messages,
    )
    return GenericResponse(data=data)


@router.delete(
    "/{conversation_id}",
    response_model=GenericResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Delete conversation",
    description="Delete a conversation session and all its message history.",
    responses={
        200: {"description": "Conversation deleted successfully."},
        403: {"description": "Forbidden: Requesting user does not own this conversation."},
        404: {"description": "Conversation not found."},
    },
)
async def delete_conversation(
    conversation_id: str,
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[dict]:
    """Delete conversation session with ownership authorization."""
    requesting_user_id = current_user.user_id if current_user else None
    conversation_service.delete_conversation(conversation_id, requesting_user_id=requesting_user_id)
    return GenericResponse(
        data={"conversation_id": conversation_id, "deleted": True},
        message=f"Conversation '{conversation_id}' deleted successfully.",
    )
