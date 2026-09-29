"""Unit tests for LangGraph conditional edge routing."""

from langgraph.graph import END
from app.graph.edges import (
    route_after_context_evaluation,
    route_after_groundedness_check,
)
from app.graph.state import RAGGraphState


def test_route_after_context_evaluation_sufficient():
    state: RAGGraphState = {
        "context_sufficient": True,
        "retry_count": 0,
        "max_retries": 2,
    }
    decision = route_after_context_evaluation(state)
    assert decision == "generate_answer"


def test_route_after_context_evaluation_insufficient_retries():
    state: RAGGraphState = {
        "context_sufficient": False,
        "retry_count": 0,
        "max_retries": 2,
    }
    decision = route_after_context_evaluation(state)
    assert decision == "rewrite_query"


def test_route_after_context_evaluation_max_retries_exhausted():
    state: RAGGraphState = {
        "context_sufficient": False,
        "retry_count": 2,
        "max_retries": 2,
    }
    decision = route_after_context_evaluation(state)
    assert decision == "fallback"


def test_route_after_groundedness_check_grounded():
    state: RAGGraphState = {
        "grounded": True,
    }
    decision = route_after_groundedness_check(state)
    assert decision == END


def test_route_after_groundedness_check_ungrounded():
    state: RAGGraphState = {
        "grounded": False,
    }
    decision = route_after_groundedness_check(state)
    assert decision == "fallback"
