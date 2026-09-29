"""Unit tests for EmbeddingService and EmbeddingModelManager."""

import numpy as np
import pytest

from app.embeddings.model import EmbeddingModelManager
from app.embeddings.service import EmbeddingService


@pytest.fixture
def embed_service():
    return EmbeddingService()


def test_embedding_model_manager_singleton():
    """Verify EmbeddingModelManager follows the singleton design pattern."""
    m1 = EmbeddingModelManager()
    m2 = EmbeddingModelManager()
    assert m1 is m2


def test_embedding_dimension(embed_service: EmbeddingService):
    """Verify embedding dimension is a positive integer (e.g. 384)."""
    dim = embed_service.get_dimension()
    assert isinstance(dim, int)
    assert dim == 384


def test_embed_single_text(embed_service: EmbeddingService):
    """Verify single text encoding returns normalized float32 vector."""
    text = "DocuMind AI is an enterprise RAG platform."
    vec = embed_service.embed_text(text)

    assert isinstance(vec, np.ndarray)
    assert vec.ndim == 1
    assert vec.shape[0] == embed_service.get_dimension()
    assert vec.dtype == np.float32

    # L2 norm of normalized vector should be approximately 1.0
    l2_norm = float(np.linalg.norm(vec))
    assert pytest.approx(l2_norm, abs=1e-4) == 1.0


def test_embed_batch_texts(embed_service: EmbeddingService):
    """Verify batch text encoding returns 2D matrix with correct shapes."""
    texts = [
        "First document paragraph about artificial intelligence.",
        "Second document paragraph describing neural networks.",
        "Third paragraph discussing vector search algorithms.",
    ]
    vectors = embed_service.embed_texts(texts, batch_size=2)

    assert isinstance(vectors, np.ndarray)
    assert vectors.ndim == 2
    assert vectors.shape == (3, embed_service.get_dimension())
    assert vectors.dtype == np.float32

    # Verify each row is unit normalized
    for i in range(3):
        row_norm = float(np.linalg.norm(vectors[i]))
        assert pytest.approx(row_norm, abs=1e-4) == 1.0


def test_embed_empty_and_whitespace_text(embed_service: EmbeddingService):
    """Verify empty text produces zero vector or safe fallback."""
    vec = embed_service.embed_text("")
    assert isinstance(vec, np.ndarray)
    assert vec.shape == (embed_service.get_dimension(),)

    empty_batch = embed_service.embed_texts([])
    assert empty_batch.shape == (0, embed_service.get_dimension())
