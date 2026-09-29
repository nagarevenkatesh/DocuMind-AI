"""DocuMind AI RAG (Retrieval-Augmented Generation) package."""

from app.rag.context_builder import ContextBuilder
from app.rag.llm_service import (
    BaseLLMService,
    MockLLMService,
    OpenAICompatibleLLMService,
    get_llm_service,
)
from app.rag.prompt_builder import PromptBuilder
from app.rag.retriever import RAGRetriever
from app.rag.rag_service import RAGService, rag_service

__all__ = [
    "BaseLLMService",
    "ContextBuilder",
    "MockLLMService",
    "OpenAICompatibleLLMService",
    "PromptBuilder",
    "RAGRetriever",
    "RAGService",
    "get_llm_service",
    "rag_service",
]
