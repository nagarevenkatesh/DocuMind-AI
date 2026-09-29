"""Unit tests for citation validation and metrics."""

import pytest
from app.evaluation.generation_evaluator import GenerationEvaluator
from app.schemas.rag import RAGSource


def test_citation_evaluation_valid():
    """Verify citation validation with valid existing chunk IDs."""
    evaluator = GenerationEvaluator()

    sources = [
        RAGSource(
            chunk_id="chunk-001",
            document_id="doc-1",
            filename="policy.txt",
            page_number=1,
            chunk_index=0,
            score=0.95,
            snippet="Passwords rotate every 90 days.",
        )
    ]
    valid_chunks = {"chunk-001", "chunk-002", "chunk-003"}
    relevant_chunks = {"chunk-001"}

    metrics = evaluator.evaluate_citations(sources, valid_chunks, relevant_chunks)
    assert metrics.citation_present is True
    assert metrics.citation_valid is True
    assert metrics.citation_relevant is True
    assert metrics.citation_grounded is True
    assert metrics.cited_chunks == ["chunk-001"]
    assert len(metrics.invalid_chunks) == 0


def test_citation_evaluation_invalid():
    """Verify invalid citation detection when chunks do not exist."""
    evaluator = GenerationEvaluator()

    sources = [
        RAGSource(
            chunk_id="hallucinated-chunk-999",
            document_id="doc-1",
            filename="unknown.txt",
            page_number=1,
            chunk_index=0,
            score=0.5,
            snippet="Hallucinated claim.",
        )
    ]
    valid_chunks = {"chunk-001", "chunk-002"}
    relevant_chunks = {"chunk-001"}

    metrics = evaluator.evaluate_citations(sources, valid_chunks, relevant_chunks)
    assert metrics.citation_present is True
    assert metrics.citation_valid is False
    assert metrics.citation_relevant is False
    assert "hallucinated-chunk-999" in metrics.invalid_chunks
