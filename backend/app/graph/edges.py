"""Conditional routing edges for DocuMind AI LangGraph Agentic RAG workflow."""

from typing import Literal
from langgraph.graph import END

from app.core.config import get_settings
from app.core.logging import get_logger
from app.graph.state import RAGGraphState

logger = get_logger("graph.edges")


def route_after_context_evaluation(
    state: RAGGraphState,
) -> Literal["generate_answer", "rewrite_query", "fallback"]:
    """
    Evaluate evidence adequacy:
    - If sufficient -> proceed to answer generation.
    - If insufficient and retry_count < max_retries -> loop back to query rewriting for expansion.
    - If insufficient and retry_count >= max_retries -> route to controlled fallback refusal.
    """
    settings = get_settings()
    is_sufficient = state.get("context_sufficient", False)
    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", settings.MAX_GRAPH_RETRIES)

    if is_sufficient:
        logger.info("[Edge: context_evaluation] Evidence is SUFFICIENT -> Routing to 'generate_answer'.")
        return "generate_answer"

    if retry_count < max_retries:
        logger.info(
            f"[Edge: context_evaluation] Evidence INSUFFICIENT -> Retrying ({retry_count}/{max_retries}) -> Routing to 'rewrite_query'."
        )
        return "rewrite_query"

    logger.warning(
        f"[Edge: context_evaluation] Evidence INSUFFICIENT and max retries reached ({retry_count}/{max_retries}) -> Routing to 'fallback'."
    )
    return "fallback"


def route_after_groundedness_check(
    state: RAGGraphState,
) -> Literal["__end__", "fallback"]:
    """
    Evaluate factual groundedness:
    - If answer is grounded in retrieved context -> terminate workflow successfully (END).
    - If answer is ungrounded / hallucination detected -> route to fallback refusal.
    """
    is_grounded = state.get("grounded", True)

    if is_grounded:
        logger.info("[Edge: groundedness_check] Answer is GROUNDED -> Workflow completed successfully.")
        return END

    logger.warning("[Edge: groundedness_check] Answer is UNGROUNDED -> Routing to 'fallback'.")
    return "fallback"
