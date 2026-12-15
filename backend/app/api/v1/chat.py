from fastapi import APIRouter, Depends, status
import hashlib

from app.cache.cache_keys import generate_rag_cache_key
from app.cache.cache_service import cache_service
from app.core.logging import get_logger
from app.core.security import TokenData, get_current_user
from app.core.rate_limit import user_rate_limit
from app.rag.rag_service import rag_service
from app.schemas.common import GenericResponse
from app.schemas.rag import RAGQueryRequest, RAGResponse
from app.conversation.service import conversation_service
from app.services.document_service import document_service
from app.core.config import get_settings

logger = get_logger("chat_api")
router = APIRouter()


@router.post(
    "/chat/query",
    dependencies=[Depends(user_rate_limit("chat", 20))],
    response_model=GenericResponse[RAGResponse],
    status_code=status.HTTP_200_OK,
    summary="RAG Document Question-Answering",
    description=(
        "Execute an end-to-end Retrieval-Augmented Generation (RAG) query. "
        "Retrieves relevant document chunks from the FAISS vector index, constructs a grounded context, "
        "and generates a factual answer with source citations using the configured LLM. "
        "Non-conversational repeated queries leverage high-speed Redis caching with user-scoped isolation."
    ),
    responses={
        200: {"description": "RAG question-answering completed successfully with source citations."},
        400: {"description": "Empty query or malformed request parameters."},
        422: {"description": "Validation error on request body fields."},
        500: {"description": "Internal server or configuration error."},
        502: {"description": "LLM provider gateway generation failure."},
        503: {"description": "LLM provider service currently unavailable."},
        504: {"description": "LLM provider request timeout."},
    },
)
async def rag_query(
    request: RAGQueryRequest,
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[RAGResponse]:
    """
    Handle RAG question-answering queries against uploaded documents.
    Non-conversational queries use Cache-Aside pattern via Redis with user-scoped isolation.
    """
    is_conversational = bool(request.conversation_id and request.conversation_id.strip())
    user_scope = current_user.user_id

    if request.document_id:
        await document_service.get_document(request.document_id, user_id=user_scope)
    if is_conversational:
        await conversation_service.get_conversation(request.conversation_id, user_id=user_scope)

    # 1. Non-conversational Cache-Aside lookup
    cache_key = None
    if not is_conversational and cache_service.is_enabled:
        try:
            owner_documents = await document_service.list_document_summaries(user_id=user_scope)
            corpus_signature = "|".join(
                f"{row.document_id}:{row.updated_at.isoformat()}"
                for row, _chunk_count in owner_documents
            )
            corpus_version = hashlib.sha256(corpus_signature.encode("utf-8")).hexdigest()
            cache_key = generate_rag_cache_key(
                query=request.query,
                document_id=request.document_id,
                top_k=request.top_k,
                user_id=user_scope,
                llm_profile=(
                    f"{get_settings().LLM_PROVIDER}:{get_settings().LLM_MODEL}:"
                    f"{get_settings().LLM_TEMPERATURE}:{get_settings().LLM_MAX_TOKENS}:"
                    f"{get_settings().LLM_MAX_CONTEXT_TOKENS}:prompt-v2"
                ),
                corpus_version=corpus_version,
            )
            cached_payload = await cache_service.get(cache_key)
            if cached_payload:
                logger.info(f"Serving cached RAG response for key: '{cache_key}'")
                cached_response = RAGResponse.model_validate(cached_payload)
                return GenericResponse(data=cached_response)
        except Exception as err:
            logger.warning("Cache lookup failed; continuing without cache (%s).", type(err).__name__)

    # 2. Execute RAG pipeline
    response = await rag_service.answer_question(
        query=request.query,
        top_k=request.top_k,
        document_id=request.document_id,
        conversation_id=request.conversation_id,
        user_id=user_scope,
    )

    # 3. Store in cache if non-conversational
    if cache_key and cache_service.is_enabled and response.generation_mode == "llm" and response.grounded and response.citation_valid:
        try:
            await cache_service.set(cache_key, response.model_dump(mode="json"))
        except Exception as err:
            logger.warning("Caching RAG response failed (%s).", type(err).__name__)

    return GenericResponse(data=response)


@router.get(
    "/chat/cache/stats",
    response_model=GenericResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get RAG Cache Observability Metrics",
    description="Retrieve runtime Redis cache hit, miss, error counts and hit rate percentage.",
)
async def get_cache_stats(
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[dict]:
    """Retrieve active cache observability metrics."""
    stats = cache_service.get_metrics()
    return GenericResponse(data=stats)
