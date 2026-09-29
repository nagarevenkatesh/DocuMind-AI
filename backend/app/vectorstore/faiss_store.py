"""FAISS vector store wrapper managing in-memory IndexFlatIP and disk serialization."""

from pathlib import Path
from typing import List, Optional, Tuple
import faiss
import numpy as np

from app.core.exceptions import DocuMindException
from app.core.logging import get_logger

logger = get_logger("vectorstore.faiss")


class FAISSStore:
    """Encapsulates a FAISS IndexFlatIP index for exact inner-product / cosine similarity search."""

    def __init__(self, dimension: Optional[int] = None):
        """Initialize FAISS store with an optional vector dimension.

        Args:
            dimension: Dimensionality of vectors (e.g. 384 for all-MiniLM-L6-v2).
        """
        self.dimension = dimension
        self.index: Optional[faiss.IndexFlatIP] = None
        if dimension is not None:
            self.create_index(dimension)

    def create_index(self, dimension: int) -> None:
        """Create a new, empty FAISS IndexFlatIP index.

        Args:
            dimension: Vector embedding dimension.
        """
        self.dimension = dimension
        # IndexFlatIP computes exact inner products: <u, v>.
        # When vectors u and v are L2-normalized, <u, v> equals exact Cosine Similarity.
        self.index = faiss.IndexFlatIP(dimension)
        logger.info(f"Initialized FAISS IndexFlatIP (dimension={dimension}).")

    @property
    def total_vectors(self) -> int:
        """Return the total number of vectors stored in the index."""
        return self.index.ntotal if self.index is not None else 0

    def add_vectors(self, vectors: np.ndarray) -> List[int]:
        """Add a batch of float32 vectors to the index.

        Args:
            vectors: 2D numpy array of shape (N, dimension) with dtype float32.

        Returns:
            List of assigned contiguous integer indices [start_idx, ..., end_idx].

        Raises:
            DocuMindException: If vectors dimension does not match index.
        """
        if vectors is None or len(vectors) == 0:
            return []

        # Ensure correct shape and dtype
        vec_array = np.asarray(vectors, dtype=np.float32)
        if vec_array.ndim == 1:
            vec_array = np.expand_dims(vec_array, axis=0)

        num_vectors, dim = vec_array.shape

        if self.index is None:
            self.create_index(dim)
        elif dim != self.dimension:
            raise DocuMindException(
                message=f"Vector dimension mismatch: expected {self.dimension}, got {dim}.",
                code="VECTOR_DIMENSION_MISMATCH",
            )

        start_id = self.total_vectors
        self.index.add(vec_array)
        assigned_ids = list(range(start_id, start_id + num_vectors))

        logger.info(f"Added {num_vectors} vectors to FAISS index. Total vectors: {self.total_vectors}")
        return assigned_ids

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> Tuple[np.ndarray, np.ndarray]:
        """Search the index for the top-k most similar vectors.

        Args:
            query_vector: 1D or 2D query vector (shape: (dimension,) or (1, dimension)).
            top_k: Number of nearest neighbors to return.

        Returns:
            Tuple of (scores, indices) where scores and indices are 1D numpy arrays of length top_k.
        """
        if self.index is None or self.total_vectors == 0:
            return np.array([], dtype=np.float32), np.array([], dtype=np.int64)

        q_vec = np.asarray(query_vector, dtype=np.float32)
        if q_vec.ndim == 1:
            q_vec = np.expand_dims(q_vec, axis=0)

        # Clamp top_k to available vectors
        k = min(top_k, self.total_vectors)
        if k <= 0:
            return np.array([], dtype=np.float32), np.array([], dtype=np.int64)

        scores, indices = self.index.search(q_vec, k)
        return scores[0], indices[0]

    def save(self, filepath: str) -> None:
        """Persist FAISS index binary to disk.

        Args:
            filepath: Destination file path (e.g. 'data/faiss/index.faiss').
        """
        if self.index is None:
            logger.warning("Attempted to save uninitialized FAISS index. Skipping.")
            return

        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(path))
        logger.info(f"Persisted FAISS index ({self.total_vectors} vectors) to '{path}'.")

    def load(self, filepath: str) -> bool:
        """Load FAISS index binary from disk.

        Args:
            filepath: Path to the .faiss index file.

        Returns:
            True if loaded successfully, False if file does not exist.
        """
        path = Path(filepath)
        if not path.exists():
            logger.info(f"No existing FAISS index found at '{path}'. Starting with clean index.")
            return False

        try:
            self.index = faiss.read_index(str(path))
            self.dimension = self.index.d
            logger.info(
                f"Loaded existing FAISS index from '{path}': {self.total_vectors} vectors, "
                f"dimension: {self.dimension}."
            )
            return True
        except Exception as e:
            logger.error(f"Failed to read FAISS index from '{path}': {e}. Reinitializing clean index.")
            if self.dimension:
                self.create_index(self.dimension)
            return False

    def rebuild(self, vectors: np.ndarray, dimension: int) -> None:
        """Reconstruct a fresh index from a matrix of remaining vectors (used for document deletions).

        Args:
            vectors: 2D numpy array of remaining vectors.
            dimension: Embedding dimension.
        """
        self.create_index(dimension)
        if vectors is not None and len(vectors) > 0:
            self.add_vectors(vectors)

    def clear(self) -> None:
        """Clear all vectors and reset index."""
        if self.dimension:
            self.create_index(self.dimension)
        else:
            self.index = None
