"""Unit tests for FusionEngine (Score Normalization, Deduplication, Weighted & RRF)."""

from app.retrieval.fusion import FusionEngine
from app.retrieval.models import RetrievalCandidate


def test_fusion_deduplication_combines_methods():
    sem_cand = RetrievalCandidate(
        chunk_id="chunk-shared",
        document_id="doc-1",
        user_id="user-test",
        filename="guide.pdf",
        page_number=1,
        chunk_index=0,
        content="Shared content found by both retrievers.",
        score=0.85,
        semantic_score=0.85,
        retrieval_methods=["semantic"],
    )

    kw_cand = RetrievalCandidate(
        chunk_id="chunk-shared",
        document_id="doc-1",
        user_id="user-test",
        filename="guide.pdf",
        page_number=1,
        chunk_index=0,
        content="Shared content found by both retrievers.",
        score=14.5,
        bm25_score=14.5,
        retrieval_methods=["bm25"],
    )

    fusion = FusionEngine(semantic_weight=0.6, keyword_weight=0.4, fusion_method="weighted")
    fused = fusion.fuse(semantic_candidates=[sem_cand], keyword_candidates=[kw_cand])

    assert len(fused) == 1
    item = fused[0]
    assert item.chunk_id == "chunk-shared"
    assert "semantic" in item.retrieval_methods
    assert "bm25" in item.retrieval_methods
    assert item.semantic_score == 0.85
    assert item.bm25_score == 14.5
    assert item.fusion_score is not None


def test_fusion_weighted_score_calculation():
    c1 = RetrievalCandidate(
        chunk_id="c1",
        document_id="d1",
        user_id="user-test",
        filename="f1.txt",
        chunk_index=0,
        content="High semantic, low BM25",
        score=0.90,
        semantic_score=0.90,
        retrieval_methods=["semantic"],
    )
    c2 = RetrievalCandidate(
        chunk_id="c2",
        document_id="d1",
        user_id="user-test",
        filename="f2.txt",
        chunk_index=0,
        content="Low semantic, high BM25",
        score=0.50,
        semantic_score=0.50,
        retrieval_methods=["semantic"],
    )
    c3 = RetrievalCandidate(
        chunk_id="c1",
        document_id="d1",
        user_id="user-test",
        filename="f1.txt",
        chunk_index=0,
        content="High semantic, low BM25",
        score=5.0,
        bm25_score=5.0,
        retrieval_methods=["bm25"],
    )
    c4 = RetrievalCandidate(
        chunk_id="c2",
        document_id="d1",
        user_id="user-test",
        filename="f2.txt",
        chunk_index=0,
        content="Low semantic, high BM25",
        score=20.0,
        bm25_score=20.0,
        retrieval_methods=["bm25"],
    )

    fusion = FusionEngine(semantic_weight=0.5, keyword_weight=0.5, fusion_method="weighted")
    fused = fusion.fuse(semantic_candidates=[c1, c2], keyword_candidates=[c3, c4])

    assert len(fused) == 2
    for cand in fused:
        assert 0.0 <= cand.fusion_score <= 1.0


def test_fusion_rrf_method():
    c1 = RetrievalCandidate(
        chunk_id="c1",
        document_id="d1",
        user_id="user-test",
        filename="f1.txt",
        chunk_index=0,
        content="Rank 1 in semantic",
        score=0.95,
        semantic_score=0.95,
        retrieval_methods=["semantic"],
    )
    c2 = RetrievalCandidate(
        chunk_id="c2",
        document_id="d1",
        user_id="user-test",
        filename="f2.txt",
        chunk_index=0,
        content="Rank 1 in BM25",
        score=18.0,
        bm25_score=18.0,
        retrieval_methods=["bm25"],
    )

    fusion = FusionEngine(fusion_method="rrf", rrf_k=60)
    fused = fusion.fuse(semantic_candidates=[c1], keyword_candidates=[c2])

    assert len(fused) == 2
    # Each was rank 1 in their respective retriever: 1 / (60 + 1)
    expected_score = 1.0 / 61.0
    assert abs(fused[0].fusion_score - expected_score) < 1e-5
    assert abs(fused[1].fusion_score - expected_score) < 1e-5


def test_fusion_empty_candidates():
    fusion = FusionEngine()
    assert fusion.fuse([], []) == []
