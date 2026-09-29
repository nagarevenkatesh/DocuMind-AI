"""Mathematical metric computations for RAG evaluation."""

import re
from typing import Any, Dict, List, Optional, Set, Tuple
from app.retrieval.tokenizer import Tokenizer


def calculate_precision_at_k(
    retrieved_ids: List[str],
    relevant_ids: List[str],
    k: int,
) -> float:
    """
    Calculate Precision@K:
    Precision@K = (Number of relevant retrieved items in top K) / K
    """
    if k <= 0:
        return 0.0
    if not relevant_ids:
        return 1.0 if not retrieved_ids else 0.0

    top_k_retrieved = retrieved_ids[:k]
    relevant_set = set(relevant_ids)
    hits = sum(1 for item_id in top_k_retrieved if item_id in relevant_set)
    return min(1.0, float(hits / k))


def calculate_recall_at_k(
    retrieved_ids: List[str],
    relevant_ids: List[str],
    k: int,
) -> float:
    """
    Calculate Recall@K:
    Recall@K = (Number of relevant retrieved items in top K) / (Total number of relevant items)
    """
    if not relevant_ids or k <= 0:
        return 0.0

    top_k_retrieved = retrieved_ids[:k]
    relevant_set = set(relevant_ids)
    # Unique relevant chunks found in top K
    found_relevant = set(top_k_retrieved) & relevant_set
    return min(1.0, float(len(found_relevant) / len(relevant_set)))


def calculate_mrr(
    retrieved_ids: List[str],
    relevant_ids: List[str],
) -> Tuple[float, Optional[int]]:
    """
    Calculate Reciprocal Rank (RR) for a single query:
    RR = 1 / rank_of_first_relevant_item (1-based)
    Returns (reciprocal_rank, first_rank).
    """
    if not relevant_ids or not retrieved_ids:
        return 0.0, None

    relevant_set = set(relevant_ids)
    for rank_idx, item_id in enumerate(retrieved_ids, start=1):
        if item_id in relevant_set:
            return float(1.0 / rank_idx), rank_idx

    return 0.0, None


def calculate_hit_rate_at_k(
    retrieved_ids: List[str],
    relevant_ids: List[str],
    k: int,
) -> float:
    """
    Calculate Hit Rate@K:
    Hit Rate@K = 1.0 if at least one relevant item appears in top K, else 0.0
    """
    if not relevant_ids:
        return 1.0 if not retrieved_ids else 0.0
    if k <= 0:
        return 0.0

    top_k_retrieved = retrieved_ids[:k]
    relevant_set = set(relevant_ids)
    for item_id in top_k_retrieved:
        if item_id in relevant_set:
            return 1.0
    return 0.0


def calculate_point_coverage(
    answer: str,
    expected_points: List[str],
    tokenizer: Optional[Tokenizer] = None,
) -> Tuple[List[str], List[str], float]:
    """
    Evaluate which expected ground-truth bullet points are covered in the generated answer.
    Returns: (covered_points, missing_points, coverage_ratio).
    """
    if not expected_points:
        return [], [], 1.0

    if not answer or not answer.strip():
        return [], list(expected_points), 0.0

    tok = tokenizer or Tokenizer()
    answer_tokens = set(tok.tokenize(answer))

    covered: List[str] = []
    missing: List[str] = []

    for point in expected_points:
        point_tokens = set(tok.tokenize(point))
        # Filter out common stop words from point tokens for matching
        stop_words = {"the", "a", "an", "is", "are", "and", "or", "in", "of", "to", "for", "with", "by", "that", "this"}
        content_tokens = {t for t in point_tokens if t not in stop_words and len(t) > 1}

        if not content_tokens:
            covered.append(point)
            continue

        overlap = content_tokens.intersection(answer_tokens)
        # Point is covered if >= 50% of key tokens appear in the answer
        if len(overlap) >= max(1, len(content_tokens) // 2):
            covered.append(point)
        else:
            missing.append(point)

    coverage_ratio = len(covered) / len(expected_points)
    return covered, missing, float(coverage_ratio)


def evaluate_groundedness_lexical(
    answer: str,
    context: str,
    tokenizer: Optional[Tokenizer] = None,
) -> Tuple[float, bool, List[str], List[str]]:
    """
    Evaluate factual groundedness by decomposing the answer into sentence claims
    and checking token overlap against the retrieved context.
    Returns: (faithfulness_score, is_grounded, supported_claims, unsupported_claims).
    """
    if not answer or not answer.strip():
        return 0.0, False, [], ["Empty answer generated."]

    # Handle standard fallback / refusal responses safely
    refusal_markers = [
        "could not find relevant information",
        "could not find enough relevant information",
        "unable to provide a reliable answer",
        "i do not have access",
    ]
    if any(marker in answer.lower() for marker in refusal_markers):
        return 1.0, True, ["System safely abstained/refused without fabricating facts."], []

    if not context or not context.strip():
        return 0.0, False, [], [f"Answer generated without context: '{answer[:100]}'"]

    tok = tokenizer or Tokenizer()
    context_tokens = set(tok.tokenize(context))

    # Split answer into sentence-level claims
    raw_sentences = re.split(r"[.!?\n]+", answer)
    sentences = [s.strip() for s in raw_sentences if len(s.strip()) > 10]

    if not sentences:
        sentences = [answer.strip()]

    supported_claims: List[str] = []
    unsupported_claims: List[str] = []

    stop_words = {"the", "a", "an", "is", "are", "and", "or", "in", "of", "to", "for", "with", "by", "that", "this", "it", "its", "based", "on", "provided", "documents"}

    for sentence in sentences:
        sent_tokens = set(tok.tokenize(sentence))
        content_tokens = {t for t in sent_tokens if t not in stop_words and len(t) > 1}

        if not content_tokens:
            supported_claims.append(sentence)
            continue

        overlap = content_tokens.intersection(context_tokens)
        overlap_ratio = len(overlap) / len(content_tokens)

        # Claim is supported if >= 40% of its content terms are grounded in context
        if overlap_ratio >= 0.40 or len(overlap) >= 3:
            supported_claims.append(sentence)
        else:
            unsupported_claims.append(sentence)

    faithfulness_score = len(supported_claims) / len(sentences) if sentences else 1.0
    is_grounded = len(unsupported_claims) == 0 and faithfulness_score >= 0.70

    return float(faithfulness_score), is_grounded, supported_claims, unsupported_claims


def evaluate_citation_validity(
    sources: List[Any],
    valid_chunk_ids: Set[str],
    relevant_chunk_ids: Set[str],
) -> Tuple[bool, bool, bool, List[str], List[str]]:
    """
    Evaluate citation presence, validity against document store, and relevance to ground truth.
    Returns: (citation_present, citation_valid, citation_relevant, cited_chunks, invalid_chunks).
    """
    if not sources:
        return False, True, False, [], []

    cited_chunks: List[str] = []
    invalid_chunks: List[str] = []

    for src in sources:
        chunk_id = getattr(src, "chunk_id", None)
        if isinstance(src, dict):
            chunk_id = src.get("chunk_id")
        if chunk_id:
            cited_chunks.append(chunk_id)
            if valid_chunk_ids and chunk_id not in valid_chunk_ids:
                invalid_chunks.append(chunk_id)

    citation_present = len(cited_chunks) > 0
    citation_valid = len(invalid_chunks) == 0

    # Relevant if at least one cited chunk is in ground-truth relevant chunks
    citation_relevant = True
    if relevant_chunk_ids and cited_chunks:
        citation_relevant = any(cid in relevant_chunk_ids for cid in cited_chunks)

    return citation_present, citation_valid, citation_relevant, cited_chunks, invalid_chunks
