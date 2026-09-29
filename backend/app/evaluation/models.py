"""Data models and schemas for DocuMind AI RAG evaluation framework."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class QueryCategory(str, Enum):
    """Evaluation query classification categories."""

    FACTUAL = "factual"  # Direct factual questions with exact in-doc answers
    MULTI_HOP = "multi_hop"  # Questions synthesizing across multiple chunks
    CROSS_DOCUMENT = "cross_document"  # Questions requiring info from multiple documents
    KEYWORD_HEAVY = "keyword_heavy"  # Questions with exact technical IDs, codes, acronyms
    SEMANTIC = "semantic"  # Conceptual / paraphrased queries without keyword overlap
    UNANSWERABLE = "unanswerable"  # Queries with missing info to verify abstention / fallback
    AMBIGUOUS = "ambiguous"  # Ambiguous or conversational follow-up questions


class EvaluationQuery(BaseModel):
    """Single evaluation benchmark query item with ground-truth annotations."""

    query_id: str = Field(..., description="Unique query identifier (e.g. 'q001')")
    question: str = Field(..., description="User query text")
    category: QueryCategory = Field(..., description="Query classification category")
    difficulty: str = Field("medium", description="Difficulty level ('easy', 'medium', 'hard')")
    document_ids: List[str] = Field(default_factory=list, description="Target document IDs")
    relevant_chunk_ids: List[str] = Field(
        default_factory=list, description="Ground truth relevant chunk UUIDs"
    )
    expected_answer_points: List[str] = Field(
        default_factory=list, description="Key factual bullet points expected in generated answer"
    )
    expected_abstention: bool = Field(
        False, description="Whether the system is expected to abstain / fallback"
    )
    conversation_context: Optional[List[Dict[str, str]]] = Field(
        None, description="Prior conversational turns for multi-turn follow-up evaluation"
    )


class RetrievalMetrics(BaseModel):
    """Information retrieval quality metrics for a single query."""

    precision_at_k: Dict[int, float] = Field(
        default_factory=dict, description="Precision at K (K in [1, 3, 5, 10])"
    )
    recall_at_k: Dict[int, float] = Field(
        default_factory=dict, description="Recall at K (K in [1, 3, 5, 10])"
    )
    mrr: float = Field(0.0, description="Reciprocal rank of first relevant chunk")
    hit_rate_at_k: Dict[int, float] = Field(
        default_factory=dict, description="Hit rate at K (1.0 if any relevant in top K else 0.0)"
    )
    retrieved_chunk_ids: List[str] = Field(default_factory=list, description="Retrieved chunk IDs")
    first_relevant_rank: Optional[int] = Field(
        None, description="1-based rank of the first relevant chunk found, or None"
    )


class MethodRetrievalComparison(BaseModel):
    """Comparative retrieval performance across retrieval methods for a query."""

    semantic_metrics: RetrievalMetrics
    keyword_metrics: RetrievalMetrics
    hybrid_metrics: RetrievalMetrics
    reranked_metrics: RetrievalMetrics


class ContextRelevanceResult(BaseModel):
    """Evaluation of retrieved context relevance to the query."""

    relevance_score: float = Field(..., description="Score [0.0, 1.0]")
    relevant_chunks_found: int = Field(0, description="Count of retrieved chunks matching ground truth")
    total_chunks_retrieved: int = Field(0, description="Total chunks in context")
    explanation: str = Field("", description="Diagnostic explanation")


class AnswerRelevanceResult(BaseModel):
    """Evaluation of generated answer relevance and expected point coverage."""

    relevance_score: float = Field(..., description="Score [0.0, 1.0]")
    expected_points_covered: List[str] = Field(default_factory=list)
    missing_points: List[str] = Field(default_factory=list)
    coverage_ratio: float = Field(0.0, description="Proportion of expected points addressed")
    passed: bool = Field(True, description="Whether answer satisfies minimum coverage")
    explanation: str = Field("", description="Diagnostic explanation")


class FaithfulnessResult(BaseModel):
    """Evaluation of answer factual groundedness against retrieved context."""

    faithfulness_score: float = Field(..., description="Groundedness score [0.0, 1.0]")
    grounded: bool = Field(True, description="Whether answer is free of hallucinations")
    supported_claims: List[str] = Field(default_factory=list)
    unsupported_claims: List[str] = Field(default_factory=list)
    explanation: str = Field("", description="Diagnostic explanation")


class CitationMetrics(BaseModel):
    """Evaluation of citation validity, presence, and relevance."""

    citation_present: bool = Field(False, description="Whether answer contains source citations")
    citation_valid: bool = Field(True, description="Whether cited chunk IDs exist in document store")
    citation_relevant: bool = Field(
        True, description="Whether cited chunks are relevant to the query/ground truth"
    )
    citation_grounded: bool = Field(True, description="Whether cited snippets support the claim")
    cited_chunks: List[str] = Field(default_factory=list)
    invalid_chunks: List[str] = Field(default_factory=list)


class AbstentionResult(BaseModel):
    """Evaluation of system behavior on unanswerable queries."""

    is_unanswerable: bool = Field(False)
    correctly_abstained: bool = Field(True)
    explanation: str = Field("")


class LatencyBreakdown(BaseModel):
    """High-resolution timing breakdown for RAG pipeline stages in milliseconds."""

    query_preprocessing_ms: float = 0.0
    query_rewriting_ms: float = 0.0
    semantic_retrieval_ms: float = 0.0
    bm25_retrieval_ms: float = 0.0
    hybrid_fusion_ms: float = 0.0
    reranking_ms: float = 0.0
    context_evaluation_ms: float = 0.0
    llm_generation_ms: float = 0.0
    citation_generation_ms: float = 0.0
    groundedness_check_ms: float = 0.0
    end_to_end_ms: float = 0.0


class QueryEvaluationResult(BaseModel):
    """Comprehensive evaluation record for a single evaluation query."""

    query_id: str
    question: str
    category: str
    difficulty: str
    generated_answer: str
    retrieval_comparison: MethodRetrievalComparison
    context_relevance: ContextRelevanceResult
    answer_relevance: AnswerRelevanceResult
    faithfulness: FaithfulnessResult
    citation_metrics: CitationMetrics
    abstention_result: Optional[AbstentionResult] = None
    latency: LatencyBreakdown
    failure_category: Optional[str] = Field(
        None,
        description="Failure classification ('retrieval_miss', 'poor_ranking', 'hallucination', etc.)",
    )
    trace: List[str] = Field(default_factory=list)


class AggregateEvaluationReport(BaseModel):
    """Aggregated benchmark report across all queries in an evaluation dataset."""

    dataset_name: str
    dataset_version: str
    timestamp: str
    total_queries: int
    category_distribution: Dict[str, int]

    # Retrieval Aggregate Metrics (for primary / reranked pipeline)
    mean_precision_at_1: float
    mean_precision_at_3: float
    mean_precision_at_5: float
    mean_precision_at_10: float
    mean_recall_at_1: float
    mean_recall_at_3: float
    mean_recall_at_5: float
    mean_recall_at_10: float
    mean_mrr: float
    hit_rate_at_1: float
    hit_rate_at_3: float
    hit_rate_at_5: float
    hit_rate_at_10: float

    # Comparative Retrieval Table
    method_comparison: Dict[str, Dict[str, float]]

    # Generation Quality & Groundedness
    mean_context_relevance: float
    mean_answer_relevance: float
    mean_faithfulness: float
    overall_grounded_rate: float
    citation_validity_rate: float
    abstention_accuracy: float

    # Latency Percentiles (in milliseconds)
    latency_summary: Dict[str, Dict[str, float]]

    # Failure Analysis Breakdown
    failure_counts: Dict[str, int]
    failed_query_ids: List[str]
