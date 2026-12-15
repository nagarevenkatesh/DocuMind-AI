# DocuMind AI — Data Storage Architecture & System Boundaries

## 1. Storage Overview

In DocuMind AI, data storage is partitioned across specialized storage systems according to access patterns, latency requirements, and consistency guarantees.

> **Architecture Principle**: Specialized storage systems are used for distinct operational requirements rather than attempting to force a single database to serve as vector index, cache, relational store, and full-text search engine simultaneously.

```mermaid
flowchart TD
    subgraph DataStorage ["DocuMind AI Storage Topology"]
        Postgres["PostgreSQL 16 (Relational DB)\n- Users & Auth Credentials\n- Document Metadata & Chunk Records\n- Conversation Sessions & Message Logs\n- ACID Transactions & Foreign Keys"]
        
        FAISS["FAISS (Vector Store)\n- 384-dimensional dense embeddings\n- Inner Product Cosine Index\n- Fast ANN vector search (<2ms)"]
        
        BM25["BM25 (In-Memory Lexical Index)\n- Token frequency & inverted index\n- Exact keyword, acronym & part-number matching"]
        
        Redis["Redis 7 (In-Memory Cache)\n- RAG query result caching\n- Sliding TTL (300s)\n- Automatic invalidation on upload/delete"]
        
        Disk["Persistent File Storage\n- data/faiss/index.faiss (Binary index)\n- data/faiss/metadata.json (Chunk metadata mapping)\n- data/documents/ (Uploaded source files)"]
    end
```

---

## 2. Storage System Roles & Access Patterns

### 2.1 PostgreSQL (Relational Master Database)
- **Role**: Permanent source of truth for structured application data.
- **Key Schemas**:
  - `users`: User identity, email, PBKDF2 hashed passwords, creation timestamps.
  - `documents`: Document records, original filenames, file sizes, MIME types, chunk counts, user ownership.
  - `document_chunks`: Extracted text passages, token counts, character offsets, page metadata.
  - `conversations`: Multi-turn chat sessions and title summaries.
  - `messages`: Chronological chat turns with roles (`user`, `assistant`, `system`) and JSONB source citations.
- **Access Pattern**: Asynchronous SQLAlchemy session pools (`asyncpg` / `psycopg3`), indexed queries on `user_id`, `document_id`, `conversation_id`.

### 2.2 FAISS (Dense Vector Similarity Index)
- **Role**: High-speed Approximate Nearest Neighbor (ANN) search over dense text embeddings.
- **Index Type**: `IndexFlatIP` (Exact Inner Product over $L_2$-normalized vectors $\implies$ Exact Cosine Similarity).
- **Dimensionality**: 384 dimensions (`sentence-transformers/all-MiniLM-L6-v2`).
- **Access Pattern**: In-memory dense matrix lookup with sub-millisecond retrieval latency; vectorized batch search.

### 2.3 BM25 (Sparse Lexical Keyword Index)
- **Role**: Frequency-weighted token matching using the Okapi BM25 ranking function ($k_1=1.5, b=0.75$).
- **Complementary Function**: Overcomes semantic embedding blind spots by capturing exact rare terms, product codes, abbreviations, and alphanumeric IDs.
- **Access Pattern**: In-memory sparse token index queried concurrently with FAISS during hybrid retrieval.

### 2.4 Redis (High-Speed Query Cache)
- **Role**: Ephemeral result caching for repeated non-conversational RAG queries.
- **Cache Key Format**: `documind:rag:<sha256(query:document_id)>`.
- **TTL**: 300 seconds (configurable via `REDIS_TTL_SECONDS`).
- **Invalidation Strategy**: Corpus-level cache purging on document upload or deletion (`cache_service.invalidate_all_rag_cache()`).
- **Resilience**: Complete fail-open behavior. If Redis is unreachable, the system logs a warning and routes queries directly to the LangGraph pipeline with zero user downtime.

### 2.5 Persistent Disk Storage
- **Role**: Durability across container and process restarts.
- **Artifacts**:
  - `data/faiss/index.faiss`: Serialized FAISS C++ binary vector index.
  - `data/faiss/metadata.json`: JSON mapping linking FAISS sequential integer IDs to chunk UUIDs and provenance metadata.
  - `data/documents/`: Segregated storage for raw uploaded files.

## Phase 4 document lifecycle additions

The document row stores a SHA-256 digest, version number, and optional predecessor document ID. Same-owner identical bytes are rejected with HTTP 409; new bytes under the same filename create another row and preserve the older upload. Document/chunk rows still persist only after synchronous extraction; FAISS/BM25 remain rebuildable indexes. `FAILED` records can be reprocessed from their original path by the authenticated retry endpoint. A durable queue, per-stage progress table, and asynchronous processing worker are not present, and PostgreSQL live migration verification remains pending.
