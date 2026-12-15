"""High-level service orchestrating the LangGraph Agentic RAG workflow and conversation recording."""

from typing import Any, Optional
from app.conversation.service import conversation_service
from app.core.config import get_settings
from app.core.logging import get_logger
from app.graph.state import RAGGraphState
from app.graph.workflow import get_rag_graph
from app.schemas.rag import RAGResponse
from app.services.document_service import document_service

logger = get_logger("graph.service")


class GraphRAGService:
    """Coordinates execution of the compiled LangGraph Agentic RAG pipeline."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def execute_rag_workflow(
        self,
        query: str,
        user_id: str,
        document_id: Optional[str] = None,
        top_k: Optional[int] = None,
        conversation_id: Optional[str] = None,
        custom_graph: Optional[Any] = None,
    ) -> RAGResponse:
        """
        Execute full multi-turn or single-turn Agentic RAG workflow via LangGraph.

        Args:
            query: Natural language question.
            document_id: Optional UUID filter restricting retrieval to a specific document.
            top_k: Desired number of top chunks (defaults to RAG_TOP_K).
            conversation_id: Optional active conversation UUID.
            custom_graph: Optional custom compiled LangGraph (for dependency injection/testing).

        Returns:
            RAGResponse envelope containing answer, sources, and conversation metadata.
        """
        target_top_k = top_k or self.settings.RAG_TOP_K
        if not user_id or not user_id.strip():
            raise ValueError("An authenticated user identity is required.")
        graph = custom_graph or get_rag_graph()
        authorized_document_ids = await document_service.get_accessible_document_ids(user_id)

        # 1. Fetch budgeted conversation history if conversation_id provided
        history = []
        if conversation_id:
            await conversation_service.get_conversation(conversation_id, user_id=user_id)
            history = await conversation_service.get_budgeted_history(conversation_id, user_id=user_id)
            logger.info(f"Loaded {len(history)} previous messages for an authorized conversation.")

        # 2. Build isolated per-request initial graph state
        initial_state: RAGGraphState = {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "conversation_history": history,
            "query": query.strip(),
            "resolved_query": query.strip(),
            "rewritten_query": query.strip(),
            "query_analysis": {},
            "document_id": document_id,
            "authorized_document_ids": list(authorized_document_ids),
            "top_k": target_top_k,
            "retrieved_candidates": [],
            "context": "",
            "context_sufficient": True,
            "context_evaluation_reason": "",
            "answer": None,
            "sources": [],
            "grounded": True,
            "groundedness_reason": "",
            "retry_count": 0,
            "max_retries": self.settings.MAX_GRAPH_RETRIES,
            "is_fallback": False,
            "generation_mode": "llm",
            "generation_error": None,
            "generation_message": None,
            "citation_valid": False,
            "citation_reason": "",
            "error": None,
            "trace": [],
        }

        logger.info(
            "Invoking LangGraph RAG workflow (query_chars=%s, has_conversation=%s).",
            len(query), bool(conversation_id),
        )

        # 3. Execute LangGraph workflow
        final_state: RAGGraphState = await graph.ainvoke(initial_state)

        answer = final_state.get("answer") or "I was unable to generate an answer for this query."
        sources = final_state.get("sources", [])
        resolved_query = final_state.get("resolved_query", query)
        grounded = final_state.get("grounded", True)
        retry_count = final_state.get("retry_count", 0)
        is_fallback = final_state.get("is_fallback", False)
        generation_mode = final_state.get("generation_mode", "llm")
        generation_message = final_state.get("generation_message")
        trace = final_state.get("trace", [])

        logger.info(
            f"LangGraph execution finished. Steps={len(trace)}, is_fallback={is_fallback}, "
            f"grounded={grounded}, retries={retry_count}."
        )

        # 4. If conversation_id is active, persist turn to conversation store
        if conversation_id:
            await conversation_service.record_turn(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    user_query=query,
                    assistant_answer=answer,
                    sources=sources,
                    metadata={
                        "resolved_query": resolved_query,
                        "retry_count": retry_count,
                        "grounded": grounded,
                        "is_fallback": is_fallback,
                        "generation_mode": generation_mode,
                        "generation_message": generation_message,
                        "citation_valid": final_state.get("citation_valid", False),
                    },
                )

        # 5. Build structured API response
        return RAGResponse(
            query=query,
            answer=answer,
            sources=sources,
            context_chunks_count=len(final_state.get("context_candidates", [])),
            conversation_id=conversation_id,
            resolved_query=resolved_query if resolved_query != query else None,
            grounded=grounded,
            retry_count=retry_count,
            is_fallback=is_fallback,
            generation_mode=generation_mode,
            generation_message=generation_message,
            citation_valid=final_state.get("citation_valid", False),
        )


# Global singleton graph RAG service
graph_rag_service = GraphRAGService()
