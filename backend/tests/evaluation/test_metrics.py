"""Unit tests for RAG evaluation mathematical metrics."""

import pytest
from app.evaluation.metrics import (
    calculate_hit_rate_at_k,
    calculate_mrr,
    calculate_point_coverage,
    calculate_precision_at_k,
    calculate_recall_at_k,
    evaluate_citation_validity,
    evaluate_groundedness_lexical,
)
from app.retrieval.tokenizer import Tokenizer


def test_calculate_precision_at_k():
    """Verify precision@k calculation across different K values."""
    retrieved = ["c1", "c2", "c3", "c4", "c5"]
    relevant = ["c1", "c3", "c9"]

    # K=1: 1 hit in 1 retrieved -> 1.0
    assert calculate_precision_at_k(retrieved, relevant, k=1) == 1.0
    # K=2: 1 hit in 2 retrieved -> 0.5
    assert calculate_precision_at_k(retrieved, relevant, k=2) == 0.5
    # K=3: 2 hits in 3 retrieved -> 2/3 = 0.6667
    assert round(calculate_precision_at_k(retrieved, relevant, k=3), 4) == 0.6667
    # K=5: 2 hits in 5 retrieved -> 2/5 = 0.4
    assert calculate_precision_at_k(retrieved, relevant, k=5) == 0.4

    # Edge cases
    assert calculate_precision_at_k([], relevant, k=5) == 0.0
    assert calculate_precision_at_k(retrieved, [], k=5) == 0.0
    assert calculate_precision_at_k(retrieved, relevant, k=0) == 0.0


def test_calculate_recall_at_k():
    """Verify recall@k calculation."""
    retrieved = ["c1", "c2", "c3", "c4", "c5"]
    relevant = ["c1", "c3", "c9", "c10"]  # Total 4 relevant

    # K=1: 1/4 = 0.25
    assert calculate_recall_at_k(retrieved, relevant, k=1) == 0.25
    # K=3: 2/4 = 0.5
    assert calculate_recall_at_k(retrieved, relevant, k=3) == 0.5
    # K=5: 2/4 = 0.5
    assert calculate_recall_at_k(retrieved, relevant, k=5) == 0.5

    # Edge cases
    assert calculate_recall_at_k([], relevant, k=5) == 0.0
    assert calculate_recall_at_k(retrieved, [], k=5) == 0.0


def test_calculate_mrr():
    """Verify Reciprocal Rank computation."""
    # First relevant chunk is at rank 1
    mrr, rank = calculate_mrr(["c1", "c2", "c3"], ["c1", "c5"])
    assert mrr == 1.0
    assert rank == 1

    # First relevant chunk is at rank 2
    mrr, rank = calculate_mrr(["c2", "c1", "c3"], ["c1", "c5"])
    assert mrr == 0.5
    assert rank == 2

    # First relevant chunk is at rank 4
    mrr, rank = calculate_mrr(["c2", "c3", "c4", "c1"], ["c1"])
    assert mrr == 0.25
    assert rank == 4

    # No relevant chunks retrieved
    mrr, rank = calculate_mrr(["c2", "c3", "c4"], ["c1"])
    assert mrr == 0.0
    assert rank is None


def test_calculate_hit_rate_at_k():
    """Verify Hit Rate@K computation."""
    retrieved = ["c2", "c3", "c1"]
    relevant = ["c1"]

    assert calculate_hit_rate_at_k(retrieved, relevant, k=1) == 0.0
    assert calculate_hit_rate_at_k(retrieved, relevant, k=2) == 0.0
    assert calculate_hit_rate_at_k(retrieved, relevant, k=3) == 1.0


def test_calculate_point_coverage():
    """Verify answer point coverage with token overlap."""
    tokenizer = Tokenizer()
    answer = "All employees must rotate their passwords every 90 days and use multi-factor authentication (MFA)."
    expected_points = [
        "rotate passwords every 90 days",
        "multi-factor authentication mandatory",
        "minimum length 30 characters",  # Missing
    ]

    covered, missing, ratio = calculate_point_coverage(answer, expected_points, tokenizer)
    assert len(covered) == 2
    assert len(missing) == 1
    assert "minimum length 30 characters" in missing
    assert round(ratio, 2) == 0.67


def test_evaluate_groundedness_lexical():
    """Verify claim groundedness checking against source context."""
    tokenizer = Tokenizer()
    context = "Enterprise Information Security Policy states that passwords must be rotated every 90 days."
    grounded_answer = "Under company policy, passwords are required to be rotated every 90 days."
    hallucinated_answer = "Employees must travel to headquarters in Tokyo every month for password audits."

    score1, grounded1, supp1, unsupp1 = evaluate_groundedness_lexical(grounded_answer, context, tokenizer)
    assert score1 >= 0.70
    assert grounded1 is True

    score2, grounded2, supp2, unsupp2 = evaluate_groundedness_lexical(hallucinated_answer, context, tokenizer)
    assert score2 < 0.50
    assert grounded2 is False
    assert len(unsupp2) > 0


def test_evaluate_citation_validity():
    """Verify citation presence and validity checks."""
    from app.schemas.rag import RAGSource

    sources = [
        RAGSource(chunk_id="chunk-001", document_id="doc-1", filename="sec.txt", page_number=1, chunk_index=0, score=0.9, snippet="test 1"),
        RAGSource(chunk_id="chunk-002", document_id="doc-1", filename="sec.txt", page_number=1, chunk_index=1, score=0.8, snippet="test 2"),
    ]
    valid_chunks = {"chunk-001", "chunk-002", "chunk-003"}
    relevant_chunks = {"chunk-001"}

    present, valid, relevant, cited, invalid = evaluate_citation_validity(sources, valid_chunks, relevant_chunks)
    assert present is True
    assert valid is True
    assert relevant is True
    assert cited == ["chunk-001", "chunk-002"]
    assert len(invalid) == 0
