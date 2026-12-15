"""Unit tests for RAGRetriever component."""

import pytest
from app.rag.retriever import RAGRetriever
from app.retrieval.hybrid_retriever import HybridRetriever
from app.retrieval.models import RetrievalCandidate
from app.schemas.search import SearchResultItem


class FakeHybridRetriever(HybridRetriever):
    """Fake hybrid retriever for testing RAGRetriever in isolation."""

    def __init__(self, sample_candidates=None):
        self.sample_candidates = sample_candidates or []
        self.last_query = None
        self.last_top_k = None
        self.last_doc_id = None

    def search(self, query: str, user_id: str, top_k: int = 5, document_id: str = None, semantic_k: int = None, keyword_k: int = None):
        self.last_query = query
        self.last_top_k = top_k
        self.last_doc_id = document_id
        return self.sample_candidates


def test_retriever_delegates_to_hybrid_service():
    cand = RetrievalCandidate(
        chunk_id="c1",
        document_id="d1",
        user_id="user-test",
        filename="policy.pdf",
        page_number=3,
        chunk_index=0,
        content="Vacation policy details.",
        score=0.88,
        retrieval_methods=["semantic", "bm25"],
    )
    fake_hybrid = FakeHybridRetriever(sample_candidates=[cand])
    retriever = RAGRetriever(hybrid_service=fake_hybrid)

    results = retriever.retrieve(query="What is the vacation policy?", user_id="user-test", top_k=3, document_id="d1")

    assert len(results) == 1
    assert results[0].chunk_id == "c1"
    assert fake_hybrid.last_query == "What is the vacation policy?"
    assert fake_hybrid.last_top_k == 3
    assert fake_hybrid.last_doc_id == "d1"


def test_retriever_default_top_k():
    fake_hybrid = FakeHybridRetriever()
    retriever = RAGRetriever(hybrid_service=fake_hybrid)

    retriever.retrieve(query="Test query", user_id="user-test")
    assert fake_hybrid.last_top_k == 5  # default RAG_TOP_K


def test_retriever_score_filtering():
    items = [
        RetrievalCandidate(
            chunk_id="c1",
            document_id="d1",
        user_id="user-test",
            filename="doc.txt",
            page_number=None,
            chunk_index=0,
            content="Highly relevant text.",
            score=0.90,
            retrieval_methods=["semantic"],
        ),
        RetrievalCandidate(
            chunk_id="c2",
            document_id="d1",
        user_id="user-test",
            filename="doc.txt",
            page_number=None,
            chunk_index=1,
            content="Low relevance text.",
            score=0.30,
            retrieval_methods=["semantic"],
        ),
    ]
    fake_hybrid = FakeHybridRetriever(sample_candidates=items)
    retriever = RAGRetriever(hybrid_service=fake_hybrid)

    # Filter with min_score=0.50
    results = retriever.retrieve(query="query", user_id="user-test", min_score=0.50)
    assert len(results) == 1
    assert results[0].chunk_id == "c1"


def test_retriever_empty_results():
    fake_hybrid = FakeHybridRetriever(sample_candidates=[])
    retriever = RAGRetriever(hybrid_service=fake_hybrid)

    results = retriever.retrieve(query="empty query", user_id="user-test")
    assert results == []
