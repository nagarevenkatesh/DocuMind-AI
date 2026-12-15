# DocuMind AI — LangGraph Agentic Workflow Specification

> Implementation note: this is a bounded LangGraph state workflow, not an autonomous agent system. Current query analysis, follow-up resolution, evidence grading, and groundedness checks are deterministic heuristics. The current graph uses hybrid retrieval/reranking within the retrieval node and then validates source anchors and lexical claim overlap. It does not run an NLI entailment model or guarantee factual accuracy. See the implementation in `backend/app/graph/`.

## 1. Architectural Motivation: Why LangGraph?

Traditional RAG implementations rely on linear Directed Acyclic Graphs (DAGs) or static chains (e.g., SimpleSequentialChain). These architectures suffer from critical limitations:
1. **No Error Recovery**: If initial retrieval returns poor results due to keyword mismatch or ambiguous pronouns, linear chains hallucinate or fail outright.
2. **Zero Context Self-Correction**: Linear chains lack the ability to grade retrieved documents and reformulate queries dynamically.
3. **Monolithic State**: State is passed implicitly across chain steps, making debugging, checkpointing, and step-by-step latency profiling difficult.

**LangGraph** solves these challenges by providing:
- **Stateful Cyclic Execution**: Enables loops for query reformulation, multi-hop retrieval, and generation retries.
- **Deterministic Conditional Edges**: Routes execution based on explicit heuristic or model-graded conditions.
- **Typed State Machine**: Every node receives and mutates a well-defined `AgentState` object.
- **Strict Bounded Execution**: Prevents infinite recursion via deterministic retry limits (`retry_count < max_retries`).

---

## 2. Agent State Definition

The workflow operates on a typed state definition implemented with `typing.TypedDict` and validated with Pydantic:

```python
from typing import TypedDict, List, Dict, Any, Optional
from langchain_core.messages import BaseMessage

class CitationRecord(TypedDict):
    citation_index: int          # e.g., 1, 2, 3
    document_id: str             # UUID of document
    filename: str                # Human-readable filename
    page_number: Optional[int]   # Page number (PDF) or row (CSV)
    chunk_id: str                # UUID of source chunk
    snippet: str                 # Exact cited sentence span

class AgentState(TypedDict):
    # User inputs
    raw_query: str                          # Original user prompt
    chat_history: List[BaseMessage]         # Prior turns in the conversation
    user_id: str                            # Authenticated user ID for multi-tenant isolation
    target_document_ids: Optional[List[str]]# Specific document filters if selected

    # Intermediate artifacts
    query_intent: str                       # "document_qa", "summarize", "compare", "chitchat", "out_of_scope"
    rewritten_query: str                    # Reformulated query with coreferences resolved
    retrieved_chunks: List[Dict[str, Any]]  # Raw candidates from FAISS + BM25 (Top 25)
    reranked_chunks: List[Dict[str, Any]]   # Cross-encoder scored candidates (Top 5)
    context_sufficiency_score: float        # Relevance score [0.0 - 1.0]
    is_context_sufficient: bool             # Decision flag

    # Generation & Grounding
    raw_generation: str                     # LLM answer with citation tokens
    citations: List[CitationRecord]         # Extracted and validated citation metadata
    faithfulness_score: float               # Groundedness score [0.0 - 1.0]
    is_faithful: bool                       # Entailment verification flag

    # Control flow & Diagnostics
    retry_count: int                        # Counter for query reformulation / generation loops
    max_retries: int                        # Safety upper bound (default: 2)
    next_action: str                        # Diagnostic router flag
    execution_trace: List[Dict[str, Any]]   # Timing and intermediate node metrics
    error_message: Optional[str]            # Captured failure details if any
```

---

## 3. Workflow Graph & State Transitions

```mermaid
flowchart TD
    Start([__START__]) --> NodeAnalyze[1. Query Analyzer]
    
    NodeAnalyze --> IntentCheck{Classify Intent}
    IntentCheck -->|Chitchat / Greeting| NodeDirect[Direct Response Node]
    IntentCheck -->|Document QA / Compare| NodeRewrite[2. Query Rewriter]
    IntentCheck -->|Out of Scope| NodeReject[Out of Scope Reject Node]
    
    NodeRewrite --> NodeRetrieve[3. Hybrid Retriever]
    NodeRetrieve --> NodeRerank[4. Cross-Encoder Reranker]
    NodeRerank --> NodeEvalCtx[5. Context Evaluator]
    
    NodeEvalCtx --> SufficiencyCheck{Context Sufficient?}
    SufficiencyCheck -->|YES| NodeGenerate[6. Answer Generator]
    SufficiencyCheck -->|NO & retry < max_retries| NodeRewrite
    SufficiencyCheck -->|NO & retry >= max_retries| NodeFallback[Fallback Node]
    
    NodeGenerate --> NodeExtractCit[7. Citation Extractor]
    NodeExtractCit --> NodeValidateFaith[8. Citation + lexical support heuristic]
    
    NodeValidateFaith --> FaithCheck{Is Faithful?}
    FaithCheck -->|YES| End([__END__])
    FaithCheck -->|NO & retry < max_retries| NodeGenerate
    FaithCheck -->|NO & retry >= max_retries| NodeFallback
    
    NodeDirect --> End
    NodeReject --> End
    NodeFallback --> End
```

---

## 4. Detailed Node Specifications

### 4.1 Node 1: `query_analyzer`
- **Purpose**: Fast classification of user intent to avoid expensive vector searches for greetings or unsupported requests.
- **Inputs**: `raw_query`, `chat_history`.
- **Output State**: `query_intent` $\in$ `["document_qa", "summarize", "compare", "chitchat", "out_of_scope"]`.
- **Logic**:
  - Regex & lightweight few-shot prompt.
  - If user inputs "Hello", `query_intent = "chitchat"`.
  - If user asks a question about uploaded files, `query_intent = "document_qa"`.

### 4.2 Node 2: `query_rewriter`
- **Purpose**: Resolves conversational coreferences (e.g., "What were *its* revenues?" $\rightarrow$ "What were *Apple's* revenues in Q3 2025?") and expands query keywords if previous retrieval attempts failed.
- **Inputs**: `raw_query`, `chat_history`, `retry_count`.
- **Output State**: `rewritten_query`, `retry_count += 1` (on loop).
- **Prompt Strategy**: Few-shot contextual reformulation incorporating previously failed search terms if `retry_count > 0`.

### 4.3 Node 3: `hybrid_retriever`
- **Purpose**: Executes dual dense vector search on FAISS and sparse keyword search on BM25, combined via Reciprocal Rank Fusion (RRF).
- **Inputs**: `rewritten_query`, `user_id`, `target_document_ids`.
- **Output State**: `retrieved_chunks` (Top 25 fused documents).

### 4.4 Node 4: `cross_encoder_reranker`
- **Purpose**: High-precision cross-attention scoring of `(rewritten_query, chunk)` pairs.
- **Inputs**: `rewritten_query`, `retrieved_chunks`.
- **Output State**: `reranked_chunks` (Top 5 chunks scoring above $0.35$ relevance threshold).

### 4.5 Node 5: `evaluate_context_sufficiency`
- **Purpose**: Computes whether the reranked chunks contain factual information capable of answering the question.
- **Inputs**: `rewritten_query`, `reranked_chunks`.
- **Output State**: `context_sufficiency_score`, `is_context_sufficient`.
- **Heuristic & Grader**:
  - If `len(reranked_chunks) == 0`: `is_context_sufficient = False`.
  - If highest cross-encoder score $< 0.45$: `is_context_sufficient = False`.
  - Otherwise: `is_context_sufficient = True`.

### 4.6 Node 6: `generate_answer`
- **Purpose**: Invokes the LLM to formulate a grounded response adhering strictly to citation directives.
- **Inputs**: `rewritten_query`, `reranked_chunks`, `chat_history`.
- **Output State**: `raw_generation`.
- **Constraint**: The LLM is forbidden from utilizing parametric memory if contradictory to the provided chunks.

### 4.7 Node 7: `extract_citations`
- **Purpose**: Programmatically parses citation tokens (e.g. `[Doc: Contract.pdf, Page: 3]`) from `raw_generation` and binds them to specific `chunk_id`s.
- **Inputs**: `raw_generation`, `reranked_chunks`.
- **Output State**: `citations` (List of structured citation dictionaries).

### 4.8 Node 8: `validate_faithfulness`
- **Purpose**: Verifies that generated claims are entailed by the context, preventing hallucinations from reaching the user.
- **Inputs**: `raw_generation`, `reranked_chunks`.
- **Output State**: `faithfulness_score`, `is_faithful`.
- **Logic**: Splits answer into proposition sentences, tests entailment against chunk text. If $\ge 70\%$ entailed, `is_faithful = True`.

### 4.9 Fallback & Terminal Nodes
- `fallback_node`: Returns an honest, transparent response: *"The uploaded documents do not contain sufficient evidence to answer your question with certainty. Please upload relevant files or refine your query."*
- `direct_response_node`: Generates friendly conversational responses for greetings without touching vector storage.
- `reject_node`: Rejects out-of-bounds or abusive prompts politely.

---

## 5. Loop Termination & Edge Guardrails

To ensure production stability and avoid infinite billing/execution loops:

```python
def route_after_context_evaluation(state: AgentState) -> str:
    if state["is_context_sufficient"]:
        return "generate_answer"
    elif state["retry_count"] < state["max_retries"]:
        return "rewrite_query"
    else:
        return "fallback_node"

def route_after_faithfulness_validation(state: AgentState) -> str:
    if state["is_faithful"]:
        return "__end__"
    elif state["retry_count"] < state["max_retries"]:
        return "generate_answer"  # Retry with reinforced temperature=0.0 & strict prompt
    else:
        return "fallback_node"
```

The maximum execution cycles for any single user query is strictly capped at $2 \times \text{max\_retries} + 1$, guaranteeing a deterministic maximum latency SLA.
