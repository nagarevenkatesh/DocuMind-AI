"""Unit tests for LangGraph state definitions and isolation."""

from app.graph.state import RAGGraphState


def test_rag_graph_state_structure():
    state: RAGGraphState = {
        "conversation_id": "conv-123",
        "conversation_history": [],
        "query": "What is POL-SEC-998?",
        "resolved_query": "What is POL-SEC-998?",
        "rewritten_query": "What is POL-SEC-998?",
        "query_analysis": {"is_retrieval_suitable": True},
        "document_id": None,
        "top_k": 5,
        "retrieved_candidates": [],
        "context": "",
        "context_sufficient": True,
        "context_evaluation_reason": "Sufficient",
        "answer": "Answer text",
        "sources": [],
        "grounded": True,
        "groundedness_reason": "Supported",
        "retry_count": 0,
        "max_retries": 2,
        "is_fallback": False,
        "error": None,
        "trace": ["analyze_query", "retrieve_documents"],
    }

    assert state["query"] == "What is POL-SEC-998?"
    assert state["retry_count"] == 0
    assert len(state["trace"]) == 2


def test_state_isolation_between_requests():
    state_a: RAGGraphState = {"query": "Question A", "retry_count": 0, "trace": []}
    state_b: RAGGraphState = {"query": "Question B", "retry_count": 1, "trace": []}

    state_a["trace"].append("step_a")
    assert "step_a" not in state_b["trace"]
    assert state_a["query"] != state_b["query"]
