# DocuMind AI — REST API Specification (OpenAPI 3.0 Standard)

## 1. Overview & Conventions

The DocuMind AI API is built using **FastAPI**, adhering strictly to RESTful design principles and OpenAPI 3.0 specifications.

### 1.1 Base URL
All v1 API routes are namespaced under:
```
http://localhost:8000/api/v1
```

### 1.2 Global Headers & Authentication
- **Content-Type**: `application/json` (except file uploads which use `multipart/form-data`)
- **Authorization**: `Bearer <JWT_ACCESS_TOKEN>` for all protected endpoints.

### 1.3 Standard Error Envelope
All error responses adhere to a consistent JSON structure:
```json
{
  "success": false,
  "error": {
    "code": "DOCUMENT_NOT_FOUND",
    "message": "The requested document with ID 'c8f1...' does not exist or access is forbidden.",
    "details": null
  },
  "timestamp": "2026-09-15T22:00:00Z"
}
```

---

## 2. Authentication Endpoints

### 2.1 User Registration
- **Route**: `POST /api/v1/auth/register`
- **Purpose**: Creates a new user account with hashed password.
- **Auth**: Public
- **Request Body**:
  ```json
  {
    "email": "student@university.edu",
    "password": "SecurePassword123!",
    "full_name": "CS Student"
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "success": true,
    "data": {
      "user_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "email": "student@university.edu",
      "full_name": "CS Student",
      "created_at": "2026-09-15T22:00:00Z"
    }
  }
  ```
- **Errors**: `400 Bad Request` (Weak password), `409 Conflict` (Email already registered), `422 Unprocessable Entity`.

---

### 2.2 User Login
- **Route**: `POST /api/v1/auth/login`
- **Purpose**: Authenticates credentials and returns JWT Access & Refresh tokens.
- **Auth**: Public
- **Request Body** (`application/x-www-form-urlencoded` or JSON):
  ```json
  {
    "username": "student@university.edu",
    "password": "SecurePassword123!"
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "access_token": "eyJhbGciOiJIUzI1NiIsIn...",
      "refresh_token": "eyJhbGciOiJIUzI1NiIsIn...",
      "token_type": "bearer",
      "expires_in": 3600
    }
  }
  ```
- **Errors**: `401 Unauthorized` (Invalid credentials), `403 Forbidden` (Account disabled).

---

### 2.3 Current User Profile
- **Route**: `GET /api/v1/auth/me`
- **Purpose**: Retrieves authenticated user details.
- **Auth**: `Bearer JWT`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "user_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "email": "student@university.edu",
      "full_name": "CS Student",
      "is_active": true,
      "document_count": 5
    }
  }
  ```
- **Errors**: `401 Unauthorized`.

---

## 3. Document Ingestion & Management Endpoints

### 3.1 Upload Document
- **Route**: `POST /api/v1/documents/upload`
- **Purpose**: Validates, sanitizes, and initiates background chunking and embedding for an uploaded document.
- **Auth**: `Bearer JWT`
- **Content-Type**: `multipart/form-data`
- **Request Parameters**:
  - `file`: Binary file payload (`.pdf`, `.docx`, `.txt`, `.md`, `.csv` — Max 20MB).
- **Response (202 Accepted)**:
  ```json
  {
    "success": true,
    "data": {
      "document_id": "c8f1e2d3-4567-89ab-cdef-0123456789ab",
      "filename": "Q3_Financial_Report.pdf",
      "file_type": "pdf",
      "file_size_bytes": 1048576,
      "status": "PROCESSING",
      "message": "File accepted for background extraction and vector indexing."
    }
  }
  ```
- **Errors**: `400 Bad Request` (Invalid file type/magic bytes), `413 Payload Too Large` (>20MB), `401 Unauthorized`.

---

### 3.2 List User Documents
- **Route**: `GET /api/v1/documents`
- **Purpose**: Retrieves all documents belonging to the authenticated user.
- **Auth**: `Bearer JWT`
- **Query Params**: `page=1`, `limit=20`, `search=report`, `status=COMPLETED`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "items": [
        {
          "document_id": "c8f1e2d3-4567-89ab-cdef-0123456789ab",
          "filename": "Q3_Financial_Report.pdf",
          "file_type": "pdf",
          "file_size_bytes": 1048576,
          "status": "COMPLETED",
          "chunk_count": 48,
          "created_at": "2026-09-15T22:00:00Z"
        }
      ],
      "total": 1,
      "page": 1,
      "limit": 20
    }
  }
  ```

---

### 3.3 Get Document Details & Status
- **Route**: `GET /api/v1/documents/{document_id}`
- **Purpose**: Retrieves status, chunk metrics, and metadata for a specific document.
- **Auth**: `Bearer JWT`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "document_id": "c8f1e2d3-4567-89ab-cdef-0123456789ab",
      "filename": "Q3_Financial_Report.pdf",
      "file_type": "pdf",
      "status": "COMPLETED",
      "chunk_count": 48,
      "file_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      "created_at": "2026-09-15T22:00:00Z"
    }
  }
  ```
- **Errors**: `404 Not Found`, `403 Forbidden` (User does not own document).

---

### 3.4 Delete Document
- **Route**: `DELETE /api/v1/documents/{document_id}`
- **Purpose**: Deletes document file, cascades chunk rows in PostgreSQL, and removes vectors from FAISS index.
- **Auth**: `Bearer JWT`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "document_id": "c8f1e2d3-4567-89ab-cdef-0123456789ab",
      "message": "Document and associated vectors purged successfully."
    }
  }
  ```
- **Errors**: `404 Not Found`, `403 Forbidden`.

---

## 4. Conversational Chat & Query Endpoints

### 4.1 Execute Agentic RAG Query
- **Route**: `POST /api/v1/chat/query`
- **Purpose**: Executes query through the LangGraph agentic workflow with context checking, query rewriting, hybrid retrieval, and citation extraction.
- **Auth**: `Bearer JWT`
- **Request Body**:
  ```json
  {
    "conversation_id": "e9b8a7c6-5432-10fe-dcba-9876543210fe",
    "query": "What were the operating margins in Q3?",
    "document_ids": ["c8f1e2d3-4567-89ab-cdef-0123456789ab"],
    "stream": false
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "message_id": "f5e4d3c2-b1a0-9876-5432-10fedcba9876",
      "answer": "Operating margins in Q3 2025 were 28.4%, representing a 320 basis point expansion year-over-year [Doc: Q3_Financial_Report.pdf, Page: 6].",
      "rewritten_query": "What were the operating margins for the company in Q3 2025?",
      "citations": [
        {
          "citation_index": 1,
          "document_id": "c8f1e2d3-4567-89ab-cdef-0123456789ab",
          "filename": "Q3_Financial_Report.pdf",
          "page_number": 6,
          "chunk_id": "7b8a9c0d-1e2f-3a4b-5c6d-7e8f9a0b1c2d",
          "snippet": "Operating margin reached 28.4% compared to 25.2% in the prior year quarter."
        }
      ],
      "faithfulness_score": 1.0,
      "confidence": "HIGH",
      "latency_breakdown": {
        "retrieval_ms": 38,
        "rerank_ms": 24,
        "generation_ms": 512,
        "total_ms": 574
      }
    }
  }
  ```
- **Errors**: `400 Bad Request`, `404 Conversation Not Found`, `401 Unauthorized`.

---

## 5. Conversations Management Endpoints

### 5.1 Create Conversation
- **Route**: `POST /api/v1/conversations`
- **Purpose**: Initializes a new chat session thread optionally scoped to specific documents.
- **Auth**: `Bearer JWT`
- **Request Body**:
  ```json
  {
    "title": "Financial Analysis Q3",
    "document_ids": ["c8f1e2d3-4567-89ab-cdef-0123456789ab"]
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "success": true,
    "data": {
      "conversation_id": "e9b8a7c6-5432-10fe-dcba-9876543210fe",
      "title": "Financial Analysis Q3",
      "created_at": "2026-09-15T22:00:00Z"
    }
  }
  ```

---

### 5.2 Get Conversation Messages
- **Route**: `GET /api/v1/conversations/{conversation_id}/messages`
- **Purpose**: Fetches historical message history with citation cards.
- **Auth**: `Bearer JWT`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": [
      {
        "message_id": "11111111-2222-3333-4444-555555555555",
        "role": "user",
        "content": "What were the operating margins in Q3?",
        "created_at": "2026-09-15T22:01:00Z"
      },
      {
        "message_id": "f5e4d3c2-b1a0-9876-5432-10fedcba9876",
        "role": "assistant",
        "content": "Operating margins in Q3 2025 were 28.4% [Doc: Q3_Financial_Report.pdf, Page: 6].",
        "citations": [...],
        "created_at": "2026-09-15T22:01:02Z"
      }
    ]
  }
  ```

---

## 6. Document Intelligence Endpoints

### 6.1 Summarize Document
- **Route**: `POST /api/v1/documents/{document_id}/summarize`
- **Purpose**: Performs hierarchical Map-Reduce or Refine summarization over a long document.
- **Auth**: `Bearer JWT`
- **Request Body**:
  ```json
  {
    "summary_type": "EXECUTIVE", // "EXECUTIVE", "KEY_POINTS", "DETAILED"
    "max_length_words": 300
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "document_id": "c8f1e2d3-4567-89ab-cdef-0123456789ab",
      "summary": "This document outlines the Q3 financial performance, reporting record revenue growth of 24%...",
      "key_takeaways": [
        "Revenue increased 24% YoY.",
        "Operating margins expanded to 28.4%."
      ],
      "processing_time_ms": 1240
    }
  }
  ```

---

### 6.2 Cross-Document Comparison
- **Route**: `POST /api/v1/documents/compare`
- **Purpose**: Performs structured matrix comparison across 2 to 5 documents.
- **Auth**: `Bearer JWT`
- **Request Body**:
  ```json
  {
    "document_ids": [
      "c8f1e2d3-4567-89ab-cdef-0123456789ab",
      "d9e8f7a6-5432-10fe-ba98-76543210fedc"
    ],
    "comparison_criteria": [
      "Revenue Growth",
      "Risk Factors",
      "Operating Expenses"
    ]
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "comparison_matrix": [
        {
          "criteria": "Revenue Growth",
          "document_1_findings": "24% YoY growth driven by enterprise cloud.",
          "document_2_findings": "18% YoY growth primarily in consumer hardware.",
          "synthesis": "Doc 1 demonstrated 6% higher growth acceleration."
        }
      ]
    }
  }
  ```

---

## 7. System Health & Analytics

### 7.1 Health Probes
- **Route**: `GET /api/v1/health`
- **Purpose**: Kubernetes/Docker container liveness and readiness probe.
- **Auth**: Public
- **Response (200 OK)**:
  ```json
  {
    "status": "HEALTHY",
    "services": {
      "database": "CONNECTED",
      "redis": "CONNECTED",
      "faiss_index": "LOADED",
      "embedding_model": "READY",
      "llm_provider": "READY"
    },
    "timestamp": "2026-09-15T22:00:00Z"
  }
  ```

---

### 7.2 Analytics & Audit Overview
- **Route**: `GET /api/v1/analytics/overview`
- **Purpose**: Aggregates query volume, mean latency breakdown, and faithfulness score distribution.
- **Auth**: `Bearer JWT`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "data": {
      "total_queries": 1420,
      "avg_latency_ms": 482.5,
      "mean_faithfulness": 0.942,
      "total_documents_indexed": 38,
      "total_chunks_stored": 1940
    }
  }
  ```
