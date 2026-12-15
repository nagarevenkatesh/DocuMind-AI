"""Retriever component for RAG, interfacing with Phase 5 Hybrid Retriever."""

from typing import List, Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.retrieval.hybrid_retriever import HybridRetriever, hybrid_retriever
from app.schemas.search import SearchResultItem

logger = get_logger("rag_retriever")


class RAGRetriever:
    """Retrieves relevant document chunks using Phase 5 Hybrid Retrieval + Reranking."""

    def __init__(
        self,
        hybrid_service: Optional[HybridRetriever] = None,
        store_manager=None,
    ) -> None:
        self.settings = get_settings()
        if hybrid_service is not None:
            self.hybrid_service = hybrid_service
        elif store_manager is not None:
            from app.retrieval.keyword_retriever import KeywordRetriever
            from app.retrieval.reranker import Reranker
            from app.retrieval.semantic_retriever import SemanticRetriever

            self.hybrid_service = HybridRetriever(
                semantic_retriever=SemanticRetriever(store_manager=store_manager),
                keyword_retriever=KeywordRetriever(store_manager=store_manager),
                reranker=Reranker(enabled=False),
            )
        else:
            self.hybrid_service = hybrid_retriever


    def retrieve(
        self,
        query: str,
        user_id: str,
        top_k: Optional[int] = None,
        document_id: Optional[str] = None,
        min_score: Optional[float] = None,
    ) -> List[SearchResultItem]:
        """
        Execute hybrid multi-stage retrieval (FAISS + BM25 + Cross-Encoder Reranking) for RAG.

        Args:
            query: User's question or search query.
            top_k: Number of final chunks to retrieve (defaults to settings.RAG_TOP_K).
            document_id: Optional UUID string to restrict search to a single document.
            min_score: Optional minimum score threshold.

        Returns:
            List of ranked SearchResultItem objects.
        """
        effective_top_k = top_k if top_k is not None else self.settings.RAG_TOP_K
        effective_min_score = (
            min_score if min_score is not None else self.settings.MIN_RETRIEVAL_SCORE
        )

        logger.info(
            "Executing hybrid RAG retrieval (query_chars=%s, top_k=%s, document_filter=%s, min_score=%s).",
            len(query), effective_top_k, bool(document_id), effective_min_score,
        )

        candidates = self.hybrid_service.search(
            query=query,
            user_id=user_id,
            top_k=effective_top_k,
            document_id=document_id,
        )

        # Convert RetrievalCandidate models to SearchResultItem models
        results: List[SearchResultItem] = []
        for cand in candidates:
            if effective_min_score > 0.0 and cand.score < effective_min_score:
                continue

            results.append(
                SearchResultItem(
                    chunk_id=cand.chunk_id,
                    document_id=cand.document_id,
                    original_filename=cand.filename,
                    page_number=cand.page_number,
                    chunk_index=cand.chunk_index,
                    content=cand.content,
                    score=cand.score,
                    source_type=cand.source_type,
                    metadata={
                        **cand.metadata,
                        "semantic_score": cand.semantic_score,
                        "bm25_score": cand.bm25_score,
                        "normalized_semantic_score": cand.normalized_semantic_score,
                        "normalized_bm25_score": cand.normalized_bm25_score,
                        "fusion_score": cand.fusion_score,
                        "reranker_score": cand.reranker_score,
                        "retrieval_methods": cand.retrieval_methods,
                    },
                )
            )

        logger.info(f"Hybrid RAG retrieval produced {len(results)} chunks.")
        return results
