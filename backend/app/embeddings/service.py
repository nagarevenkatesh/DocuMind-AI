"""Embedding service exposing high-level text encoding and batch vectorization."""

from typing import List, Optional
import numpy as np

from app.core.logging import get_logger
from app.embeddings.model import EmbeddingModelManager, embedding_model_manager

logger = get_logger("embeddings.service")


class EmbeddingService:
    """Service providing clean high-level text embedding operations."""

    def __init__(self, model_manager: Optional[EmbeddingModelManager] = None):
        self._manager = model_manager or embedding_model_manager

    def get_dimension(self) -> int:
        """Get the vector dimension of the active embedding model."""
        return self._manager.dimension

    def embed_text(self, text: str) -> np.ndarray:
        """Generate an L2-normalized float32 vector embedding for a single text string.

        Args:
            text: Input string.

        Returns:
            1D numpy array of shape (dimension,), dtype=float32.
        """
        if not text or not text.strip():
            logger.debug("Received empty text for embedding; returning zero vector.")
            return np.zeros(self.get_dimension(), dtype=np.float32)

        vectors = self._manager.encode([text.strip()], batch_size=1, normalize_embeddings=True)
        return vectors[0]

    def embed_texts(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """Generate L2-normalized float32 vector embeddings for a list of text strings.

        Args:
            texts: List of text strings.
            batch_size: Batch size for model inference.

        Returns:
            2D numpy array of shape (len(texts), dimension), dtype=float32.
        """
        if not texts:
            return np.empty((0, self.get_dimension()), dtype=np.float32)

        # Sanitize texts (replace empty/whitespace strings with space to maintain array alignment)
        sanitized_texts = [t.strip() if t and t.strip() else " " for t in texts]

        logger.debug(f"Generating embeddings for {len(sanitized_texts)} text items (batch_size={batch_size})...")
        embeddings = self._manager.encode(
            sanitized_texts,
            batch_size=batch_size,
            normalize_embeddings=True,
        )
        return embeddings


# Global singleton embedding service
embedding_service = EmbeddingService()
