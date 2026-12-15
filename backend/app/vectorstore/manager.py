"""Vector Store Manager coordinating embeddings, FAISS indexing, metadata persistence, and semantic search."""

from pathlib import Path
from functools import wraps
from threading import RLock
import shutil
from typing import List, Optional
import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.embeddings.service import EmbeddingService, embedding_service
from app.ingestion.models import DocumentChunk, IngestedDocument
from app.schemas.search import SearchResultItem
from app.vectorstore.faiss_store import FAISSStore
from app.vectorstore.metadata_store import MetadataStore

logger = get_logger("vectorstore.manager")


def _synchronized(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped


class VectorStoreManager:
    """Coordinates embedding generation, FAISS vector indexing, metadata mapping, and persistence."""

    def __init__(
        self,
        embedder: Optional[EmbeddingService] = None,
        index_dir: Optional[str] = None,
    ):
        settings = get_settings()
        self.embedding_service = embedder or embedding_service
        self.index_dir = Path(index_dir or settings.FAISS_INDEX_DIR)

        self.index_file = self.index_dir / "index.faiss"
        self.metadata_file = self.index_dir / "metadata.json"

        self.faiss_store = FAISSStore(dimension=self.embedding_service.get_dimension())
        self.metadata_store = MetadataStore()

        self._initialized = False
        self._lock = RLock()

    @_synchronized
    def initialize(self) -> None:
        """Load existing on-disk FAISS index and metadata if present."""
        if self._initialized:
            return

        self.index_dir.mkdir(parents=True, exist_ok=True)
        index_loaded = self.faiss_store.load(str(self.index_file))
        meta_loaded = self.metadata_store.load(str(self.metadata_file))

        # Check for consistency between FAISS vectors and metadata records
        if index_loaded and meta_loaded:
            if self.faiss_store.total_vectors != self.metadata_store.total_records:
                logger.warning(
                    f"Index/Metadata count mismatch: FAISS has {self.faiss_store.total_vectors} vectors "
                    f"while MetadataStore has {self.metadata_store.total_records} records. "
                    "Rebuilding metadata mapping from available state."
                )

        self._initialized = True
        logger.info(
            f"VectorStoreManager initialized. Ready with {self.faiss_store.total_vectors} vectors "
            f"and {self.metadata_store.total_records} metadata records."
        )

    @property
    def total_vectors(self) -> int:
        """Return total indexed vectors in FAISS."""
        return self.faiss_store.total_vectors

    @property
    def total_chunks(self) -> int:
        """Return total indexed chunk metadata records."""
        return self.metadata_store.total_records

    def is_empty(self) -> bool:
        """Check if vector store contains zero vectors."""
        return self.faiss_store.total_vectors == 0

    @_synchronized
    def index_document(self, document: IngestedDocument) -> int:
        """Embed and index all chunks of an ingested document into FAISS and metadata store.

        Args:
            document: IngestedDocument produced by Phase 2 ingestion pipeline.

        Returns:
            Number of chunks indexed.
        """
        if not self._initialized:
            self.initialize()

        chunks = document.chunks
        if not chunks:
            logger.info("Document has 0 chunks. Nothing to index.")
            return 0

        chunk_texts = [c.content for c in chunks]
        logger.info(
            f"Generating embeddings for {len(chunk_texts)} document chunks..."
        )

        # 1. Compute batch embeddings (L2-normalized)
        embeddings = self.embedding_service.embed_texts(chunk_texts)

        # 2. Add vectors to FAISS
        assigned_ids = self.faiss_store.add_vectors(embeddings)

        # 3. Add chunk metadata to MetadataStore mapped by FAISS vector ID
        for faiss_id, chunk in zip(assigned_ids, chunks):
            record = {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "original_filename": document.original_filename,
                "source_type": document.file_type,
                "page_number": chunk.metadata.get("page_number"),
                "chunk_index": chunk.chunk_index,
                "char_start": chunk.char_start,
                "char_end": chunk.char_end,
                "content": chunk.content,
                "metadata": chunk.metadata,
                "user_id": document.user_id,
            }
            self.metadata_store.add_record(faiss_id, record)

        # 4. Persist updated index and metadata to disk
        self.save()

        logger.info(
            f"Successfully indexed document ({len(chunks)} chunks). "
            f"Total vectors in store: {self.faiss_store.total_vectors}"
        )
        return len(chunks)

    @_synchronized
    def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        document_id: Optional[str] = None,
    ) -> List[SearchResultItem]:
        """Perform semantic vector similarity search for a query string.

        Args:
            query: Natural language search query or question.
            top_k: Number of most similar chunks to retrieve.
            document_id: Optional filter to restrict search to a specific document UUID.

        Returns:
            Ranked list of SearchResultItem objects.
        """
        if not self._initialized:
            self.initialize()

        if self.is_empty() or not query or not query.strip():
            logger.info("Vector store is empty or search query is blank. Returning 0 results.")
            return []

        # 1. Embed query (L2-normalized)
        query_vector = self.embedding_service.embed_text(query.strip())

        # 2. Select this owner's vector IDs before similarity scoring. The
        # shared on-disk FAISS index remains unchanged, but cross-tenant vectors
        # do not participate in this query's candidate ranking.
        if not user_id or not user_id.strip():
            return []

        authorized_ids = []
        authorized_records = {}
        for vector_id, record in self.metadata_store.get_all_records().items():
            record_user_id = record.get("user_id") or record.get("metadata", {}).get("user_id")
            if record_user_id == user_id and (not document_id or record.get("document_id") == document_id):
                authorized_ids.append(int(vector_id))
                authorized_records[int(vector_id)] = record
        if not authorized_ids:
            return []

        query_row = np.asarray(query_vector, dtype=np.float32).reshape(-1)
        owner_vectors = np.vstack([
            self.faiss_store.index.reconstruct(vector_id) for vector_id in authorized_ids
        ])
        owner_scores = owner_vectors @ query_row
        order = np.argsort(-owner_scores)[: max(0, top_k)]
        scores = owner_scores[order]
        indices = np.asarray([authorized_ids[idx] for idx in order], dtype=np.int64)

        results: List[SearchResultItem] = []

        for score, faiss_id in zip(scores, indices):
            if faiss_id == -1:
                continue

            record = authorized_records.get(int(faiss_id))
            if not record:
                continue

            # Construct clean SearchResultItem
            item = SearchResultItem(
                chunk_id=record["chunk_id"],
                document_id=record["document_id"],
                original_filename=record.get("original_filename", "document"),
                page_number=record.get("page_number"),
                chunk_index=record.get("chunk_index", 0),
                content=record["content"],
                score=round(float(score), 4),
                source_type=record.get("source_type", "txt"),
                metadata=record.get("metadata", {}),
            )
            results.append(item)

            if len(results) >= top_k:
                break

        logger.info(f"Semantic search completed -> {len(results)} matches retrieved.")
        return results

    @_synchronized
    def delete_document(self, document_id: str) -> int:
        """Remove all chunks associated with a document UUID and rebuild the FAISS index.

        Args:
            document_id: UUID of document to remove.

        Returns:
            Number of remaining vectors in store.
        """
        if not self._initialized:
            self.initialize()

        # 1. Remove from metadata store and get remaining records
        remaining_records = self.metadata_store.delete_by_document_id(document_id)

        if not remaining_records:
            # All documents deleted -> clear FAISS index
            self.faiss_store.clear()
        else:
            # Recompute embeddings for remaining records and rebuild clean FAISS index
            remaining_texts = [r["content"] for r in remaining_records]
            remaining_vectors = self.embedding_service.embed_texts(remaining_texts)
            self.faiss_store.rebuild(remaining_vectors, dimension=self.embedding_service.get_dimension())

        self.save()
        logger.info(f"Document '{document_id}' purged from vector store. Remaining vectors: {self.total_vectors}")
        return self.total_vectors

    @_synchronized
    def save(self) -> None:
        """Persist both the FAISS index binary and metadata mapping JSON to disk."""
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.faiss_store.save(str(self.index_file))
        self.metadata_store.save(str(self.metadata_file))

    @_synchronized
    def clear(self) -> None:
        """Clear both the in-memory index and disk files."""
        self.faiss_store.clear()
        self.metadata_store.clear()
        if self.index_file.exists():
            self.index_file.unlink()
        if self.metadata_file.exists():
            self.metadata_file.unlink()

    @_synchronized
    def rebuild_from_documents(self, documents: list[IngestedDocument]) -> int:
        """Reconstruct derived FAISS/metadata state from canonical PostgreSQL chunk rows."""
        # Keep a one-time copy of any pre-PostgreSQL index files before replacing
        # them. They are not served as canonical data, but remain available for
        # an operator-assisted recovery/migration if legacy state must be examined.
        for source in (self.index_file, self.metadata_file):
            backup = source.with_name(f"legacy-before-postgres-{source.name}")
            if source.exists() and not backup.exists():
                shutil.copy2(source, backup)
        self.faiss_store.clear()
        self.metadata_store.clear()
        self._initialized = True
        count = 0
        for document in documents:
            count += self.index_document(document)
        if not documents:
            self.save()
        return count
    def health_check(self) -> dict:
        """Lightweight health probe reporting vector store readiness without index rebuilding."""
        return {
            "status": "healthy" if self._initialized else "unhealthy",
            "initialized": self._initialized,
            "total_vectors": self.total_vectors,
            "total_chunks": self.total_chunks,
        }


# Global singleton vector store manager
vector_store_manager = VectorStoreManager()

