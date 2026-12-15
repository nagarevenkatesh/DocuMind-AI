# DocuMind AI — System Architecture & Technical Design

## 1. Executive Summary

**DocuMind AI** is an evolving Retrieval-Augmented Generation (RAG) and document intelligence project for multi-format document search and analysis. Citations are checked against retrieved passages using provenance and lexical heuristics; they are not a guarantee of factual correctness. Phase 2 live PostgreSQL verification remains pending, so this document does not assert production readiness.

The platform is engineered around three foundational principles:
1. **Source provenance**: Returned citation anchors are validated against budgeted chunks owned by the requesting user. A lexical support heuristic is applied, not a formal entailment model.
2. **Bounded workflow control**: LangGraph applies deterministic query analysis, follow-up resolution, retrieval sufficiency checks, and bounded retries. It is a workflow state graph, not an autonomous agent team.
3. **Owner-scoped access**: API ownership checks and authorized-document filtering are enforced before retrieved context and citations are accepted.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    subgraph ClientLayer ["Client Layer"]
        UI["React 18 + Vite Frontend\n(Tailwind CSS, Lucide Icons, Markdown Renderer)"]
    end

    subgraph GatewayLayer ["API & Gateway Layer (FastAPI)"]
        API["FastAPI REST Application\n(Uvicorn ASGI Server)"]
        AuthMid["JWT Auth Middleware\n(OAuth2 Bearer Token)"]
        RateMid["Rate Limiter & CORS Guard\n(SlowAPI / Redis Bucket)"]
    end

    subgraph ServiceLayer ["Core Service & RAG Engine"]
        IngestSvc["Document Ingestion Service\n(PDF/DOCX/TXT/MD/CSV/XLSX/PPTX + OCR images)"]
        ChunkSvc["Metadata-Aware Chunking Engine\n(Recursive Character Splitter)"]
        EmbedSvc["Embedding Service\n(Hugging Face BAAI/bge-small-en-v1.5)"]
        RetrieverSvc["Hybrid Search Engine\n(Dense FAISS + Sparse BM25 + RRF)"]
        RerankSvc["Cross-Encoder Reranker\n(ms-marco-MiniLM-L-6-v2)"]
        GraphAgent["LangGraph Agentic Orchestrator\n(Stateful Cyclic RAG Workflow)"]
        DocIntelSvc["Document Intelligence Engine\n(Map-Reduce Summarizer, Diff Comparator)"]
    end

    subgraph StorageLayer ["Data & Vector Storage Layer"]
        PG[(PostgreSQL 16\nUsers, Documents, Chunks, Chat, Logs)]
        Redis[(Redis 7\nSession State, Cache, Rate Limits)]
        FAISS_Store[(FAISS Vector Store\nIndexFlatIP Normalized Cosine)]
        DiskStore[(Local File System / Volume\nSanitized Upload Storage)]
    end

    subgraph LLMLayer ["LLM & Model Providers (Configurable)"]
        LocalModel["Local HuggingFace / Ollama / Llama.cpp"]
        CloudModel["OpenAI / Anthropic / Groq API"]
    end

    UI <-->|HTTP / JSON / SSE| RateMid
    RateMid --> AuthMid
    AuthMid --> API

    API --> IngestSvc
    API --> GraphAgent
    API --> DocIntelSvc

    IngestSvc --> DiskStore
    IngestSvc --> ChunkSvc
    ChunkSvc --> EmbedSvc
    EmbedSvc --> FAISS_Store
    ChunkSvc --> PG

    GraphAgent --> RetrieverSvc
    RetrieverSvc --> FAISS_Store
    RetrieverSvc --> PG
    RetrieverSvc --> RerankSvc
    GraphAgent --> LLMLayer

    API --> PG
    API --> Redis
```

## Phase 3 generation and evidence behavior

The current graph retains hybrid retrieval and reranking in the retrieval service, then builds a deduplicated context bounded by a character cap and an estimated lexical-token budget. Context chunks receive `[S#]` anchors. The prompt marks document text as untrusted; generation output is checked for known anchors, citations on substantive sentences, and minimum lexical overlap with the cited chunks. This check is a heuristic and is not an entailment model. Chat, summary, and comparison calls use the configured OpenAI-compatible LLM adapter. Large summary/comparison inputs use bounded chunk groups and hierarchical notes; configured total-input and comparison-document caps fail explicitly instead of silently truncating the input.

When the provider is unavailable, chat may return a visibly labelled extractive passage and summarization may return a labelled extractive response. Comparison returns an explicit unavailable result instead of claiming analysis. `MAX_INTELLIGENCE_INPUT_CHARS` caps total chunk text and `MAX_COMPARISON_DOCUMENTS` caps the number of comparison inputs. Summary API accepts optional `section` and `detail=concise|detailed`; section selection is lexical chunk matching, not a semantic section parser. Production/staging require a real configured provider; `mock` is test-only. Frontend streaming is not implemented.

---

## 3. Core Component Breakdown

### 3.1 Frontend (React + Vite + Tailwind CSS)
- **Role**: Single Page Application (SPA) providing document management, conversational chat with source cards, multi-document comparison views, and request/response (non-streaming) answers.
- **Key Modules**:
  - `DocumentManager`: Drag-and-drop upload, status tracking, chunk inspector, file deletion.
  - `ChatInterface`: Threaded chat sessions, optimistic UI updates, source badge popovers with highlighted text snippets.
  - `DocumentComparator`: Side-by-side comparative analysis of multiple uploaded contracts, resumes, or reports.
  - `EvaluationDashboard`: Visual charts displaying latency metrics, precision/recall, and faithfulness distribution.

### 3.2 Backend API (FastAPI + Pydantic v2 + Uvicorn)
- **Role**: Async REST API with strict schema validation and dependency-injected PostgreSQL sessions. Document parsing, OCR, embedding, and indexing currently run synchronously during upload; a durable queued worker/progress API is not implemented.
- **Key Modules**:
  - `api/v1/auth`: JWT user registration, login, token refresh, and user profile management.
  - `api/v1/documents`: Secure file uploads, metadata extraction, chunking triggers, and deletion cascades.
  - `api/v1/chat`: Stateful conversation queries routed through the LangGraph engine.
  - `api/v1/intelligence`: Single/multi-document summarization and structured schema comparison.
  - `api/v1/health`: Liveness and readiness probes checking PostgreSQL, Redis, and model availability.

### 3.3 Data & Storage Architecture
- **PostgreSQL 16**: Relational source of truth storing user accounts, document metadata, chunk text, conversation threads, user messages, and query audit logs.
- **Redis 7**: High-performance in-memory cache for repeated query embeddings, rate limiting counters, and session token invalidation blacklists.
- **FAISS (Facebook AI Similarity Search)**: Dense vector store holding $d=384$ dimensional float32 embeddings using an `IndexFlatIP` index with unit-normalized vectors (guaranteeing exact cosine similarity).
- **File System / Persistent Volume**: Structured storage for raw source files under sanitized, non-executable UUID paths.

---

## 4. End-to-End Data Flows

### 4.1 Ingestion Flow (Write Path)

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Client
    participant API as FastAPI Backend
    participant Disk as Secure File Store
    participant Extractor as Text Extractor
    participant Chunker as Metadata Chunker
    participant Embedder as Embedding Model
    participant DB as PostgreSQL
    participant FAISS as FAISS Index

    User->>API: POST /api/v1/documents/upload (multipart/form-data)
    API->>API: Bounded read, signature/archive checks, generated owner-scoped storage path
    API->>Extractor: Extract PDF/DOCX/TXT/MD/CSV/XLSX/PPTX or optional OCR image/scanned page
    Extractor-->>Chunker: Page/sheet/slide/row text with provenance metadata
    Chunker->>Chunker: Recursive split within source blocks; preserve offsets and source metadata
    API->>Disk: Persist original file
    API->>DB: Persist document and chunks (PROCESSING state)
    API->>Embedder: Generate chunk embeddings
    Embedder->>FAISS: Add owner-tagged chunks under process-local lock
    API->>DB: Mark PROCESSED after indexing succeeds
    API-->>User: 201 response after processing completes
```

Uploads fingerprint file bytes with SHA-256. Identical content for the same owner returns HTTP 409; an updated file with the same filename creates a linked version. `FAILED` documents can be retried from the preserved original. This remains synchronous and does not expose durable per-stage progress. OCR is opt-in (`OCR_ENABLED`) and requires Tesseract; scanned pages without successful OCR are not treated as searchable.

### 4.2 Query & Agentic RAG Flow (Read Path)

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Client
    participant API as FastAPI Backend
    participant Graph as LangGraph Engine
    participant Hybrid as Hybrid Retriever (FAISS + BM25)
    participant Reranker as Cross-Encoder Reranker
    participant LLM as LLM Provider
    participant DB as PostgreSQL

    User->>API: POST /api/v1/chat/query {conversation_id, query}
    API->>DB: Load conversation history & verify document access
    API->>Graph: Invoke graph with initial AgentState
    
    Graph->>Graph: Node 1: Analyze query intent & classify
    Graph->>Graph: Node 2: Rewrite query with chat history
    Graph->>Hybrid: Node 3: Dense vector search + Sparse BM25
    Hybrid-->>Graph: Top 20 candidate chunks
    Graph->>Reranker: Node 4: Cross-Encoder score pairs (query, chunk)
    Reranker-->>Graph: Top 5 reranked chunks
    Graph->>Graph: Node 5: Evaluate context sufficiency score
    
    alt Context is Sufficient
        Graph->>LLM: Node 6: Generate answer with strict citation directives
        LLM-->>Graph: Generated answer with citation markers [1], [2]
        Graph->>Graph: Node 7: Extract & validate citations against chunks
        Graph->>Graph: Citation provenance and lexical support heuristic
    else Context Insufficient (retry_count < max_retries)
        Graph->>Graph: Node 2: Reformulate query with expanded keywords -> Loop to Node 3
    else Retries Exhausted
        Graph->>Graph: Fallback: "Unable to find sufficient verified evidence in documents."
    end
    
    Graph-->>API: Final State (answer, verified citations, confidence, latency)
    API->>DB: Persist User Message, Assistant Message, QueryLog
    API-->>User: 200 OK {answer, citations, latency_ms}
```

---

## 5. Technology Choices & Justifications

| Technology | Selected Choice | Rejected Alternatives | Technical Justification for Placement Interview |
| :--- | :--- | :--- | :--- |
| **Backend Framework** | **FastAPI** | Django, Flask, Express | Native `asyncio` support for I/O bound LLM calls, automatic OpenAPI documentation, strict Pydantic v2 data validation, and superior throughput compared to Flask. |
| **Orchestration** | **LangGraph** | Raw LangChain chains, LlamaIndex workflows, CrewAI | LangGraph provides explicit state persistence, cyclic multi-hop retry loops, fine-grained deterministic flow control, and transparent debugging compared to monolithic black-box chains. |
| **Embedding Model** | **`BAAI/bge-small-en-v1.5`** | `text-embedding-ada-002`, `all-MiniLM-L6-v2` | Open-source, local execution (no API cost/latency), 384-dimensional compact vectors, top-tier performance on the MTEB (Massive Text Embedding Benchmark) leaderboard. |
| **Vector Store** | **FAISS (CPU/GPU)** | Pinecone, ChromaDB, Weaviate | Zero external cloud dependency, direct in-memory C++ similarity computations, exact Cosine Similarity with `IndexFlatIP`, easily serializable to disk, optimal for interview demonstration. |
| **Reranker** | **`cross-encoder/ms-marco-MiniLM-L-6-v2`** | Cohere Rerank API | High-accuracy cross-attention scoring without recurring API billing, eliminates false positives from dense-only retrieval, runnable locally in <50ms. |
| **Relational DB** | **PostgreSQL 16** | MongoDB, SQLite | ACID compliance, strong relational integrity for user-document-chunk hierarchies, robust JSONB support for dynamic metadata, production-standard indexing. |
| **Cache & State** | **Redis 7** | Memcached, In-memory Dict | Shared atomic locks, TTL-based caching for identical query embeddings, token blacklist for instantaneous JWT revocations. |
| **Frontend** | **React 18 + Vite** | Next.js, Plain HTML/JS | Clean component architecture, blazing fast Vite HMR, rich ecosystem for markdown rendering, syntax highlighting, and interactive document citation overlays. |

---

## 6. Multi-Tenant Isolation & Partitioning

To guarantee that User A can never retrieve or view chunks belonging to User B:

1. **Relational Isolation**: Every SQL query for documents, chunks, or conversations filters by `WHERE user_id = :authenticated_user_id`.
2. **Retrieval Isolation**: 
   - Before performing dense search, the system queries PostgreSQL for the set of valid `faiss_vector_id`s belonging to the authenticated user's active documents.
   - When querying FAISS, an ID selector mask (`faiss.IDSelectorArray`) restricts similarity calculations strictly to the user's authorized chunk IDs.
3. **Storage Isolation**: Raw files on disk are partitioned into directory structures by `user_id`: `/data/documents/{user_id}/{document_uuid}.bin`.

---

## 7. Modular Decoupling & Interface Contracts

The system enforces strict interface contracts between layers:

```
[API Layer] 
     │ (Calls via Pydantic DTOs)
     ▼
[Service Layer] ──► [Extractor Interface] ──► (PDFExtractor, DocxExtractor, etc.)
     │          ──► [Chunker Interface]   ──► (RecursiveTokenChunker)
     │          ──► [Retriever Interface] ──► (HybridRetriever)
     │          ──► [Reranker Interface]  ──► (CrossEncoderReranker)
     ▼
[Agent Layer]   ──► [LangGraph State Machine]
     ▼
[Storage Layer] ──► [SQLAlchemy Repositories] & [FAISS Repository]
```

This ensures that any component (e.g., switching FAISS to pgvector, or switching BGE embeddings to OpenAI embeddings) requires modifying only a single adapter class without impacting the rest of the application.
