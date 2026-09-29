"""High-level service orchestrating the LangGraph Agentic RAG workflow and conversation recording."""

from typing import Optional
from app.conversation.service import conversation_service
from app.core.config import get_settings
from app.core.logging import get_logger
from app.graph.state import RAGGraphState
from app.graph.workflow import get_rag_graph
from app.schemas.rag import RAGResponse

logger = get_logger("graph.service")


class GraphRAGService:
    """Coordinates execution of the compiled LangGraph Agentic RAG pipeline."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def execute_rag_workflow(
        self,
        query: str,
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
        graph = custom_graph or get_rag_graph()

        # 1. Fetch budgeted conversation history if conversation_id provided
        history = []
        if conversation_id:
            try:
                history = conversation_service.get_budgeted_history(conversation_id)
                logger.info(
                    f"Loaded {len(history)} previous message turns for conversation '{conversation_id}'."
                )
            except Exception as e:
                logger.warning(f"Could not load conversation history for '{conversation_id}': {e}")

        # 2. Build isolated per-request initial graph state
        initial_state: RAGGraphState = {
            "conversation_id": conversation_id,
            "conversation_history": history,
            "query": query.strip(),
            "resolved_query": query.strip(),
            "rewritten_query": query.strip(),
            "query_analysis": {},
            "document_id": document_id,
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
            "error": None,
            "trace": [],
        }

        logger.info(
            f"Invoking LangGraph Agentic RAG for query='{query[:40]}...' (conversation_id={conversation_id})"
        )

        # 3. Execute LangGraph workflow
        final_state: RAGGraphState = await graph.ainvoke(initial_state)

        answer = final_state.get("answer") or "I was unable to generate an answer for this query."
        sources = final_state.get("sources", [])
        resolved_query = final_state.get("resolved_query", query)
        grounded = final_state.get("grounded", True)
        retry_count = final_state.get("retry_count", 0)
        is_fallback = final_state.get("is_fallback", False)
        trace = final_state.get("trace", [])

        logger.info(
            f"LangGraph execution finished. Steps={len(trace)}, is_fallback={is_fallback}, "
            f"grounded={grounded}, retries={retry_count}."
        )

        # 4. If conversation_id is active, persist turn to conversation store
        if conversation_id:
            try:
                conversation_service.record_turn(
                    conversation_id=conversation_id,
                    user_query=query,
                    assistant_answer=answer,
                    sources=sources,
                    metadata={
                        "resolved_query": resolved_query,
                        "retry_count": retry_count,
                        "grounded": grounded,
                        "is_fallback": is_fallback,
                    },
                )
            except Exception as e:
                logger.error(f"Failed to record turn in conversation store: {e}")

        # 5. Build structured API response
        return RAGResponse(
            query=query,
            answer=answer,
            sources=sources,
            context_chunks_count=len(sources),
            conversation_id=conversation_id,
            resolved_query=resolved_query if resolved_query != query else None,
            grounded=grounded,
            retry_count=retry_count,
            is_fallback=is_fallback,
        )


# Global singleton graph RAG service
graph_rag_service = GraphRAGService()
