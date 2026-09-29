"""Unit tests for GenerationEvaluator groundedness, context relevance, and abstention."""

import pytest
from app.evaluation.generation_evaluator import GenerationEvaluator


def test_generation_evaluator_context_relevance():
    """Verify context relevance scoring with matching chunk IDs."""
    evaluator = GenerationEvaluator()

    # Full match (all relevant chunks retrieved)
    res1 = evaluator.evaluate_context_relevance(
        retrieved_chunk_ids=["c1", "c2", "c3"],
        relevant_chunk_ids=["c1", "c2"],
        context_text="Some retrieved context",
    )
    assert round(res1.relevance_score, 2) == 0.67
    assert res1.relevant_chunks_found == 2

    # Zero match
    res2 = evaluator.evaluate_context_relevance(
        retrieved_chunk_ids=["c4", "c5"],
        relevant_chunk_ids=["c1", "c2"],
        context_text="Irrelevant context",
    )
    assert res2.relevance_score == 0.0
    assert res2.relevant_chunks_found == 0


def test_generation_evaluator_answer_relevance():
    """Verify answer point coverage and passing threshold."""
    evaluator = GenerationEvaluator()

    answer = "The policy mandates password rotation every 90 days and full disk AES-256 encryption."
    expected_points = [
        "rotate passwords every 90 days",
        "AES-256 encryption",
        "mandatory daily reporting",  # Missing
    ]

    res = evaluator.evaluate_answer_relevance(answer, expected_points)
    assert len(res.expected_points_covered) == 2
    assert len(res.missing_points) == 1
    assert res.passed is True


def test_generation_evaluator_abstention():
    """Verify abstention detection on unanswerable queries."""
    evaluator = GenerationEvaluator()

    # Correct fallback refusal
    res1 = evaluator.evaluate_abstention(
        answer="I could not find relevant information in the uploaded documents.",
        is_fallback=True,
        expected_abstention=True,
    )
    assert res1.is_unanswerable is True
    assert res1.correctly_abstained is True

    # Failed abstention (hallucinating an answer)
    res2 = evaluator.evaluate_abstention(
        answer="The pet reimbursement is $500 annually for all dogs.",
        is_fallback=False,
        expected_abstention=True,
    )
    assert res2.is_unanswerable is True
    assert res2.correctly_abstained is False
