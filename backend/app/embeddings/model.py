"""Singleton Embedding Model Manager for Hugging Face / Sentence Transformers."""

from typing import List, Optional
import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings
from app.core.exceptions import DocuMindException
from app.core.logging import get_logger

logger = get_logger("embeddings.model")


class EmbeddingModelManager:
    """Manages lazy-loading and singleton lifecycle of the SentenceTransformer embedding model."""

    _instance: Optional["EmbeddingModelManager"] = None
    _model: Optional[SentenceTransformer] = None
    _dimension: Optional[int] = None

    def __new__(cls) -> "EmbeddingModelManager":
        if cls._instance is None:
            cls._instance = super(EmbeddingModelManager, cls).__new__(cls)
        return cls._instance

    def initialize(self, model_name: Optional[str] = None, device: Optional[str] = None) -> None:
        """Explicitly initialize and load the embedding model weights into memory.

        Args:
            model_name: HuggingFace model identifier or local path.
            device: Computing device ('cpu', 'cuda', etc.).
        """
        settings = get_settings()
        target_model = model_name or settings.EMBEDDING_MODEL_NAME
        target_device = device or settings.EMBEDDING_DEVICE

        if self._model is None:
            logger.info(f"Loading embedding model '{target_model}' on device [{target_device.upper()}]...")
            try:
                self._model = SentenceTransformer(target_model, device=target_device)
                self._dimension = self._model.get_sentence_embedding_dimension()
                logger.info(
                    f"Embedding model '{target_model}' loaded successfully. "
                    f"Embedding dimension: {self._dimension}"
                )
            except Exception as e:
                logger.exception(f"Failed to load embedding model '{target_model}': {e}")
                raise DocuMindException(
                    message=f"Failed to initialize embedding model '{target_model}': {str(e)}",
                    code="EMBEDDING_MODEL_INIT_FAILED",
                )

    @property
    def model(self) -> SentenceTransformer:
        """Retrieve the initialized model, loading it if not already initialized."""
        if self._model is None:
            self.initialize()
        return self._model

    @property
    def dimension(self) -> int:
        """Return the vector dimensionality of the loaded embedding model."""
        if self._dimension is None:
            self.initialize()
        return self._dimension or 384

    def encode(
        self,
        sentences: List[str],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
    ) -> np.ndarray:
        """Compute float32 dense vector embeddings for a list of sentences.

        Args:
            sentences: List of text strings.
            batch_size: Batch size for inference.
            normalize_embeddings: If True, vectors are L2-normalized so inner product equals cosine similarity.

        Returns:
            np.ndarray of shape (len(sentences), dimension), dtype=float32.
        """
        if not sentences:
            return np.empty((0, self.dimension), dtype=np.float32)

        model = self.model
        embeddings = model.encode(
            sentences,
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=normalize_embeddings,
            convert_to_numpy=True,
        )
        return np.asarray(embeddings, dtype=np.float32)


# Global singleton manager instance
embedding_model_manager = EmbeddingModelManager()
