# DocuMind AI — REST API Reference Manual

Base API Prefix: `/api/v1`

---

## 1. Authentication & User Accounts

### `POST /api/v1/auth/register`
- **Description**: Register a new user account with email and secure password.
- **Auth Required**: No.
- **Request Body**:
  ```json
  {
    "email": "user@documind.ai",
    "password": "SecurePassword123!"
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "success": true,
    "data": {
      "access_token": "eyJhbGciOiJIUzI1Ni...",
      "token_type": "bearer",
      "user": {
        "user_id": "usr_a1b2c3d4e5f6",
        "email": "user@documind.ai",
        "created_at": "2026-09-16T02:00:00Z"
      }
    },
    "message": "Registration successful. Authentication token issued."
  }
  ```

### `POST /api/v1/auth/login`
- **Description**: Authenticate credentials and receive a signed JWT access token.
- **Auth Required**: No.
- **Request Body**:
  ```json
  {
    "email": "user@documind.ai",
    "password": "SecurePassword123!"
  }
  ```
- **Response (200 OK)**: Returns `TokenResponse` with JWT token.

### `GET /api/v1/auth/me`
- **Description**: Retrieve current user profile from Bearer token.
- **Auth Required**: Yes (`Bearer <token>`).
- **Response (200 OK)**: Returns `UserResponse`.

---

## 2. Document Ingestion & Management

### `POST /api/v1/documents/upload`
- **Description**: Validate, extract, chunk, persist, and index PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PNG, JPG/JPEG, or TIFF. Image and scanned-page OCR requires `OCR_ENABLED=true` and Tesseract.
- **Form Parameters**:
  - `file`: Multipart binary document (Max: 20MB).
  - `chunk_size`: Optional character size (Default: 1000).
  - `chunk_overlap`: Optional overlap (Default: 150).
- **Response (201 Created)**: Returned after synchronous processing; includes document ID, status, version number, chunk count, and a short chunk preview. Processing does not yet run as a durable async job.
- Identical uploads by the same user return HTTP 409. Updated content with the same filename is stored as a new linked version.

### `GET /api/v1/documents`
- **Description**: List all ingested documents.
- **Response (200 OK)**: Returns list of `DocumentSummaryItem` objects.

### `GET /api/v1/documents/{document_id}`
- **Description**: Get full document metadata and all generated text chunks.
- **Response (200 OK)**: Returns `DocumentDetailResponse` with chunk list.

### `GET /api/v1/documents/{document_id}/versions`
- **Description**: List same-owner versions for the document filename. Ownership of the requested document is verified first.

### `DELETE /api/v1/documents/{document_id}`
- **Description**: Delete document, prune vectors from FAISS, and invalidate RAG cache.
- **Response (200 OK)**: Returns confirmation message.

### `GET /api/v1/documents/{document_id}/file`
- **Description**: Stream the stored original after authentication and owner verification.

### `POST /api/v1/documents/{document_id}/retry`
- **Description**: Re-extract and re-index an owned document in `FAILED` status from its original stored upload. Retry is synchronous.

---

## 3. Document Intelligence

### `POST /api/v1/documents/{document_id}/summarize`
- **Description**: Generate a grounded, structured executive summary with findings, risks, and chunk citations.
- **Optional query parameters**: `section` filters passages by lexical overlap with a section/topic phrase; `detail` is `concise` or `detailed`. This is chunk matching, not a semantic section parser.
- Responses include `generation_mode` (`llm` or `extractive_fallback`); fallback output is not an LLM summary. The schema includes key entities, dates, and figures where supported.
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "document_id": "doc_123",
      "filename": "report.pdf",
      "summary": {
        "executive_summary": "High-level overview...",
        "key_points": ["Point 1", "Point 2"],
        "main_topics": ["Topic A", "Topic B"],
        "important_findings": ["Finding 1"],
        "conclusions": ["Conclusion 1"],
        "limitations_or_risks": ["Risk 1"],
        "action_items": ["Action 1"]
      },
      "sources": [...],
      "total_chunks_processed": 12
    }
  }
  ```

### `POST /api/v1/documents/compare`
- **Description**: Compare two or more documents to identify similarities, differences, and factual conflicts.
- Comparisons are LLM-generated across chunk groups with citation validation; there is a configurable maximum document count and aggregate text size. Provider-unavailable responses are labelled and contain no synthetic findings.
- **Request Body**:
  ```json
  {
    "document_ids": ["doc_1", "doc_2"]
  }
  ```
- **Response (200 OK)**: Returns `DocumentComparisonResponse`.

---

## 4. Semantic Search & RAG Chat

### `POST /api/v1/search`
- **Description**: Execute direct dense vector similarity search over chunk index.
- **Request Body**:
  ```json
  {
    "query": "What are the core network protocols?",
    "top_k": 5,
    "document_id": null
  }
  ```
- **Response (200 OK)**: List of matching chunks with similarity scores.

### `POST /api/v1/chat/query`
- **Description**: Execute a bounded LangGraph workflow using owner-scoped hybrid retrieval, reranking, a configurable backend LLM, source-anchor validation, and a lexical support heuristic. These checks do not guarantee factual accuracy.
- Responses include `generation_mode`, `citation_valid`, and `generation_message`. Redis caches only owner-scoped LLM responses that pass the checks.
- **Request Body**:
  ```json
  {
    "query": "What are the vacation rollover policies?",
    "top_k": 5,
    "document_id": null,
    "conversation_id": null
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "query": "What are the vacation rollover policies?",
      "answer": "Employees may roll over up to 5 unused vacation days into the next calendar year [Doc: handbook.pdf, Chunk: 3].",
      "sources": [
        {
          "chunk_id": "chk_123",
          "document_id": "doc_456",
          "filename": "handbook.pdf",
          "page_number": 4,
          "chunk_index": 3,
          "score": 0.892,
          "snippet": "Employees may roll over up to 5 unused vacation days..."
        }
      ],
      "context_chunks_count": 3,
      "conversation_id": null,
      "resolved_query": null,
      "grounded": true,
      "retry_count": 0,
      "is_fallback": false
    }
  }
  ```

---

## 5. Conversations & Multi-Turn History

### `POST /api/v1/conversations`
- **Description**: Create a new multi-turn conversation session.
- **Request Body**: `{"title": "Q3 Financial Review"}`
- **Response (201 Created)**: Returns conversation session UUID.

### `GET /api/v1/conversations`
- **Description**: List all active conversation sessions.

### `GET /api/v1/conversations/{conversation_id}`
- **Description**: Retrieve complete message turn history for a conversation.

### `DELETE /api/v1/conversations/{conversation_id}`
- **Description**: Delete conversation session and all associated message turns.

---

## 6. Health & Observability Probes

### `GET /api/v1/health`
- **Description**: Comprehensive system health probe detailing database, Redis, FAISS, and BM25 subsystem statuses.
- **Response (200 OK)**:
  ```json
  {
    "status": "healthy",
    "service": "documind-api",
    "version": "0.1.0",
    "environment": "development",
    "redis": "healthy",
    "database": "disabled",
    "vector_index": "healthy",
    "bm25": "healthy",
    "timestamp": "2026-09-16T02:00:00Z"
  }
  ```

### `GET /api/v1/health/live`
- **Description**: Kubernetes-style liveness probe.

### `GET /api/v1/health/ready`
- **Description**: Kubernetes-style readiness probe verifying critical backend subsystems.
