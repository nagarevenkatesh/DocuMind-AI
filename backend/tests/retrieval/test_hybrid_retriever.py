"""Unit tests for HybridRetriever coordinator."""

import logging

from app.retrieval.fusion import FusionEngine
from app.retrieval.hybrid_retriever import HybridRetriever
from app.retrieval.keyword_retriever import KeywordRetriever
from app.retrieval.models import RetrievalCandidate
from app.retrieval.reranker import Reranker
from app.retrieval.semantic_retriever import SemanticRetriever


class FakeSemanticRetriever(SemanticRetriever):
    def __init__(self, candidates=None):
        self.candidates = candidates or []

    def retrieve(self, query: str, user_id: str, top_k: int = 10, document_id: str = None):
        return self.candidates


class FakeKeywordRetriever(KeywordRetriever):
    def __init__(self, candidates=None):
        self.candidates = candidates or []

    def retrieve(self, query: str, user_id: str, top_k: int = 10, document_id: str = None):
        return self.candidates


class FakeReranker(Reranker):
    def rerank(self, query: str, candidates, top_k: int = 5):
        return candidates[:top_k]


def test_hybrid_retriever_full_flow():
    sem_item = RetrievalCandidate(
        chunk_id="chunk-1",
        document_id="doc-1",
        user_id="user-test",
        filename="overview.pdf",
        chunk_index=0,
        content="Overview of platform.",
        score=0.85,
        semantic_score=0.85,
        retrieval_methods=["semantic"],
    )
    kw_item = RetrievalCandidate(
        chunk_id="chunk-2",
        document_id="doc-1",
        user_id="user-test",
        filename="overview.pdf",
        chunk_index=1,
        content="Exact code POL-2024.",
        score=15.0,
        bm25_score=15.0,
        retrieval_methods=["bm25"],
    )

    fake_sem = FakeSemanticRetriever(candidates=[sem_item])
    fake_kw = FakeKeywordRetriever(candidates=[kw_item])
    fake_reranker = FakeReranker()
    fusion = FusionEngine(semantic_weight=0.5, keyword_weight=0.5)

    hybrid = HybridRetriever(
        semantic_retriever=fake_sem,
        keyword_retriever=fake_kw,
        fusion_engine=fusion,
        reranker=fake_reranker,
    )

    results = hybrid.search(query="POL-2024 overview", user_id="user-test", top_k=2)

    assert len(results) == 2
    chunk_ids = [r.chunk_id for r in results]
    assert "chunk-1" in chunk_ids
    assert "chunk-2" in chunk_ids


def test_hybrid_retriever_empty_results():
    hybrid = HybridRetriever(
        semantic_retriever=FakeSemanticRetriever([]),
        keyword_retriever=FakeKeywordRetriever([]),
        reranker=FakeReranker(),
    )
    assert hybrid.search(query="nothing", user_id="user-test") == []


def test_hybrid_retriever_logs_query_length_without_query_text(caplog):
    hybrid = HybridRetriever(
        semantic_retriever=FakeSemanticRetriever([]),
        keyword_retriever=FakeKeywordRetriever([]),
        reranker=FakeReranker(),
    )
    private_query = "confidential account number 123456789"
    with caplog.at_level(logging.INFO, logger="documind.hybrid_retriever"):
        hybrid.search(query=private_query, user_id="user-test")
    assert private_query not in caplog.text
    assert f"query_chars={len(private_query)}" in caplog.text
