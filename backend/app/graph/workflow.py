"""LangGraph workflow builder for DocuMind AI Agentic RAG."""

from typing import Optional
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.core.logging import get_logger
from app.graph.edges import (
    route_after_context_evaluation,
    route_after_groundedness_check,
)
from app.graph.nodes import RAGGraphNodes, rag_graph_nodes
from app.graph.state import RAGGraphState

logger = get_logger("graph.workflow")


def build_rag_graph(nodes: Optional[RAGGraphNodes] = None) -> CompiledStateGraph:
    """
    Construct and compile the stateful LangGraph Agentic RAG workflow.

    Topology:
        START
          ↓
        analyze_query
          ↓
        resolve_query
          ↓
        rewrite_query <────────────────┐ (Conditional Retry Loop)
          ↓                           │
        retrieve_documents            │
          ↓                           │
        build_context                 │
          ↓                           │
        evaluate_context              │
          ├── [Sufficient] ───────────┼──> generate_answer
          ├── [Insufficient & Retry] ─┘          ↓
          └── [Insufficient & Maxed] ──> fallback   build_citations
                                           │        ↓
                                           │     check_groundedness
                                           │       ├── [Grounded] ────> END
                                           │       └── [Ungrounded] ──> fallback
                                           └──────────────────────────> END
    """
    node_handler = nodes or rag_graph_nodes
    workflow = StateGraph(RAGGraphState)

    # 1. Register Graph Nodes
    workflow.add_node("analyze_query", node_handler.analyze_query_node)
    workflow.add_node("resolve_query", node_handler.resolve_query_node)
    workflow.add_node("rewrite_query", node_handler.rewrite_query_node)
    workflow.add_node("retrieve_documents", node_handler.retrieve_documents_node)
    workflow.add_node("build_context", node_handler.build_context_node)
    workflow.add_node("evaluate_context", node_handler.evaluate_context_node)
    workflow.add_node("generate_answer", node_handler.generate_answer_node)
    workflow.add_node("build_citations", node_handler.build_citations_node)
    workflow.add_node("validate_citations", node_handler.validate_citations_node)
    workflow.add_node("check_groundedness", node_handler.check_groundedness_node)
    workflow.add_node("fallback", node_handler.fallback_node)

    # 2. Linear Entry Flow
    workflow.add_edge(START, "analyze_query")
    workflow.add_edge("analyze_query", "resolve_query")
    workflow.add_edge("resolve_query", "rewrite_query")
    workflow.add_edge("rewrite_query", "retrieve_documents")
    workflow.add_edge("retrieve_documents", "build_context")
    workflow.add_edge("build_context", "evaluate_context")

    # 3. Conditional Branching after Context Sufficiency Evaluation
    workflow.add_conditional_edges(
        "evaluate_context",
        route_after_context_evaluation,
        {
            "generate_answer": "generate_answer",
            "rewrite_query": "rewrite_query",
            "fallback": "fallback",
        },
    )

    # 4. Generation & Provenance Flow
    workflow.add_edge("generate_answer", "build_citations")
    workflow.add_edge("build_citations", "validate_citations")
    workflow.add_edge("validate_citations", "check_groundedness")

    # 5. Conditional Branching after Groundedness Validation
    workflow.add_conditional_edges(
        "check_groundedness",
        route_after_groundedness_check,
        {
            END: END,
            "fallback": "fallback",
        },
    )

    # 6. Fallback Termination
    workflow.add_edge("fallback", END)

    compiled = workflow.compile()
    logger.info("Compiled LangGraph Agentic RAG workflow successfully.")
    return compiled


# Singleton compiled graph instance
_compiled_rag_graph: Optional[CompiledStateGraph] = None


def get_rag_graph() -> CompiledStateGraph:
    """Retrieve or initialize the pre-compiled singleton LangGraph workflow."""
    global _compiled_rag_graph
    if _compiled_rag_graph is None:
        _compiled_rag_graph = build_rag_graph()
    return _compiled_rag_graph
