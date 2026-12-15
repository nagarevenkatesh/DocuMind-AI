"""Strongly typed LangGraph state definition for DocuMind AI Agentic RAG workflow."""

from typing import Any, Dict, List, Optional, TypedDict

from app.conversation.models import ChatMessage
from app.retrieval.models import RetrievalCandidate
from app.schemas.rag import RAGSource


class RAGGraphState(TypedDict, total=False):
    """
    Typed graph state passed through nodes and conditional edges in the LangGraph workflow.
    Each execution receives an isolated state instance to prevent cross-request contamination.
    """

    # Request Identity & Multi-Turn Context
    conversation_id: Optional[str]
    user_id: str
    conversation_history: List[ChatMessage]

    # Query Evolution
    query: str                       # User's raw input
    resolved_query: str              # Follow-up resolved query incorporating history
    rewritten_query: str             # Search-optimized reformulated query
    query_analysis: Dict[str, Any]   # Intent, technical tokens, and suitability

    # Retrieval Constraints & Results
    document_id: Optional[str]       # Optional document UUID filter
    authorized_document_ids: List[str] # Canonical, owner-scoped ready corpus from PostgreSQL
    top_k: int                       # Desired final top chunks count
    retrieved_candidates: List[RetrievalCandidate]  # Reranked candidates
    context: str                     # Budgeted context formatted for prompt
    context_candidates: List[RetrievalCandidate]  # Deduplicated, budgeted passages actually sent to model

    # Evidence Sufficiency
    context_sufficient: bool         # Pre-generation adequacy check
    context_evaluation_reason: str

    # Generation & Provenance
    answer: Optional[str]            # Grounded response text
    sources: List[RAGSource]         # Source citations mapped from candidates
    citation_valid: bool
    citation_reason: str
    generation_mode: str
    generation_error: Optional[str]
    generation_message: Optional[str]

    # Groundedness Verification
    grounded: bool                   # Post-generation factual entailment check
    groundedness_reason: str

    # Agentic Loop & Failure Controls
    retry_count: int                 # Number of retry loops executed
    max_retries: int                 # Bounded ceiling to prevent infinite cycles
    is_fallback: bool                # True if response is a safe refusal/fallback
    error: Optional[str]             # Error description if any node encounters failure
    trace: List[str]                 # Ordered sequence of node names executed
