"""Evaluator for Generation Quality, Context Relevance, Groundedness, and Citations."""

from typing import Any, List, Optional, Set
from app.core.logging import get_logger
from app.evaluation.metrics import (
    calculate_point_coverage,
    evaluate_citation_validity,
    evaluate_groundedness_lexical,
)
from app.evaluation.models import (
    AbstentionResult,
    AnswerRelevanceResult,
    CitationMetrics,
    ContextRelevanceResult,
    FaithfulnessResult,
)
from app.retrieval.tokenizer import Tokenizer

logger = get_logger("evaluation.generation")


class GenerationEvaluator:
    """Evaluates context relevance, answer point coverage, groundedness, citations, and abstention."""

    def __init__(self) -> None:
        self.tokenizer = Tokenizer()

    def evaluate_context_relevance(
        self,
        retrieved_chunk_ids: List[str],
        relevant_chunk_ids: List[str],
        context_text: str,
    ) -> ContextRelevanceResult:
        """Evaluate whether retrieved context contains ground truth relevant chunks."""
        if not relevant_chunk_ids:
            # Unanswerable query case
            score = 1.0 if not retrieved_chunk_ids or not context_text.strip() else 0.5
            return ContextRelevanceResult(
                relevance_score=score,
                relevant_chunks_found=0,
                total_chunks_retrieved=len(retrieved_chunk_ids),
                explanation="No ground-truth chunks required for unanswerable query.",
            )

        relevant_set = set(relevant_chunk_ids)
        hits = [cid for cid in retrieved_chunk_ids if cid in relevant_set]
        found_count = len(hits)
        total_count = len(retrieved_chunk_ids)

        score = float(found_count / total_count) if total_count > 0 else 0.0
        explanation = (
            f"Found {found_count}/{total_count} relevant chunks in retrieved context "
            f"({len(relevant_set)} total ground-truth chunks)."
        )

        return ContextRelevanceResult(
            relevance_score=round(score, 4),
            relevant_chunks_found=found_count,
            total_chunks_retrieved=total_count,
            explanation=explanation,
        )

    def evaluate_answer_relevance(
        self,
        answer: str,
        expected_points: List[str],
        is_fallback: bool = False,
        expected_abstention: bool = False,
    ) -> AnswerRelevanceResult:
        """Evaluate whether the generated answer covers the expected factual points."""
        if expected_abstention:
            passed = is_fallback or "could not find" in answer.lower() or "unable" in answer.lower()
            return AnswerRelevanceResult(
                relevance_score=1.0 if passed else 0.0,
                expected_points_covered=["Safe abstention triggered as expected"] if passed else [],
                missing_points=[] if passed else ["Failed to abstain on unanswerable query"],
                coverage_ratio=1.0 if passed else 0.0,
                passed=passed,
                explanation="Correctly refrained from hallucinating." if passed else "Hallucinated instead of abstaining.",
            )

        if not expected_points:
            return AnswerRelevanceResult(
                relevance_score=1.0 if answer.strip() else 0.0,
                expected_points_covered=[],
                missing_points=[],
                coverage_ratio=1.0,
                passed=bool(answer.strip()),
                explanation="No explicit ground-truth points specified; answer is non-empty.",
            )

        covered, missing, ratio = calculate_point_coverage(
            answer=answer,
            expected_points=expected_points,
            tokenizer=self.tokenizer,
        )

        passed = ratio >= 0.50
        explanation = f"Covered {len(covered)}/{len(expected_points)} expected factual points ({ratio * 100:.1f}%)."

        return AnswerRelevanceResult(
            relevance_score=round(ratio, 4),
            expected_points_covered=covered,
            missing_points=missing,
            coverage_ratio=round(ratio, 4),
            passed=passed,
            explanation=explanation,
        )

    def evaluate_faithfulness(
        self,
        answer: str,
        context: str,
    ) -> FaithfulnessResult:
        """Evaluate whether generated answer claims are entailed by the context."""
        score, grounded, supported, unsupported = evaluate_groundedness_lexical(
            answer=answer,
            context=context,
            tokenizer=self.tokenizer,
        )

        explanation = (
            f"Factual groundedness: {len(supported)} claims supported, "
            f"{len(unsupported)} unsupported claims detected."
        )

        return FaithfulnessResult(
            faithfulness_score=round(score, 4),
            grounded=grounded,
            supported_claims=supported,
            unsupported_claims=unsupported,
            explanation=explanation,
        )

    def evaluate_citations(
        self,
        sources: List[Any],
        valid_chunk_ids: Set[str],
        relevant_chunk_ids: Set[str],
    ) -> CitationMetrics:
        """Evaluate citation presence, validity, and relevance."""
        present, valid, relevant, cited, invalid = evaluate_citation_validity(
            sources=sources,
            valid_chunk_ids=valid_chunk_ids,
            relevant_chunk_ids=relevant_chunk_ids,
        )

        return CitationMetrics(
            citation_present=present,
            citation_valid=valid,
            citation_relevant=relevant,
            citation_grounded=present and valid,
            cited_chunks=cited,
            invalid_chunks=invalid,
        )

    def evaluate_abstention(
        self,
        answer: str,
        is_fallback: bool,
        expected_abstention: bool,
    ) -> AbstentionResult:
        """Evaluate whether the system correctly handles unanswerable queries."""
        if not expected_abstention:
            return AbstentionResult(
                is_unanswerable=False,
                correctly_abstained=True,
                explanation="Query is answerable.",
            )

        refusal_phrases = [
            "could not find relevant information",
            "could not find enough relevant information",
            "unable to provide a reliable answer",
            "i do not have access",
        ]
        abstained = is_fallback or any(phrase in answer.lower() for phrase in refusal_phrases)

        return AbstentionResult(
            is_unanswerable=True,
            correctly_abstained=abstained,
            explanation=(
                "Safely returned fallback/refusal without hallucinating."
                if abstained
                else "Failed to abstain; generated an unsupported response."
            ),
        )
