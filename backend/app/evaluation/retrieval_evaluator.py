"""Comparative multi-stage retrieval evaluation module."""

from typing import Any, Dict, List, Optional
from app.core.logging import get_logger
from app.evaluation.metrics import (
    calculate_hit_rate_at_k,
    calculate_mrr,
    calculate_precision_at_k,
    calculate_recall_at_k,
)
from app.evaluation.models import MethodRetrievalComparison, RetrievalMetrics
from app.retrieval.hybrid_retriever import HybridRetriever, hybrid_retriever
from app.retrieval.models import RetrievalCandidate

logger = get_logger("evaluation.retrieval")
_EVALUATION_USER_ID = "documind-evaluation-runner"


class RetrievalEvaluator:
    """Evaluates retrieval quality across Semantic, BM25, Hybrid Fusion, and Cross-Encoder stages."""

    def __init__(self, retriever: Optional[HybridRetriever] = None) -> None:
        self.retriever = retriever or hybrid_retriever
        self.k_values = [1, 3, 5, 10]

    def evaluate_candidates(
        self,
        candidates: List[RetrievalCandidate],
        relevant_chunk_ids: List[str],
    ) -> RetrievalMetrics:
        """Calculate retrieval metrics (Precision, Recall, MRR, Hit Rate) for candidate list."""
        retrieved_ids = [c.chunk_id for c in candidates]

        precision_at_k: Dict[int, float] = {}
        recall_at_k: Dict[int, float] = {}
        hit_rate_at_k: Dict[int, float] = {}

        for k in self.k_values:
            precision_at_k[k] = round(calculate_precision_at_k(retrieved_ids, relevant_chunk_ids, k), 4)
            recall_at_k[k] = round(calculate_recall_at_k(retrieved_ids, relevant_chunk_ids, k), 4)
            hit_rate_at_k[k] = round(calculate_hit_rate_at_k(retrieved_ids, relevant_chunk_ids, k), 4)

        mrr, first_rank = calculate_mrr(retrieved_ids, relevant_chunk_ids)

        return RetrievalMetrics(
            precision_at_k=precision_at_k,
            recall_at_k=recall_at_k,
            mrr=round(mrr, 4),
            hit_rate_at_k=hit_rate_at_k,
            retrieved_chunk_ids=retrieved_ids,
            first_relevant_rank=first_rank,
        )

    def evaluate_query(
        self,
        query: str,
        relevant_chunk_ids: List[str],
        document_id: Optional[str] = None,
        max_k: int = 10,
        user_id: str = _EVALUATION_USER_ID,
    ) -> MethodRetrievalComparison:
        """
        Execute multi-stage retrieval and produce comparative metrics across all 4 stages:
        1. Semantic (FAISS)
        2. Keyword (BM25)
        3. Hybrid Fusion
        4. Cross-Encoder Reranked
        """
        # 1. Semantic candidates
        sem_candidates = self.retriever.semantic_retriever.retrieve(
            query=query, user_id=user_id, top_k=max_k, document_id=document_id
        )
        sem_metrics = self.evaluate_candidates(sem_candidates, relevant_chunk_ids)

        # 2. Keyword BM25 candidates
        kw_candidates = self.retriever.keyword_retriever.retrieve(
            query=query, user_id=user_id, top_k=max_k, document_id=document_id
        )
        kw_metrics = self.evaluate_candidates(kw_candidates, relevant_chunk_ids)

        # 3. Fused Hybrid candidates
        fused_candidates = self.retriever.fusion_engine.fuse(
            semantic_candidates=sem_candidates,
            keyword_candidates=kw_candidates,
        )
        hybrid_metrics = self.evaluate_candidates(fused_candidates[:max_k], relevant_chunk_ids)

        # 4. Cross-Encoder Reranked candidates
        reranked_candidates = self.retriever.reranker.rerank(
            query=query, candidates=fused_candidates, top_k=max_k
        )
        reranked_metrics = self.evaluate_candidates(reranked_candidates, relevant_chunk_ids)

        return MethodRetrievalComparison(
            semantic_metrics=sem_metrics,
            keyword_metrics=kw_metrics,
            hybrid_metrics=hybrid_metrics,
            reranked_metrics=reranked_metrics,
        )
