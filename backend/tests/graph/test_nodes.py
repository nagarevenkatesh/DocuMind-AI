"""Unit tests for individual LangGraph node functions."""

import pytest
from app.graph.nodes import RAGGraphNodes
from app.graph.state import RAGGraphState
from app.retrieval.models import RetrievalCandidate


@pytest.mark.asyncio
async def test_analyze_query_node():
    nodes = RAGGraphNodes()
    state: RAGGraphState = {
        "query": "What are the rules in POL-SEC-998 for MFA?",
        "trace": [],
    }

    result = nodes.analyze_query_node(state)
    analysis = result["query_analysis"]

    assert analysis["is_retrieval_suitable"] is True
    assert analysis["has_technical_identifiers"] is True
    assert "pol-sec-998" in [t.lower() for t in analysis["technical_terms"]]
    assert "analyze_query" in result["trace"]


@pytest.mark.asyncio
async def test_rewrite_query_node_retry_expansion():
    nodes = RAGGraphNodes()

    # Initial pass (retry_count = 0)
    state_init: RAGGraphState = {
        "resolved_query": "What is the vacation policy?",
        "retry_count": 0,
        "query_analysis": {"technical_terms": []},
        "trace": [],
    }
    res_init = nodes.rewrite_query_node(state_init)
    assert res_init["rewritten_query"] == "What is the vacation policy?"

    # Retry pass (retry_count = 1)
    state_retry: RAGGraphState = {
        "resolved_query": "What is the vacation policy?",
        "retry_count": 1,
        "query_analysis": {"technical_terms": ["hr-vac-01"]},
        "trace": [],
    }
    res_retry = nodes.rewrite_query_node(state_retry)
    assert "hr-vac-01" in res_retry["rewritten_query"]


@pytest.mark.asyncio
async def test_evaluate_context_node():
    nodes = RAGGraphNodes()

    # Case 1: Empty context -> Insufficient
    empty_state: RAGGraphState = {
        "query": "What is the policy?",
        "retrieved_candidates": [],
        "context": "",
        "trace": [],
    }
    res_empty = nodes.evaluate_context_node(empty_state)
    assert res_empty["context_sufficient"] is False

    # Case 2: Candidate with good score -> Sufficient
    cand = RetrievalCandidate(
        chunk_id="chunk-1",
        document_id="doc-1",
        user_id="user-test",
        filename="policy.pdf",
        page_number=1,
        chunk_index=0,
        content="The vacation policy provides 18 days annual leave.",
        score=0.95,
        semantic_score=0.88,
        bm25_score=12.0,
        normalized_semantic_score=0.9,
        normalized_bm25_score=0.9,
        fusion_score=0.9,
        reranker_score=0.95,
        retrieval_methods=["semantic", "bm25"],
    )
    good_state: RAGGraphState = {
        "query": "vacation policy annual leave",
        "retrieved_candidates": [cand],
        "context": "The vacation policy provides 18 days annual leave.",
        "trace": [],
    }
    res_good = nodes.evaluate_context_node(good_state)
    assert res_good["context_sufficient"] is True


@pytest.mark.asyncio
async def test_check_groundedness_node():
    nodes = RAGGraphNodes()

    # Grounded answer
    cand = RetrievalCandidate(
        chunk_id="chunk-grounded", document_id="doc-grounded", user_id="user-test",
        filename="policy.pdf", chunk_index=0,
        content="Under the policy, employees receive 18 days of annual paid leave.", score=0.9,
    )
    grounded_state: RAGGraphState = {
        "answer": "Employees receive 18 days of annual paid leave. [S1]",
        "context": "Under the policy, employees receive 18 days of annual paid leave.",
        "context_candidates": [cand],
        "trace": [],
    }
    validation = nodes.validate_citations_node(grounded_state)
    grounded_state.update(validation)
    res_grounded = nodes.check_groundedness_node(grounded_state)
    assert res_grounded["grounded"] is True

    # Empty answer -> Not grounded
    empty_state: RAGGraphState = {
        "answer": "",
        "context": "Some context",
        "trace": [],
    }
    res_empty = nodes.check_groundedness_node(empty_state)
    assert res_empty["grounded"] is False


@pytest.mark.asyncio
async def test_fallback_node():
    nodes = RAGGraphNodes()

    state_insufficient: RAGGraphState = {
        "context_sufficient": False,
        "grounded": False,
        "trace": [],
    }
    res_fallback = nodes.fallback_node(state_insufficient)
    assert "could not find relevant information" in res_fallback["answer"].lower() or "could not find" in res_fallback["answer"].lower()
    assert res_fallback["is_fallback"] is True
