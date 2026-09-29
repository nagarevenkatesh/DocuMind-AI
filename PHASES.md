# DocuMind AI — Complete Phase-by-Phase Implementation Roadmap

This document outlines the detailed execution plan for **DocuMind AI** across 16 sequential phases (Phase 0 to Phase 15). Each phase is self-contained with clear technical deliverables, dependencies, validation criteria, and interview talking points.

---

## Phase 0 — Architecture & System Planning
- **Objective**: Establish the complete technical design, system boundaries, threat model, API contracts, mathematical evaluation framework, and folder hierarchy.
- **Key Features**:
  - System architecture and data flow diagrams (Mermaid).
  - RAG pipeline mathematical formulation (RRF, Cosine via $L_2$ Inner Product, BM25).
  - LangGraph typed state schema and cyclic workflow state machine.
  - PostgreSQL relational schema and FAISS vector ID synchronization.
  - OpenAPI 3.0 REST API specification.
  - Security, MIME sniffing, and tenant isolation designs.
- **Dependencies**: None.
- **Expected Output**:
  - `docs/architecture.md`
  - `docs/rag-pipeline.md`
  - `docs/langgraph-workflow.md`
  - `docs/database-design.md`
  - `docs/api-design.md`
  - `docs/security.md`
  - `docs/development-roadmap.md`
  - `PHASES.md`
- **Testing & Validation**: Peer review of architecture specifications against CS placement criteria.
- **Interview Focus**: System decomposition, trade-offs between linear vs cyclic RAG, data consistency between vector and relational stores.

---

## Phase 1 — FastAPI Backend Foundation
- **Objective**: Bootstrap the core FastAPI backend with asynchronous request lifecycle, structured configuration, exception handlers, and health endpoints.
- **Key Features**:
  - Pydantic v2 `Settings` management loading from `.env`.
  - Global CORS middleware, custom exception handlers, and uniform JSON response envelopes.
  - Logging infrastructure with timestamping and request ID tracking.
  - Health probe endpoint (`GET /api/v1/health`).
- **Dependencies**: Python 3.10+, `fastapi`, `uvicorn`, `pydantic-settings`.
- **Expected Output**:
  - `backend/app/main.py`
  - `backend/app/core/config.py`
  - `backend/app/core/logging.py`
  - `backend/app/core/exceptions.py`
  - `backend/app/api/v1/health.py`
  - `backend/requirements.txt`
  - `.env.example`
- **Testing & Validation**: Pytest test suite testing root startup, health endpoint `200 OK`, and error handling middleware.
- **Interview Focus**: Async event loops in Python, dependency injection patterns in FastAPI, 12-factor application design.

---

## Phase 2 — Multi-Format Document Ingestion Engine
- **Objective**: Build robust, format-specific document extractors preserving page numbers, section headers, and tabular data.
- **Key Features**:
  - File upload endpoint with MIME type validation (magic bytes) and 20MB file size limit.
  - Format-specific parsers:
    - PDF parser using `PyMuPDF` (`fitz`) with page-level tracking.
    - DOCX parser using `python-docx` with paragraph/heading hierarchy.
    - TXT / Markdown reader with UTF-8 normalization.
    - CSV parser using `pandas` serializing rows to key-value passages.
  - Text cleaner: whitespace normalization, unicode NFKC normalization, hyphenation joining.
  - Metadata-aware recursive character chunker (500 char chunk size, 100 char overlap).
- **Dependencies**: `pymupdf`, `python-docx`, `pandas`, `python-magic-bin` (Windows), `langchain-text-splitters`.
- **Expected Output**:
  - `backend/app/services/extractors/base.py`
  - `backend/app/services/extractors/pdf_extractor.py`
  - `backend/app/services/extractors/docx_extractor.py`
  - `backend/app/services/extractors/txt_extractor.py`
  - `backend/app/services/extractors/csv_extractor.py`
  - `backend/app/services/chunking/metadata_chunker.py`
  - `backend/app/services/cleaning/text_cleaner.py`
  - `backend/tests/test_extractors.py`
- **Testing & Validation**: Unit tests verifying accurate text and page extraction across sample PDF, DOCX, TXT, MD, and CSV test fixtures.
- **Interview Focus**: Handling messy real-world document formats, boundary preservation in chunking, parsing performance.

---

## Phase 3 — Hugging Face Embeddings & FAISS Vector Store
- **Objective**: Implement local, open-source embedding generation and in-memory FAISS indexing with disk persistence.
- **Key Features**:
  - Hugging Face `BAAI/bge-small-en-v1.5` embeddings loader with GPU/CPU auto-detection.
  - $L_2$ unit vector normalization ensuring Inner Product (`IndexFlatIP`) equals exact Cosine Similarity.
  - FAISS index manager: add vectors, remove vectors by ID, search top-K with score calibration, save/load `.index` binaries.
  - Integer vector ID to chunk UUID mapping registry.
- **Dependencies**: `sentence-transformers`, `faiss-cpu` (or `faiss-gpu`), `torch`, `numpy`.
- **Expected Output**:
  - `backend/app/rag/embeddings/hf_embedder.py`
  - `backend/app/rag/vectorstore/faiss_store.py`
  - `backend/app/rag/vectorstore/id_registry.py`
  - `backend/tests/test_vectorstore.py`
- **Testing & Validation**: Test mathematical equivalence of $L_2$ normalized inner product with cosine similarity; test vector index persistence and load integrity.
- **Interview Focus**: Dense vector representations, embedding dimensionality trade-offs, FAISS index structures (`IndexFlatIP` vs `IndexHNSWFlat`), local vs cloud embeddings.

---

## Phase 4 — Baseline RAG Pipeline & Prompt Engineering
- **Objective**: Connect retrieval to an LLM generator with strict citation directives and zero-hallucination guardrails.
- **Key Features**:
  - Configurable LLM provider wrapper (Ollama/Local HF, OpenAI, Anthropic, or Groq).
  - Context assembly engine formatting retrieved chunks with `[Doc: filename, Page: X, Chunk: Y]` headers.
  - Strict system prompt template enforcing attribution and explicit refusal when evidence is absent.
  - In-text citation regex parser extracting cited sources and mapping back to chunk metadata.
- **Dependencies**: `langchain-core`, `langchain-openai` / `langchain-community`.
- **Expected Output**:
  - `backend/app/rag/prompts/qa_prompts.py`
  - `backend/app/rag/generators/llm_provider.py`
  - `backend/app/rag/pipeline/baseline_rag.py`
  - `backend/app/rag/citations/parser.py`
  - `backend/tests/test_baseline_rag.py`
- **Testing & Validation**: Verify that responses accurately cite provided context passages and refuse to answer when unanswerable questions are submitted.
- **Interview Focus**: Prompt engineering techniques, citation attribution mechanisms, temperature control, hallucination reduction strategies.

---

## Phase 5 — Hybrid Retrieval & Cross-Encoder Reranking
- **Objective**: Implement high-recall hybrid search combining dense FAISS vector search, sparse BM25 keyword matching, Reciprocal Rank Fusion (RRF), and Cross-Encoder reranking.
- **Key Features**:
  - In-memory BM25 index built over the chunk corpus using `rank-bm25`.
  - Reciprocal Rank Fusion (RRF) algorithm merging top-25 dense and top-25 sparse candidates.
  - Cross-Encoder reranking using `cross-encoder/ms-marco-MiniLM-L-6-v2` scoring query-chunk pairs.
  - Dynamic score thresholding filtering out chunks below relevance score $p < 0.35$.
- **Dependencies**: `rank-bm25`, `sentence-transformers`.
- **Expected Output**:
  - `backend/app/rag/retrieval/bm25_retriever.py`
  - `backend/app/rag/retrieval/rrf_fusion.py`
  - `backend/app/rag/reranking/cross_encoder.py`
  - `backend/app/rag/retrieval/hybrid_retriever.py`
  - `backend/tests/test_hybrid_retriever.py`
- **Testing & Validation**: Benchmark query tests proving hybrid retrieval captures exact keyword matches (e.g. acronyms/IDs) that dense-only search misses.
- **Interview Focus**: Bi-encoder vs Cross-encoder architecture differences, computational complexity, why RRF beats linear weighted score fusion.

---

## Phase 6 — LangGraph Agentic RAG Workflow
- **Objective**: Replace linear RAG with a stateful, cyclic LangGraph agent featuring query analysis, dynamic query reformulation, context sufficiency grading, and self-correction loops.
- **Key Features**:
  - Typed `AgentState` managing queries, history, candidates, citations, and retry counters.
  - Graph Nodes:
    1. `Query Analyzer` (intent classification)
    2. `Query Rewriter` (coreference resolution and expansion)
    3. `Retriever` (hybrid search invocation)
    4. `Reranker` (cross-encoder scoring)
    5. `Context Evaluator` (sufficiency check)
    6. `Answer Generator` (grounded LLM synthesis)
    7. `Citation Extractor` (offset validation)
    8. `Faithfulness Validator` (claim entailment check)
    9. `Fallback Node` (transparent degradation)
  - Deterministic conditional routing preventing infinite loops (`retry_count < max_retries`).
- **Dependencies**: `langgraph`, `langchain-core`.
- **Expected Output**:
  - `backend/app/graph/state.py`
  - `backend/app/graph/nodes/analyzer.py`
  - `backend/app/graph/nodes/rewriter.py`
  - `backend/app/graph/nodes/retriever_node.py`
  - `backend/app/graph/nodes/evaluator.py`
  - `backend/app/graph/nodes/generator_node.py`
  - `backend/app/graph/nodes/validator.py`
  - `backend/app/graph/workflow.py`
  - `backend/tests/test_langgraph_workflow.py`
- **Testing & Validation**: Unit tests simulating low-relevance retrieval to prove the graph loops back to the rewriter and terminates gracefully when retries are exhausted.
- **Interview Focus**: Stateful agentic workflows vs linear chains, cyclic execution graphs, self-correction mechanisms in LLM pipelines.

---

## Phase 7 — Conversational Memory & Multi-Turn Context
- **Objective**: Implement multi-turn conversational memory supporting coreference resolution across follow-up queries.
- **Key Features**:
  - Sliding-window message history buffer with token budgeting.
  - Coreference resolver in Query Rewriter (e.g., converting "What was their profit?" into "What was Microsoft's profit in 2024?").
  - Conversation persistence schemas.
- **Dependencies**: `langchain-core`.
- **Expected Output**:
  - `backend/app/services/memory/conversation_buffer.py`
  - `backend/app/services/memory/coreference.py`
  - `backend/tests/test_conversational_memory.py`
- **Testing & Validation**: Verify multi-turn Q&A sequences where follow-up questions accurately retain entities from earlier turns.
- **Interview Focus**: Context window management, chat history token truncation, coreference resolution algorithms.

---

## Phase 8 — Advanced Intelligence: Summarization & Multi-Doc Comparison
- **Objective**: Implement hierarchical Map-Reduce document summarization and structured multi-document comparative analysis.
- **Key Features**:
  - Hierarchical Map-Reduce / Refine summarizer processing documents exceeding context window limits.
  - Multi-document matrix comparator extracting comparative points (e.g., comparing financial metrics across multiple annual reports).
  - Key takeaway bullet-point generator.
- **Dependencies**: `langchain-core`.
- **Expected Output**:
  - `backend/app/services/intelligence/summarizer.py`
  - `backend/app/services/intelligence/comparator.py`
  - `backend/app/api/v1/intelligence.py`
  - `backend/tests/test_doc_intelligence.py`
- **Testing & Validation**: Test summarization on a 30-page PDF and matrix comparison on two contrasting policy documents.
- **Interview Focus**: Map-Reduce vs Refine summarization patterns, chunk aggregation trade-offs, structured JSON output extraction.

---

## Phase 9 — PostgreSQL Relational Persistence & JWT Authentication
- **Objective**: Integrate PostgreSQL with SQLAlchemy async ORM, Alembic migrations, password hashing, and user document ownership.
- **Key Features**:
  - PostgreSQL schema (`users`, `documents`, `document_chunks`, `conversations`, `messages`, `query_logs`).
  - Passlib `bcrypt` password hashing and python-jose JWT token issuing (`POST /api/v1/auth/login`, `POST /api/v1/auth/register`).
  - Multi-tenant isolation: user-scoped SQL queries and FAISS IDSelector filtering.
  - Alembic database migration scripts.
- **Dependencies**: `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `passlib[bcrypt]`, `python-jose`.
- **Expected Output**:
  - `backend/app/models/user.py`
  - `backend/app/models/document.py`
  - `backend/app/models/chunk.py`
  - `backend/app/models/conversation.py`
  - `backend/app/models/message.py`
  - `backend/app/models/query_log.py`
  - `backend/app/db/session.py`
  - `backend/app/api/v1/auth.py`
  - `backend/app/api/v1/documents.py`
  - `backend/app/api/v1/conversations.py`
  - `alembic/`
  - `backend/tests/test_auth_and_db.py`
- **Testing & Validation**: Automated tests checking user registration, login, token refresh, cascading document deletion, and multi-tenant access barriers.
- **Interview Focus**: Relational modeling for RAG, ACID transactions, JWT authentication lifecycle, defending multi-tenant data boundaries.

---

## Phase 10 — React 18 + Tailwind CSS Frontend Application
- **Objective**: Build a responsive Single Page Application (SPA) with dark mode, interactive citation badge popovers, chat threads, and document manager.
- **Key Features**:
  - Document Upload Zone with drag-and-drop, progress indicators, and chunk inspector modal.
  - Conversational Chat Interface with Markdown rendering, syntax highlighting, and clickable citation cards.
  - Interactive Citation Viewer: clicking a citation badge opens the source document viewer highlighted on the exact page.
  - Multi-Document Comparison Matrix visualizer.
  - Clean state management using React hooks / Zustand.
- **Dependencies**: `react`, `react-dom`, `vite`, `tailwindcss`, `lucide-react`, `react-markdown`, `axios`.
- **Expected Output**:
  - `frontend/src/App.jsx`
  - `frontend/src/components/Navbar.jsx`
  - `frontend/src/components/DocumentUpload.jsx`
  - `frontend/src/components/ChatInterface.jsx`
  - `frontend/src/components/CitationPopover.jsx`
  - `frontend/src/components/DocumentComparator.jsx`
  - `frontend/src/services/api.js`
  - `frontend/package.json`
  - `frontend/tailwind.config.js`
- **Testing & Validation**: Component rendering and user interaction testing using Vitest / React Testing Library.
- **Interview Focus**: Modern frontend state management, optimistic UI updates, streaming token rendering, responsive UI design.

---

## Phase 11 — RAG Evaluation & Groundedness Benchmarking
- **Objective**: Implement an honest, automated RAG evaluation framework measuring real mathematical metrics on real datasets.
- **Key Features**:
  - Retrieval Evaluator: Precision@K, Recall@K, Mean Reciprocal Rank (MRR).
  - Generation Evaluator: Faithfulness / Groundedness score (claim-level NLI entailment), Answer Relevance, Context Relevance.
  - Automated benchmark runner running against a curated ground-truth Q&A dataset.
  - Persistence of benchmark runs to `evaluation_results` table in PostgreSQL.
- **Dependencies**: `scikit-learn`, `numpy`, `pandas`, `nltk`.
- **Expected Output**:
  - `backend/app/evaluation/retrieval_metrics.py`
  - `backend/app/evaluation/generation_metrics.py`
  - `backend/app/evaluation/benchmark_runner.py`
  - `data/evaluation/ground_truth_dataset.json`
  - `backend/tests/test_evaluation_pipeline.py`
- **Testing & Validation**: Run full benchmark harness and assert that all metrics are derived from mathematical formulas without mock or fake values.
- **Interview Focus**: Evaluating RAG systems in production, offline vs online evaluation, NLI-based faithfulness measurement, MRR calculations.

---

## Phase 12 — Redis Caching & Performance Optimization
- **Objective**: Accelerate latency by caching frequent query embeddings, intermediate search results, and rate limiting API abuse.
- **Key Features**:
  - Redis cache decorator for query embedding caching (reducing duplicate embedding computation to <1ms).
  - Rate limiting middleware using Redis token bucket / sliding window (SlowAPI).
  - JWT token revocation blacklist in Redis.
  - Async task queue for background document ingestion.
- **Dependencies**: `redis`, `slowapi`.
- **Expected Output**:
  - `backend/app/core/redis.py`
  - `backend/app/core/rate_limiter.py`
  - `backend/app/services/cache_service.py`
  - `backend/tests/test_caching.py`
- **Testing & Validation**: Benchmark response time on cached vs uncached queries demonstrating >80% latency reduction on repeat queries.
- **Interview Focus**: Caching strategies in GenAI applications, cache invalidation, sliding window rate limiting.

---

## Phase 13 — Production Hardening & Observability [COMPLETED]
- **Objective**: Implement comprehensive application observability, request tracing, latency profiling, standardized error handling, database/Redis health probes, and production configuration hardening.
- **Key Features**:
  - Request correlation tracing via `X-Request-ID` middleware and async `ContextVar`.
  - Wall-clock request latency profiling via `X-Response-Time` header.
  - Standardized JSON error response envelopes with `request_id` and zero internal traceback leaks.
  - Kubernetes-style `/api/v1/health/live` and `/api/v1/health/ready` probe endpoints.
  - Database (`SELECT 1`), Redis (`ping`), FAISS vector store, and BM25 keyword index health monitoring.
  - Automated regex-based credential and secret masking in structured log streams.
  - Production-ready settings, timeout configurations, and sanitized `.env.example`.
- **Dependencies**: `fastapi`, `starlette`, `sqlalchemy`, `redis`, `pytest`, `pytest-asyncio`, `httpx`.
- **Expected Output**:
  - `backend/app/core/logging.py`
  - `backend/app/core/middleware.py`
  - `backend/app/core/exceptions.py`
  - `backend/app/core/database.py`
  - `backend/app/api/v1/health.py`
  - `docs/observability.md`
  - `docs/production-readiness.md`
  - `docs/troubleshooting.md`
  - `backend/tests/observability/`
- **Testing & Validation**: 100% passing test suite across request tracing, standardized error handling, health probes, and log sanitization.
- **Interview Focus**: Production observability patterns, correlation ID propagation across async coroutines, fail-open resilience, Kubernetes health probes.

---

## Phase 14 — Deployment & Containerization [COMPLETED]
- **Objective**: Package the entire system into multi-stage, production-ready Docker containers orchestrated with Docker Compose.
- **Key Features**:
  - Multi-stage `frontend/Dockerfile` building static React assets and serving via Nginx Alpine with SPA routing and `/api/` reverse proxy.
  - Hardened `backend/Dockerfile` with Python 3.11-slim, non-root user, persistent FAISS storage mount, and liveness healthcheck.
  - `docker-compose.yml` orchestrating FastAPI, React, PostgreSQL 16 Alpine, and Redis 7 Alpine on an internal bridge network (`documind_network`).
  - Persistent named volumes (`postgres_data`, `redis_data`, `backend_faiss_data`) for state preservation across container lifecycles.
  - Comprehensive deployment guide ([docs/deployment.md](docs/deployment.md)) with single-command startup, log streaming, and persistence runbooks.
- **Dependencies**: `docker`, `docker-compose`.
- **Expected Output**:
  - `backend/Dockerfile`
  - `backend/.dockerignore`
  - `frontend/Dockerfile`
  - `frontend/nginx.conf`
  - `frontend/.dockerignore`
  - `docker-compose.yml`
  - `.dockerignore`
  - `docs/deployment.md`
- **Testing & Validation**: Verified Compose syntax via `docker compose config`, tested production frontend build via `npm run build`, verified 195/195 backend test suite passes.
- **Interview Focus**: Multi-stage Docker builds, Nginx reverse proxy routing, persistent named volume lifecycle, container healthcheck probe coordination.

---

## Phase 15 — Final QA, Security & Optimization [COMPLETED]
- **Objective**: Execute comprehensive engineering validation, security hardening, user authorization/isolation verification, file security review, prompt injection defense, and full regression testing across the entire platform.
- **Key Features**:
  - Complete backend & frontend API alignment: Auth router (`/auth/register`, `/auth/login`, `/auth/me`), Document Summarization (`/documents/{id}/summarize`), and Cross-Document Comparison (`/documents/compare`).
  - Cryptographic security: PBKDF2-HMAC-SHA256 password hashing with unique salts, JWT token lifecycle with PyJWT, zero plaintext passwords.
  - Defense-in-depth prompt injection protections: strict `--- BEGIN/END DOCUMENT CONTEXT ---` isolation boundaries and anti-instruction system directives.
  - File security & safety: path traversal sanitization, strict extension & MIME checks, size clamping, empty file rejections.
  - 100% clean test suite: 212 passing unit, integration, and security tests (zero regressions).
  - Frontend production build verification (Vite build in 2.30s).
- **Dependencies**: All previous phases.
- **Expected Output**:
  - `backend/app/api/v1/auth.py`
  - `backend/app/core/security.py`
  - `backend/app/schemas/auth.py`
  - `backend/app/schemas/intelligence.py`
  - `backend/app/services/auth_service.py`
  - `backend/app/services/intelligence_service.py`
  - `backend/tests/security/`
  - `docs/security.md`
- **Testing & Validation**: 212/212 tests passing across auth, document ingestion, FAISS vector search, BM25 retrieval, LangGraph agentic RAG, conversational memory, Redis caching, observability, and security suites.
- **Interview Focus**: Defense-in-depth security, prompt injection threat boundaries, cryptographic token verification, full-stack RAG verification.

---

## Phase 16 — Final Documentation, GitHub & Interview Readiness [COMPLETED]
- **Objective**: Create comprehensive, 100% truthful project documentation, GitHub assets, live demo scripts, technical interview question banks, engineering design trade-off analyses, and ATS-optimized resume bullet points based directly on the actual implementation.
- **Key Features**:
  - Truthful, verified root `README.md` with architecture diagrams, quickstart guides (Docker & local), and complete feature breakdowns.
  - Full documentation library across architecture (`docs/final-architecture.md`), data storage (`docs/data-storage.md`), API reference (`docs/api-reference.md`), live demo flow (`docs/demo-guide.md`), interview pitch (`docs/interview-guide.md`), interview question bank (`docs/interview-questions.md`), design decisions (`docs/design-decisions.md`), and resume descriptions (`docs/resume-description.md`).
  - Zero fabricated benchmarks, zero unsupported claims, and complete alignment between code, schemas, APIs, and documentation.
- **Dependencies**: Phases 0–15.
- **Expected Output**:
  - `README.md`
  - `docs/final-architecture.md`
  - `docs/data-storage.md`
  - `docs/api-reference.md`
  - `docs/demo-guide.md`
  - `docs/interview-guide.md`
  - `docs/interview-questions.md`
  - `docs/design-decisions.md`
  - `docs/resume-description.md`
  - `PHASES.md`
- **Testing & Validation**: Verified all 212 backend unit, integration, and security tests pass, verified frontend builds cleanly with Vite, validated Docker Compose config.
- **Interview Focus**: Defending full-stack architecture trade-offs, explaining hybrid search and LangGraph state machines, demonstrating engineering mastery with zero hand-waving.

