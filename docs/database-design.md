# DocuMind AI — Database Architecture & Schema Specification

> [!NOTE]
> **Implementation Architecture Status**:
> - **Active Runtime (Current)**: High-performance hybrid persistence combining async PostgreSQL connection pooling and health monitoring with on-disk FAISS vector indexing (`index.faiss`), JSON metadata store (`metadata.json`) with startup hydration for `DocumentService`, in-memory thread-safe state stores, and Redis cache-aside caching.
> - **Relational ORM Target (Roadmap)**: The detailed PostgreSQL multi-table schema defined below represents the production relational specification for future enterprise migration.

## 1. Storage Partitioning Strategy

DocuMind AI utilizes a hybrid storage architecture engineered for transactional integrity, sub-millisecond vector similarity search, and secure multi-tenant file management.

```mermaid
flowchart LR
    subgraph PostgreSQL ["PostgreSQL 16 (Connection Pool & Health Probes)"]
        HealthProbe["SELECT 1 Health Probe\nAsync Engine Pool"]
    end

    subgraph FAISSEngine ["FAISS (Vector Index on Disk)"]
        DenseVecs["faiss.IndexFlatIP\n[faiss_vector_id -> 384-dim Float32]"]
    end

    subgraph MetadataEngine ["Metadata Store (JSON on Disk)"]
        MetaRecords["data/faiss/metadata.json\n[Provenance, Text, User IDs]"]
    end

    subgraph AppState ["In-Memory Service Layer (Startup Hydrated)"]
        DocStore["DocumentService._document_store"]
        ConvStore["ConversationStore._conversations"]
    end

    subgraph CacheEngine ["Redis 7 (Cache-Aside)"]
        RAGCache["rag:{user_scope}:{scope_hash}:{query_hash}"]
    end

    DenseVecs <--> MetaRecords
    MetaRecords -->|Startup Hydration| DocStore
    AppState <--> CacheEngine
```

### 1.1 Storage Responsibility Breakdown (Active Runtime)

| Storage Engine | Stored Data & Responsibility | Justification |
| :--- | :--- | :--- |
| **PostgreSQL 16** | Asynchronous engine pool management and database health probes (`/health`, `/health/ready`). | Enterprise connectivity readiness, zero-downtime health checking. |
| **FAISS Vector Index** | Dense float32 embeddings ($d=384$) persisted in `data/faiss/index.faiss`. | Sub-millisecond SIMD cosine similarity search without SQL overhead. |
| **MetadataStore (JSON)** | Chunk text, character offsets, page numbers, document IDs, filenames, and user ownership in `data/faiss/metadata.json`. | Zero-dependency file persistence that survives container restarts. |
| **In-Memory Store** | Ingested document objects and active multi-turn conversations with automatic startup hydration. | Ultra-low latency memory access during active chat workflows. |
| **Redis 7** | User-isolated query responses with TTL and automated cache invalidation. | Sub-10ms response times for repeated document queries. |

---

## 2. Target Relational Schema (PostgreSQL ORM Specification)

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : "owns"
    USERS ||--o{ CONVERSATIONS : "initiates"
    USERS ||--o{ QUERY_LOGS : "generates"
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : "contains"
    CONVERSATIONS ||--o{ MESSAGES : "contains"
    CONVERSATIONS }o--o{ DOCUMENTS : "scoped_to"
    CONVERSATIONS ||--o{ QUERY_LOGS : "logs"
    
    USERS {
        uuid id PK
        string email UK
        string hashed_password
        string full_name
        boolean is_active
        boolean is_superuser
        timestamp created_at
        timestamp updated_at
    }

    DOCUMENTS {
        uuid id PK
        uuid user_id FK
        string filename
        string original_filename
        string file_type
        int file_size_bytes
        string file_hash
        string storage_path
        string status
        int chunk_count
        timestamp created_at
        timestamp updated_at
    }

    DOCUMENT_CHUNKS {
        uuid id PK
        uuid document_id FK
        int chunk_index
        int page_number
        text content
        int token_count
        int char_start
        int char_end
        int faiss_vector_id UK
        jsonb metadata
        timestamp created_at
    }

    CONVERSATIONS {
        uuid id PK
        uuid user_id FK
        string title
        timestamp created_at
        timestamp updated_at
    }

    CONVERSATION_DOCUMENTS {
        uuid conversation_id PK,FK
        uuid document_id PK,FK
    }

    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        string role
        text content
        text rewritten_query
        jsonb citations
        int latency_ms
        jsonb token_usage
        timestamp created_at
    }

    QUERY_LOGS {
        uuid id PK
        uuid user_id FK
        uuid conversation_id FK
        text raw_query
        text rewritten_query
        jsonb retrieved_chunk_ids
        jsonb rerank_scores
        text final_response
        float faithfulness_score
        jsonb latency_breakdown
        timestamp created_at
    }

    EVALUATION_RESULTS {
        uuid id PK
        string run_id
        string dataset_name
        string metric_name
        float score
        int sample_count
        jsonb details
        timestamp created_at
    }
```

---

## 3. Relational Schema DDL & Table Specifications

### 3.1 `users` Table
Stores registered platform users with password hashes and account state.

```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(150),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_superuser BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users(email);
```

### 3.2 `documents` Table
Tracks uploaded documents, file system locations, and ingestion processing status.

```sql
CREATE TYPE document_status AS ENUM ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED');

CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(10) NOT NULL, -- 'pdf', 'docx', 'txt', 'md', 'csv'
    file_size_bytes BIGINT NOT NULL,
    file_hash VARCHAR(64) NOT NULL, -- SHA-256 deduplication hash
    storage_path VARCHAR(512) NOT NULL,
    status document_status NOT NULL DEFAULT 'PENDING',
    chunk_count INT NOT NULL DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_documents_user_id ON documents(user_id);
CREATE INDEX idx_documents_file_hash ON documents(user_id, file_hash);
```

### 3.3 `document_chunks` Table
Holds individual text passages extracted from documents with positional metadata and FAISS vector IDs.

```sql
CREATE TABLE document_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    page_number INT, -- NULL for non-paged formats (TXT, MD)
    content TEXT NOT NULL,
    token_count INT NOT NULL,
    char_start INT NOT NULL,
    char_end INT NOT NULL,
    faiss_vector_id INT UNIQUE, -- 1:1 mapping with FAISS index position
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_chunks_doc_id ON document_chunks(document_id);
CREATE INDEX idx_chunks_faiss_id ON document_chunks(faiss_vector_id);
CREATE INDEX idx_chunks_metadata_gin ON document_chunks USING GIN(metadata);
```

### 3.4 `conversations` & `conversation_documents` Tables
Manages conversational sessions and links threads to one or more active documents.

```sql
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL DEFAULT 'New Conversation',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE TABLE conversation_documents (
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, document_id)
);

CREATE INDEX idx_conversations_user_id ON conversations(user_id);
```

### 3.5 `messages` Table
Maintains ordered chat history, generated answers, in-text citations, and per-message latency metrics.

```sql
CREATE TYPE message_role AS ENUM ('user', 'assistant', 'system');

CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role message_role NOT NULL,
    content TEXT NOT NULL,
    rewritten_query TEXT,
    citations JSONB DEFAULT '[]'::jsonb,
    latency_ms INT,
    token_usage JSONB DEFAULT '{"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_messages_conv_id ON messages(conversation_id, created_at ASC);
```

### 3.6 `query_logs` Table
Audit logs recording RAG telemetry, intermediate retrieval candidates, cross-encoder scores, and faithfulness evaluations for monitoring and debugging.

```sql
CREATE TABLE query_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE SET NULL,
    conversation_id UUID REFERENCES conversations(id) ON DELETE SET NULL,
    raw_query TEXT NOT NULL,
    rewritten_query TEXT,
    retrieved_chunk_ids JSONB DEFAULT '[]'::jsonb,
    rerank_scores JSONB DEFAULT '[]'::jsonb,
    final_response TEXT NOT NULL,
    faithfulness_score FLOAT,
    latency_breakdown JSONB DEFAULT '{}'::jsonb, -- {"retrieval_ms": 45, "rerank_ms": 32, "generation_ms": 650}
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_query_logs_user_id ON query_logs(user_id);
CREATE INDEX idx_query_logs_created_at ON query_logs(created_at DESC);
```

### 3.7 `evaluation_results` Table
Stores automated RAG benchmark results (Precision@K, Recall@K, MRR, Faithfulness, Context Relevance) over standard datasets.

```sql
CREATE TABLE evaluation_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id VARCHAR(64) NOT NULL,
    dataset_name VARCHAR(100) NOT NULL,
    metric_name VARCHAR(50) NOT NULL, -- 'precision@5', 'recall@5', 'mrr', 'faithfulness'
    score FLOAT NOT NULL,
    sample_count INT NOT NULL,
    details JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_eval_run_id ON evaluation_results(run_id);
```

---

## 4. Vector ID Mapping & Index Synchronization

### 4.1 FAISS Vector ID Lifecycle
FAISS indices address vectors by sequential integer IDs (`0, 1, 2, ... N-1`). DocuMind AI coordinates this via the `document_chunks.faiss_vector_id` integer column:

1. **Addition**: When a document is ingested, a database sequence allocates contiguous integer IDs (`faiss_vector_id`). The vectors are added to FAISS via `faiss_index.add_with_ids(embeddings, vector_ids)`.
2. **Lookup**: When FAISS returns top candidate IDs `[42, 107, 88]`, PostgreSQL retrieves the exact chunk records:
   ```sql
   SELECT * FROM document_chunks WHERE faiss_vector_id IN (42, 107, 88);
   ```
3. **Deletion (Tombstoning)**: When a document is deleted:
   - The PostgreSQL chunk rows are deleted via `ON DELETE CASCADE`.
   - FAISS vectors are removed via `faiss_index.remove_ids(vector_id_array)`.
   - The synchronized index is saved to disk `/vectorstore/faiss_index.bin`.

---

## 5. Multi-User Document Isolation Mechanism

To guarantee complete multi-tenant security:
1. **Application-Level User Check**: Every document query asserts `user_id = current_user.id`.
2. **FAISS Candidate Masking**: During hybrid retrieval, before calling FAISS search:
   ```python
   # 1. Fetch authorized faiss_vector_ids for the current user
   allowed_ids = db.query(DocumentChunk.faiss_vector_id)\
                   .join(Document)\
                   .filter(Document.user_id == current_user.id)\
                   .all()
   
   # 2. Restrict FAISS search using IDSelectorArray
   id_selector = faiss.IDSelectorArray([uid[0] for uid in allowed_ids])
   search_params = faiss.SearchParameters(sel=id_selector)
   distances, indices = faiss_index.search(query_vec, k=25, params=search_params)
   ```
This design makes cross-tenant data leakage mathematically impossible at the vector retrieval layer.
