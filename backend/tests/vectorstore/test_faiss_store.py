"""Unit tests for FAISSStore wrapper."""

from pathlib import Path
import numpy as np
import pytest

from app.vectorstore.faiss_store import FAISSStore


def test_faiss_store_creation_and_add():
    """Verify FAISS IndexFlatIP creation and vector addition."""
    dim = 4
    store = FAISSStore(dimension=dim)
    assert store.total_vectors == 0

    # Generate 3 dummy normalized vectors
    v1 = np.array([1, 0, 0, 0], dtype=np.float32)
    v2 = np.array([0, 1, 0, 0], dtype=np.float32)
    v3 = np.array([0, 0, 1, 0], dtype=np.float32)
    matrix = np.vstack([v1, v2, v3])

    ids = store.add_vectors(matrix)
    assert ids == [0, 1, 2]
    assert store.total_vectors == 3


def test_faiss_store_cosine_search():
    """Verify search returns exact inner product matches."""
    dim = 4
    store = FAISSStore(dimension=dim)

    # v1 = [1,0,0,0], v2 = [0.6, 0.8, 0, 0]
    v1 = np.array([1, 0, 0, 0], dtype=np.float32)
    v2 = np.array([0.6, 0.8, 0, 0], dtype=np.float32)
    store.add_vectors(np.vstack([v1, v2]))

    # Query vector identical to v1
    query = np.array([1, 0, 0, 0], dtype=np.float32)
    scores, indices = store.search(query, top_k=2)

    assert indices[0] == 0
    assert pytest.approx(scores[0], abs=1e-4) == 1.0  # exact match
    assert indices[1] == 1
    assert pytest.approx(scores[1], abs=1e-4) == 0.6  # inner product of v1 and v2


def test_faiss_store_save_and_load(tmp_path: Path):
    """Verify FAISS index serialization to disk and reload."""
    dim = 4
    store = FAISSStore(dimension=dim)
    vecs = np.eye(dim, dtype=np.float32)
    store.add_vectors(vecs)
    assert store.total_vectors == 4

    save_file = str(tmp_path / "test_index.faiss")
    store.save(save_file)

    # Load in new store instance
    new_store = FAISSStore()
    loaded = new_store.load(save_file)
    assert loaded is True
    assert new_store.total_vectors == 4
    assert new_store.dimension == dim


def test_faiss_store_empty_search():
    """Verify search on empty store returns empty arrays."""
    store = FAISSStore(dimension=4)
    q = np.array([1, 0, 0, 0], dtype=np.float32)
    scores, indices = store.search(q, top_k=5)
    assert len(scores) == 0
    assert len(indices) == 0
