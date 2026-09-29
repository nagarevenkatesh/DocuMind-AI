"""Score normalization, deduplication, and result fusion (Weighted & RRF)."""

from typing import Dict, List, Optional
from app.core.config import get_settings
from app.core.logging import get_logger
from app.retrieval.models import RetrievalCandidate

logger = get_logger("fusion")


class FusionEngine:
    """
    Deduplicates candidates from disparate retrieval methods, normalizes heterogeneous score distributions,
    and calculates unified fusion scores via Weighted Linear Combination or Reciprocal Rank Fusion (RRF).
    """

    def __init__(
        self,
        semantic_weight: Optional[float] = None,
        keyword_weight: Optional[float] = None,
        fusion_method: Optional[str] = None,
        rrf_k: int = 60,
    ) -> None:
        settings = get_settings()
        self.semantic_weight = (
            semantic_weight if semantic_weight is not None else settings.SEMANTIC_WEIGHT
        )
        self.keyword_weight = (
            keyword_weight if keyword_weight is not None else settings.KEYWORD_WEIGHT
        )
        self.fusion_method = (
            (fusion_method or settings.FUSION_METHOD).lower()
        )
        self.rrf_k = rrf_k

    def deduplicate_and_merge(
        self,
        semantic_candidates: List[RetrievalCandidate],
        keyword_candidates: List[RetrievalCandidate],
    ) -> Dict[str, RetrievalCandidate]:
        """
        Merge candidate pools by unique chunk_id, preserving individual retrieval method scores.

        Args:
            semantic_candidates: Ranked list from dense retriever.
            keyword_candidates: Ranked list from BM25 retriever.

        Returns:
            Dictionary mapping chunk_id -> unified RetrievalCandidate.
        """
        merged: Dict[str, RetrievalCandidate] = {}

        # 1. Add semantic candidates
        for rank, cand in enumerate(semantic_candidates, start=1):
            cand.metadata["semantic_rank"] = rank
            merged[cand.chunk_id] = cand

        # 2. Merge keyword candidates
        for rank, cand in enumerate(keyword_candidates, start=1):
            if cand.chunk_id in merged:
                existing = merged[cand.chunk_id]
                existing.bm25_score = cand.bm25_score
                if "bm25" not in existing.retrieval_methods:
                    existing.retrieval_methods.append("bm25")
                existing.metadata["bm25_rank"] = rank
            else:
                cand.metadata["bm25_rank"] = rank
                merged[cand.chunk_id] = cand

        return merged

    def normalize_scores(
        self, candidates: List[RetrievalCandidate]
    ) -> None:
        """
        Apply Min-Max normalization separately to semantic and BM25 score distributions:
        norm = (score - min) / (max - min)
        """
        if not candidates:
            return

        # 1. Normalize Semantic Scores
        sem_scores = [c.semantic_score for c in candidates if c.semantic_score is not None]
        if sem_scores:
            min_sem, max_sem = min(sem_scores), max(sem_scores)
            for c in candidates:
                if c.semantic_score is not None:
                    if max_sem > min_sem:
                        c.normalized_semantic_score = (c.semantic_score - min_sem) / (max_sem - min_sem)
                    else:
                        c.normalized_semantic_score = 1.0
                else:
                    c.normalized_semantic_score = 0.0

        # 2. Normalize BM25 Scores
        bm25_scores = [c.bm25_score for c in candidates if c.bm25_score is not None]
        if bm25_scores:
            min_bm25, max_bm25 = min(bm25_scores), max(bm25_scores)
            for c in candidates:
                if c.bm25_score is not None:
                    if max_bm25 > min_bm25:
                        c.normalized_bm25_score = (c.bm25_score - min_bm25) / (max_bm25 - min_bm25)
                    else:
                        c.normalized_bm25_score = 1.0
                else:
                    c.normalized_bm25_score = 0.0

    def fuse(
        self,
        semantic_candidates: List[RetrievalCandidate],
        keyword_candidates: List[RetrievalCandidate],
    ) -> List[RetrievalCandidate]:
        """
        Execute full deduplication, score normalization, and ranking fusion.

        Args:
            semantic_candidates: Candidates from dense semantic retrieval.
            keyword_candidates: Candidates from BM25 keyword retrieval.

        Returns:
            Sorted list of fused RetrievalCandidate objects.
        """
        if not semantic_candidates and not keyword_candidates:
            return []

        # 1. Deduplicate & Merge
        merged_map = self.deduplicate_and_merge(semantic_candidates, keyword_candidates)
        candidates = list(merged_map.values())

        # 2. Apply Fusion Strategy
        if self.fusion_method == "rrf":
            # Reciprocal Rank Fusion: Score = sum(1 / (k + rank))
            for c in candidates:
                rrf_score = 0.0
                if "semantic_rank" in c.metadata:
                    rrf_score += 1.0 / (self.rrf_k + c.metadata["semantic_rank"])
                if "bm25_rank" in c.metadata:
                    rrf_score += 1.0 / (self.rrf_k + c.metadata["bm25_rank"])
                c.fusion_score = rrf_score
                c.score = rrf_score
        else:
            # Default: Min-Max Normalized Weighted Combination
            self.normalize_scores(candidates)
            for c in candidates:
                norm_sem = c.normalized_semantic_score or 0.0
                norm_bm25 = c.normalized_bm25_score or 0.0
                fusion_score = (self.semantic_weight * norm_sem) + (self.keyword_weight * norm_bm25)
                c.fusion_score = fusion_score
                c.score = fusion_score

        # 3. Sort descending by fusion score
        candidates.sort(key=lambda x: x.score, reverse=True)

        logger.info(
            f"Fused {len(semantic_candidates)} semantic and {len(keyword_candidates)} keyword "
            f"candidates into {len(candidates)} unique candidates using method='{self.fusion_method}'."
        )
        return candidates
