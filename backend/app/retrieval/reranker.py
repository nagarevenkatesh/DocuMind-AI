"""Cross-Encoder Reranker for deep query-passage joint cross-attention scoring."""

from typing import List, Optional
from app.core.config import get_settings
from app.core.logging import get_logger
from app.retrieval.models import RetrievalCandidate

logger = get_logger("reranker")


class RerankerModelManager:
    """Singleton lifecycle manager for the Hugging Face Cross-Encoder model."""

    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(RerankerModelManager, cls).__new__(cls)
        return cls._instance

    def get_model(self, model_name: str, device: str):
        if self._model is None:
            logger.info(f"Loading Cross-Encoder model: '{model_name}' on device: '{device}'...")
            try:
                from sentence_transformers import CrossEncoder

                self._model = CrossEncoder(model_name, device=device)
                logger.info("Cross-Encoder model loaded successfully.")
            except Exception as e:
                logger.error(f"Failed to load Cross-Encoder model '{model_name}': {e}")
                self._model = None
                raise e
        return self._model

    def set_model(self, model) -> None:
        """Allow injecting mock/fake model for unit testing."""
        self._model = model

    def clear(self) -> None:
        """Reset model cache."""
        self._model = None


class Reranker:
    """
    Reranks a candidate pool of document passages using full cross-attention over (query, passage) pairs.
    """

    def __init__(
        self,
        enabled: Optional[bool] = None,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        model_override=None,
    ) -> None:
        settings = get_settings()
        self.enabled = enabled if enabled is not None else settings.RERANKER_ENABLED
        self.model_name = model_name or settings.RERANKER_MODEL_NAME
        self.device = device or settings.RERANKER_DEVICE
        self.model_manager = RerankerModelManager()
        if model_override is not None:
            self.model_manager.set_model(model_override)

    def rerank(
        self,
        query: str,
        candidates: List[RetrievalCandidate],
        top_k: Optional[int] = None,
    ) -> List[RetrievalCandidate]:
        """
        Score and reorder candidate passages using cross-attention.

        Args:
            query: User search query.
            candidates: Candidate pool from hybrid fusion.
            top_k: Number of top reranked results to return (defaults to FINAL_TOP_K).

        Returns:
            Reranked list of RetrievalCandidate objects.
        """
        settings = get_settings()
        effective_k = top_k if top_k is not None else settings.FINAL_TOP_K

        if not candidates:
            return []

        # If reranking is disabled, cleanly return top-K fusion candidates
        if not self.enabled:
            logger.debug("Reranker is disabled. Returning fusion-ranked candidates.")
            return candidates[:effective_k]

        try:
            model = self.model_manager.get_model(self.model_name, self.device)
            if model is None:
                logger.warning("Reranker model unavailable. Falling back to fusion ranking.")
                return candidates[:effective_k]

            pairs = [[query, cand.content] for cand in candidates]
            scores = model.predict(pairs)

            for idx, score in enumerate(scores):
                cand = candidates[idx]
                cand.reranker_score = float(score)
                cand.score = float(score)

            # Sort descending by reranker score
            candidates.sort(key=lambda x: x.reranker_score or 0.0, reverse=True)
            logger.info(
                f"Reranked {len(candidates)} candidates; returning top-{effective_k} results."
            )
            return candidates[:effective_k]

        except Exception as e:
            logger.warning(
                f"Cross-encoder reranking encountered an error: {e}. "
                "Safely falling back to fusion candidate ranking."
            )
            return candidates[:effective_k]
