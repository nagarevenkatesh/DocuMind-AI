"""RAG orchestration service coordinating LangGraph agentic workflow execution."""

from typing import Optional

from app.core.config import get_settings
from app.core.exceptions import ValidationException
from app.core.logging import get_logger
from app.graph.nodes import RAGGraphNodes
from app.graph.service import graph_rag_service
from app.graph.workflow import build_rag_graph
from app.rag.context_builder import ContextBuilder
from app.rag.llm_service import BaseLLMService, get_llm_service
from app.rag.prompt_builder import PromptBuilder
from app.rag.retriever import RAGRetriever
from app.schemas.rag import RAGResponse

logger = get_logger("rag_service")


class RAGService:
    """
    Orchestrates the LangGraph Agentic Retrieval-Augmented Generation pipeline:
    Query -> Analysis -> Follow-up Resolution -> Retrieval -> Context Evaluation -> Generation -> Groundedness Validation
    """

    def __init__(
        self,
        retriever: Optional[RAGRetriever] = None,
        context_builder: Optional[ContextBuilder] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        llm_service: Optional[BaseLLMService] = None,
    ) -> None:
        self.settings = get_settings()
        self.retriever = retriever or RAGRetriever()
        self.context_builder = context_builder or ContextBuilder()
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.llm_service = llm_service or get_llm_service()

    async def answer_question(
        self,
        query: str,
        user_id: str,
        top_k: Optional[int] = None,
        document_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
    ) -> RAGResponse:
        """
        Execute LangGraph Agentic RAG question-answering for a user query.

        Args:
            query: User question string.
            top_k: Optional override for number of retrieved chunks.
            document_id: Optional UUID filter for single-document queries.
            conversation_id: Optional active conversational session UUID.

        Returns:
            RAGResponse containing generated answer and source citations.
        """
        cleaned_query = query.strip()
        if not user_id or not user_id.strip():
            raise ValidationException("An authenticated user identity is required for document retrieval.")
        if not cleaned_query:
            raise ValidationException("Query string cannot be empty or whitespace.")

        custom_nodes = RAGGraphNodes(
            retriever=self.retriever,
            context_builder=self.context_builder,
            prompt_builder=self.prompt_builder,
            llm_service=self.llm_service,
        )
        custom_graph = build_rag_graph(nodes=custom_nodes)

        return await graph_rag_service.execute_rag_workflow(
            query=cleaned_query,
            user_id=user_id,
            document_id=document_id,
            top_k=top_k,
            conversation_id=conversation_id,
            custom_graph=custom_graph,
        )


# Global default instance
rag_service = RAGService()
