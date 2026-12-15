"""Sparse lexical keyword retriever using BM25 with token-intersection matching."""

from typing import Any, Dict, List, Optional
from rank_bm25 import BM25Plus

from app.core.config import get_settings
from app.core.logging import get_logger
from app.retrieval.models import RetrievalCandidate
from app.retrieval.tokenizer import tokenize
from app.vectorstore.manager import VectorStoreManager, vector_store_manager

logger = get_logger("keyword_retriever")


class KeywordRetriever:
    """
    Retrieves document chunks using the BM25Plus sparse lexical ranking algorithm.
    Excels at exact keyword matches, technical codes, product numbers, and named entities.
    """

    def __init__(self, store_manager: Optional[VectorStoreManager] = None) -> None:
        self.settings = get_settings()
        self.store_manager = store_manager or vector_store_manager
        self.bm25: Optional[BM25Plus] = None
        self._corpus_records: List[Dict[str, Any]] = []
        self._tokenized_corpus: List[List[str]] = []
        self._is_indexed: bool = False
        self._user_indexes: Dict[str, tuple[BM25Plus, List[Dict[str, Any]], List[List[str]]]] = {}

    def build_index(self, chunk_records: List[Dict[str, Any]]) -> None:
        """
        Build the BM25 index over a list of chunk metadata records.

        Args:
            chunk_records: List of chunk metadata dictionaries.
        """
        self._corpus_records = list(chunk_records)
        self._user_indexes.clear()
        self._is_indexed = True
        if not self._corpus_records:
            self.bm25 = None
            self._tokenized_corpus = []
            logger.info("BM25 index cleared (0 corpus records).")
            return

        self._tokenized_corpus = [
            tokenize(rec.get("content", "")) for rec in self._corpus_records
        ]
        self.bm25 = BM25Plus(self._tokenized_corpus)
        logger.info(f"Built BM25Plus index over {len(self._corpus_records)} chunks.")

    def sync_from_store(self) -> None:
        """Synchronize BM25 corpus from active VectorStoreManager metadata store."""
        if hasattr(self.store_manager, "metadata_store"):
            records = list(self.store_manager.metadata_store.get_all_records().values())
            self.build_index(records)

    def retrieve(
        self,
        query: str,
        user_id: str,
        top_k: Optional[int] = None,
        document_id: Optional[str] = None,
    ) -> List[RetrievalCandidate]:
        """
        Execute BM25 keyword retrieval for a search query.

        Args:
            query: User search query.
            top_k: Number of candidate chunks to retrieve (defaults to KEYWORD_CANDIDATE_K).
            document_id: Optional UUID filter for single document queries.

        Returns:
            List of RetrievalCandidate objects ranked by BM25 score.
        """
        effective_k = (
            top_k if top_k is not None else self.settings.KEYWORD_CANDIDATE_K
        )

        query_tokens = tokenize(query)
        if not query_tokens:
            logger.debug("Query produced no lexical tokens. Returning empty results.")
            return []

        # Auto-sync index if uninitialized
        if not self._is_indexed:
            self.sync_from_store()

        if self.bm25 is None or not self._corpus_records:
            logger.debug("BM25 corpus is empty. Returning 0 keyword candidates.")
            return []

        # Construct/cache an index over this owner's records only. This keeps
        # both candidate generation and BM25 statistics isolated by user.
        if user_id not in self._user_indexes:
            user_records = [
                rec for rec in self._corpus_records
                if (rec.get("user_id") or rec.get("metadata", {}).get("user_id")) == user_id
            ]
            user_tokens = [tokenize(rec.get("content", "")) for rec in user_records]
            self._user_indexes[user_id] = (
                BM25Plus(user_tokens), user_records, user_tokens
            ) if user_records else (None, [], [])
        user_bm25, user_records, user_tokens = self._user_indexes[user_id]
        if user_bm25 is None:
            return []

        scores = user_bm25.get_scores(query_tokens)
        query_set = set(query_tokens)

        scored_items = []
        for idx, score in enumerate(scores):
            # Only consider chunks containing at least one query token
            doc_tokens = user_tokens[idx] if idx < len(user_tokens) else []
            if query_set.intersection(doc_tokens):
                rec = user_records[idx]
                if document_id and rec.get("document_id") != document_id:
                    continue
                scored_items.append((score, rec))

        # Sort descending by BM25 score
        scored_items.sort(key=lambda x: x[0], reverse=True)
        top_items = scored_items[:effective_k]

        candidates: List[RetrievalCandidate] = []
        for score, rec in top_items:
            candidates.append(
                RetrievalCandidate(
                    chunk_id=rec["chunk_id"],
                    document_id=rec["document_id"],
                    user_id=user_id,
                    filename=rec.get("original_filename", rec.get("filename", "unknown")),
                    page_number=rec.get("page_number"),
                    chunk_index=rec.get("chunk_index", 0),
                    content=rec.get("content", ""),
                    source_type=rec.get("source_type", "txt"),
                    score=float(score),
                    bm25_score=float(score),
                    retrieval_methods=["bm25"],
                    metadata=rec.get("metadata", {}),
                )
            )

        logger.info(f"BM25 keyword retrieval returned {len(candidates)} candidates")
        return candidates
