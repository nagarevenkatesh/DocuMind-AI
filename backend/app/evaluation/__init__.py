"""DocuMind AI RAG Evaluation Framework."""

from app.evaluation.dataset import EvaluationDataset, EvaluationDatasetLoader, ReferenceDocument
from app.evaluation.evaluator import RAGEvaluator
from app.evaluation.generation_evaluator import GenerationEvaluator
from app.evaluation.latency import LatencyTimer, calculate_percentile, compute_latency_statistics
from app.evaluation.metrics import (
    calculate_hit_rate_at_k,
    calculate_mrr,
    calculate_point_coverage,
    calculate_precision_at_k,
    calculate_recall_at_k,
    evaluate_citation_validity,
    evaluate_groundedness_lexical,
)
from app.evaluation.models import (
    AbstentionResult,
    AggregateEvaluationReport,
    AnswerRelevanceResult,
    CitationMetrics,
    ContextRelevanceResult,
    EvaluationQuery,
    FaithfulnessResult,
    LatencyBreakdown,
    MethodRetrievalComparison,
    QueryCategory,
    QueryEvaluationResult,
    RetrievalMetrics,
)
from app.evaluation.report import EvaluationReportGenerator
from app.evaluation.retrieval_evaluator import RetrievalEvaluator

__all__ = [
    "AbstentionResult",
    "AggregateEvaluationReport",
    "AnswerRelevanceResult",
    "CitationMetrics",
    "ContextRelevanceResult",
    "EvaluationDataset",
    "EvaluationDatasetLoader",
    "EvaluationQuery",
    "EvaluationReportGenerator",
    "FaithfulnessResult",
    "GenerationEvaluator",
    "LatencyBreakdown",
    "LatencyTimer",
    "MethodRetrievalComparison",
    "QueryCategory",
    "QueryEvaluationResult",
    "RAGEvaluator",
    "ReferenceDocument",
    "RetrievalEvaluator",
    "RetrievalMetrics",
    "calculate_hit_rate_at_k",
    "calculate_mrr",
    "calculate_percentile",
    "calculate_point_coverage",
    "calculate_precision_at_k",
    "calculate_recall_at_k",
    "compute_latency_statistics",
    "evaluate_citation_validity",
    "evaluate_groundedness_lexical",
]
