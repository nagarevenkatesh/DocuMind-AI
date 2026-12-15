# DocuMind AI — Final System Architecture Specification

## 1. System Overview

**DocuMind AI** is an evolving RAG document-intelligence project. It combines dense vector search (FAISS), sparse BM25 retrieval, Cross-Encoder reranking, and a bounded LangGraph workflow. Citation provenance and lexical overlap checks reduce unsupported output but do not guarantee factual accuracy. Live PostgreSQL verification is pending; production readiness is not asserted.

```mermaid
flowchart TD
    subgraph ClientLayer ["1. Client Layer"]
        UI["React 18 + Vite SPA\n(Tailwind CSS + Lucide Icons)"]
    end

    subgraph GatewayLayer ["2. Web Gateway & Ingress"]
        Nginx["Unprivileged Nginx Reverse Proxy\n(Loopback port 8080 -> SPA & /api/ proxy)"]
    end

    subgraph APILayer ["3. Application Backend"]
        FastAPI["FastAPI (ASGI / Uvicorn)\n- Request Tracing (X-Request-ID)\n- Response Time Tracking (X-Response-Time)\n- JWT Bearer Auth & Security\n- Centralized Error Envelopes"]
    end

    subgraph CacheLayer ["4. Caching & Persistence"]
        Redis["Redis 7 (In-Memory Cache)\n- Cache-Aside for RAG Queries\n- TTL Expiration (300s)\n- Automatic Invalidation"]
        Postgres["PostgreSQL 16 (Relational DB)\n- Async SQLAlchemy + Psycopg\n- Users, Documents, Conversations, Messages"]
        FAISS_Disk["FAISS Disk Storage\n- index.faiss & metadata.json"]
    end

    subgraph AgenticRAG ["5. Agentic RAG Pipeline (LangGraph)"]
        Analyzer["Query Analyzer\n(Intent Classification)"]
        Rewriter["Query Rewriter\n(Coreference & Expansion)"]
        Hybrid["Hybrid Retriever\n(FAISS Dense + BM25 Lexical)"]
        Reranker["Cross-Encoder Reranker\n(ms-marco-MiniLM-L-6-v2)"]
        Evaluator["Context Evaluator\n(Sufficiency Thresholding)"]
        Generator["Configured OpenAI-compatible LLM\n(or labelled local fallback)"]
        Validator["Citation provenance + lexical support heuristic"]
        Citations["Citation Extractor\n(Source Chunk Provenance)"]
    end

    UI -->|HTTP / REST| Nginx
    Nginx -->|Proxy /api/*| FastAPI
    FastAPI <-->|Cache Hit/Miss| Redis
    FastAPI <-->|Relational Data| Postgres
    FastAPI -->|Orchestrate Query| Analyzer
    
    Analyzer --> Rewriter
    Rewriter --> Hybrid
    Hybrid <-->|Vector Search| FAISS_Disk
    Hybrid --> Reranker
    Reranker --> Evaluator
    Evaluator -->|Sufficient Context| Generator
    Evaluator -->|Insufficient & Retries < Max| Rewriter
    Generator --> Validator
    Validator --> Citations
    Citations --> FastAPI
```

---

## 2. Core Subsystems & Responsibilities

| Subsystem | Key Technologies | Primary Responsibility |
| :--- | :--- | :--- |
| **Frontend Web App** | React 18, Vite 6, Tailwind CSS, Lucide React, Axios | Responsive Single Page Application providing document upload, chunk inspection, multi-turn chat, citation popovers, summarization, and side-by-side comparison. |
| **Ingress & Proxy** | Nginx 1.31 Alpine (unprivileged container image) | Static asset delivery, client-side HTML5 SPA routing fallback, gzip compression, and API reverse proxying to backend container. |
| **Backend API** | FastAPI, Uvicorn, Pydantic v2 | High-concurrency async REST API, request correlation tracking (`X-Request-ID`), JWT security, and centralized exception handling. |
| **Document Ingestion** | PyPDF, python-docx, pandas, text-cleaner | Multi-format extraction (PDF, DOCX, TXT, MD, CSV), unicode NFKC normalization, whitespace cleanup, and recursive character chunking. |
| **Vector Engine** | Hugging Face (`all-MiniLM-L6-v2`), FAISS (`IndexFlatIP`) | 384-dimensional dense embeddings with $L_2$ unit normalization for exact Cosine similarity search with disk persistence. |
| **Lexical Engine** | `rank-bm25` (Okapi BM25) | In-memory sparse token index capturing exact keywords, acronyms, part numbers, and terminology. |
| **Hybrid & Reranking** | Weighted Linear Fusion / RRF, `cross-encoder/ms-marco-MiniLM-L-6-v2` | Candidate merging ($k=10$ dense + $k=10$ sparse) and cross-attention reranking producing top-$K$ scored context passages. |
| **Agentic Workflow** | LangGraph, LangChain Core | Stateful cyclic execution graph featuring query rewriting, context evaluation, conditional retry loops, and hallucination validation. |
| **Conversational Memory** | In-memory session store & PostgreSQL | Multi-turn message history buffers, token budgeting, and coreference resolution. |
| **Caching Tier** | Redis 7 | Cache-aside query result caching for repeated non-conversational RAG queries with corpus-invalidation triggers. |
| **Relational Tier** | PostgreSQL 16, SQLAlchemy Async | Durable relational storage for user accounts, document metadata, and conversation histories. |

---

## 3. Data Flow Architecture

### 3.1 Document Ingestion Flow
```text
1. User uploads document (.pdf, .docx, .txt, .md, .csv)
2. Ingestion pipeline validates MIME magic bytes & enforces 20MB limit
3. Format extractor parses text, preserving page numbers & headings
4. Text cleaner performs NFKC normalization, whitespace pruning & hyphen repair
5. Recursive chunker segments document (1000 char size, 150 char overlap)
6. Dense embedder generates 384-d normalized vectors -> Added to FAISS
7. Lexical tokenizer tokenizes chunks -> Added to BM25 index
8. Invalidation hook purges Redis RAG query cache to maintain corpus consistency
```

### 3.2 Query & Retrieval Flow
```text
1. User submits natural language question (optionally scoped to document_id)
2. Cache check: If non-conversational query exists in Redis -> Return cached response (<5ms)
3. If Cache Miss -> Invoke LangGraph Agentic Pipeline:
   a. Query Analyzer classifies intent & detects complex/conversational queries
   b. Query Rewriter expands query & resolves coreferences from chat history
   c. Hybrid Retriever executes concurrent FAISS vector search & BM25 keyword search
   d. Fusion layer combines candidates using weighted score / Reciprocal Rank Fusion
   e. Cross-Encoder reranks merged candidates to surface highest-relevance passages
   f. Context Evaluator scores context sufficiency (if insufficient, loops to rewriter)
   g. Prompt Builder formats context inside strict untrusted boundaries
   h. LLM generates grounded answer citing sources
   i. Citation validator accepts only known anchors from budgeted, owner-authorized context
   j. Lexical support heuristic rejects uncited or weakly overlapping substantive sentences
4. Only grounded LLM responses that pass citation checks are cacheable; fallbacks/refusals are not cached
```
