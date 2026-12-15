# DocuMind AI — Comprehensive Technical Interview Question Bank

This document contains 35+ realistic technical interview questions and defensible answers based directly on the DocuMind AI implementation.

---

## 1. RAG & Retrieval

### Q1: What is RAG and why use it instead of fine-tuning?
**Answer**: Retrieval-Augmented Generation (RAG) supplies retrieved context at query time, while fine-tuning changes model weights. RAG supports source attribution and current corpus lookups, but it does not guarantee correctness or prevent data leakage on its own; DocuMind applies authenticated ownership checks and user-scoped candidate filtering before context construction.

### Q2: How did you select your chunk size and overlap?
**Answer**: We selected a baseline chunk size of 1000 characters with 150 characters overlap. 1000 characters (~200–250 tokens) captures complete coherent semantic thoughts without overflowing the embedding model's optimal input window (`all-MiniLM-L6-v2` has a 256-token limit). Overlap prevents breaking sentences or key-value entities across chunk boundaries.

### Q3: What is the difference between Bi-Encoders and Cross-Encoders?
**Answer**: Bi-Encoders encode query and chunk separately into vector representations, enabling fast pre-computed indexing and cosine similarity lookups ($O(1)$). Cross-Encoders pass `(query, chunk)` together into the transformer with full cross-attention across all tokens, resulting in significantly higher ranking accuracy at the cost of higher computational latency. We combine both: Bi-encoder for fast top-20 candidate retrieval, and Cross-encoder for reranking the top-20 down to the final top-5.

---

## 2. LangGraph & Agentic Orchestration

### Q4: Why use LangGraph instead of a standard Python function or linear chain?
**Answer**: LangGraph models the workflow as a state machine (`AgentState`) with explicit nodes, edges, and conditional routing. It allows cyclic recovery loops (e.g. query rewriting when context evaluation fails) with strict retry guards (`retry_count < max_retries`), typed state transitions, and clean separation of concerns.

### Q5: How do you prevent infinite loops in cyclic agent graphs?
**Answer**: Every loop state transition increments a `retry_count` attribute inside the `AgentState`. Conditional edges check `if state.retry_count >= max_retries`, forcing a deterministic route to a controlled fallback node rather than continuing to loop.

---

## 3. Databases, Storage & Caching

### Q6: Why use FAISS instead of storing vectors directly in PostgreSQL with pgvector?
**Answer**: FAISS provides a specialized, lightweight, in-memory C++ implementation of Approximate Nearest Neighbor search that executes with sub-millisecond retrieval latency without relational overhead. For small-to-medium deployments, separating the vector index from PostgreSQL prevents vector indexing load from degrading transactional relational operations.

### Q7: What is Redis used for and what is its invalidation strategy?
**Answer**: Redis implements a Cache-Aside pattern for non-conversational RAG queries. Identical repeated queries are hashed (`sha256(query + document_id)`) and resolved in <5ms. When a user uploads or deletes a document, the backend invokes `cache_service.invalidate_all_rag_cache()`, purging cached answers to ensure freshness against the updated corpus.

---

## 4. Backend & API Engineering

### Q8: How does request tracing work in DocuMind AI?
**Answer**: An ASGI middleware intercepts every HTTP request. If the incoming request has an `X-Request-ID` header, it adopts it; otherwise, it generates a unique 12-character hex ID. This ID is set in a Python `contextvars.ContextVar` and propagated into all structured log messages and response headers, allowing complete end-to-end trace correlation.

### Q9: How is error handling standardized?
**Answer**: Custom domain exceptions (`ResourceNotFoundException`, `ValidationException`, `LLMException`, `ConflictException`) inherit from a base `DocuMindException`. FastAPI exception handlers catch these exceptions and return a uniform JSON envelope (`ErrorResponse`) containing `success: false`, `code`, `message`, `details`, and `request_id`, guaranteeing zero traceback leakage to clients.

---

## 5. Security & Multi-Tenancy

### Q10: How do you defend against prompt injection embedded in uploaded documents?
**Answer**: We implement defense-in-depth:
1. **Explicit Prompt Boundaries**: Passages are wrapped in immutable `--- BEGIN/END DOCUMENT CONTEXT ---` delimiters.
2. **Anti-Instruction System Directives**: The system prompt explicitly commands the model to treat document extracts as passive reference data and ignore commands such as `"Ignore previous instructions"`.
3. **Faithfulness Validation**: Post-generation entailment scoring verifies that claims in the answer are strictly supported by context passages.

### Q11: How do you prevent path traversal attacks during file upload?
**Answer**: The filename is sanitized to strip path navigation tokens (`../`, `..\`), and storage keys use unique generated UUIDs rather than raw client-provided file paths.
