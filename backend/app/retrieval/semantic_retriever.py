"""Dense semantic retriever wrapping Phase 3 FAISS vector store."""

from typing import List, Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.retrieval.models import RetrievalCandidate
from app.vectorstore.manager import VectorStoreManager, vector_store_manager

logger = get_logger("semantic_retriever")


class SemanticRetriever:
    """Retrieves candidates using dense vector embeddings and FAISS similarity search."""

    def __init__(self, store_manager: Optional[VectorStoreManager] = None) -> None:
        self.settings = get_settings()
        self.store_manager = store_manager or vector_store_manager

    def retrieve(
        self,
        query: str,
        user_id: str,
        top_k: Optional[int] = None,
        document_id: Optional[str] = None,
    ) -> List[RetrievalCandidate]:
        """
        Execute dense semantic search and convert results to standardized RetrievalCandidate models.

        Args:
            query: User search query.
            top_k: Number of semantic candidates to retrieve (defaults to SEMANTIC_CANDIDATE_K).
            document_id: Optional document UUID filter.

        Returns:
            List of RetrievalCandidate objects ranked by dense cosine similarity.
        """
        effective_k = (
            top_k if top_k is not None else self.settings.SEMANTIC_CANDIDATE_K
        )

        logger.info(
            "Executing semantic retrieval (query_chars=%s, k=%s, document_filter=%s).",
            len(query), effective_k, bool(document_id),
        )

        search_results = self.store_manager.search(
            query=query,
            user_id=user_id,
            top_k=effective_k,
            document_id=document_id,
        )

        candidates: List[RetrievalCandidate] = []
        for res in search_results:
            candidates.append(
                RetrievalCandidate(
                    chunk_id=res.chunk_id,
                    document_id=res.document_id,
                    user_id=user_id,
                    filename=res.original_filename,
                    page_number=res.page_number,
                    chunk_index=res.chunk_index,
                    content=res.content,
                    source_type=res.source_type,
                    score=res.score,
                    semantic_score=res.score,
                    retrieval_methods=["semantic"],
                    metadata=res.metadata,
                )
            )

        logger.info(f"Semantic retrieval returned {len(candidates)} candidates")
        return candidates
