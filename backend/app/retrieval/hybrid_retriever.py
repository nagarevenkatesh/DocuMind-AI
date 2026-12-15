"""Hybrid retrieval coordinator combining Dense FAISS + Sparse BM25 + Cross-Encoder Reranking."""

from typing import List, Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.retrieval.fusion import FusionEngine
from app.retrieval.keyword_retriever import KeywordRetriever
from app.retrieval.models import RetrievalCandidate
from app.retrieval.reranker import Reranker
from app.retrieval.semantic_retriever import SemanticRetriever

logger = get_logger("hybrid_retriever")


class HybridRetriever:
    """
    Coordinates hybrid information retrieval across:
    1. Dense semantic search (FAISS)
    2. Sparse lexical search (BM25)
    3. Score normalization and Rank Fusion (Weighted or RRF)
    4. Cross-Encoder joint reranking
    """

    def __init__(
        self,
        semantic_retriever: Optional[SemanticRetriever] = None,
        keyword_retriever: Optional[KeywordRetriever] = None,
        fusion_engine: Optional[FusionEngine] = None,
        reranker: Optional[Reranker] = None,
    ) -> None:
        self.settings = get_settings()
        self.semantic_retriever = semantic_retriever or SemanticRetriever()
        self.keyword_retriever = keyword_retriever or KeywordRetriever()
        self.fusion_engine = fusion_engine or FusionEngine()
        self.reranker = reranker or Reranker()

    def sync_keyword_index(self) -> None:
        """Synchronize the BM25 index with current metadata store records."""
        self.keyword_retriever.sync_from_store()

    def search(
        self,
        query: str,
        user_id: str,
        top_k: Optional[int] = None,
        document_id: Optional[str] = None,
        semantic_k: Optional[int] = None,
        keyword_k: Optional[int] = None,
    ) -> List[RetrievalCandidate]:
        """
        Execute full multi-stage hybrid retrieval.

        Args:
            query: User search query.
            top_k: Final number of top results to return (defaults to FINAL_TOP_K).
            document_id: Optional document UUID filter.
            semantic_k: Number of semantic candidates (defaults to SEMANTIC_CANDIDATE_K).
            keyword_k: Number of keyword candidates (defaults to KEYWORD_CANDIDATE_K).

        Returns:
            Ranked list of RetrievalCandidate objects.
        """
        effective_top_k = (
            top_k if top_k is not None else self.settings.FINAL_TOP_K
        )
        if not user_id or not user_id.strip():
            return []
        effective_semantic_k = (
            semantic_k if semantic_k is not None else self.settings.SEMANTIC_CANDIDATE_K
        )
        effective_keyword_k = (
            keyword_k if keyword_k is not None else self.settings.KEYWORD_CANDIDATE_K
        )

        logger.info(
            "Executing hybrid search (query_chars=%s, sem_k=%s, kw_k=%s, final_top_k=%s).",
            len(query), effective_semantic_k, effective_keyword_k, effective_top_k,
        )

        # Stage 1: Dense Semantic Candidate Retrieval
        semantic_candidates = self.semantic_retriever.retrieve(
            query=query,
            user_id=user_id,
            top_k=effective_semantic_k,
            document_id=document_id,
        )

        # Stage 2: Sparse Lexical BM25 Candidate Retrieval
        keyword_candidates = self.keyword_retriever.retrieve(
            query=query,
            user_id=user_id,
            top_k=effective_keyword_k,
            document_id=document_id,
        )

        # Stage 3: Candidate Deduplication, Normalization & Fusion
        authorized_candidates = lambda items: [
            item for item in items
            if item.user_id == user_id
            and item.metadata.get("user_id", item.user_id) == user_id
        ]
        fused_candidates = self.fusion_engine.fuse(
            semantic_candidates=authorized_candidates(semantic_candidates),
            keyword_candidates=authorized_candidates(keyword_candidates),
        )

        if not fused_candidates:
            logger.info("Hybrid search produced zero candidates.")
            return []

        # Stage 4: Cross-Encoder Reranking
        reranked_results = self.reranker.rerank(
            query=query,
            candidates=fused_candidates,
            top_k=effective_top_k,
        )
        reranked_results = authorized_candidates(reranked_results)

        logger.info(f"Hybrid search returned {len(reranked_results)} final results.")
        return reranked_results

    def health_check(self) -> dict:
        """Lightweight health probe reporting BM25 keyword index state."""
        return {
            "status": "healthy",
            "bm25_documents_indexed": len(self.keyword_retriever.corpus_chunk_ids) if hasattr(self.keyword_retriever, "corpus_chunk_ids") else 0,
        }


# Global default singleton instance
hybrid_retriever = HybridRetriever()
