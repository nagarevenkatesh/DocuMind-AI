# 📊 Observability & Monitoring Architecture

This document specifies the logging, request tracing, access latency profiling, RAG execution telemetry, cache observability, and health probe systems implemented in **DocuMind AI**.

---

## 1. Structured Logging Architecture

DocuMind AI uses a centralized logging architecture ([logging.py](file:///c:/Users/hp/Desktop/RAG/backend/app/core/logging.py)) with async-safe Request ID enrichment and automated credential sanitization.

### Log Formats by Environment

* **Development & Testing (`ENVIRONMENT=development`)**:
  ```text
  2026-09-16 02:30:15 | INFO     | [a8f4c2e1] | documind.access:35 | GET /api/v1/health -> 200 (1.45ms)
  ```
* **Production (`ENVIRONMENT=production`)**:
  Emits standardized JSON logs optimized for Logstash, Fluentd, AWS CloudWatch, and Datadog:
  ```json
  {
    "timestamp": "2026-09-16 02:30:15",
    "level": "INFO",
    "request_id": "a8f4c2e1",
    "logger": "documind.access",
    "file": "middleware.py:35",
    "message": "GET /api/v1/health -> 200 (1.45ms)"
  }
  ```

### Automated Credential Sanitization
To comply with security and privacy standards, all log records pass through `RequestIdFilter` and `sanitize_log_message()`, which automatically redacts:
* `Bearer <jwt_token>` $\rightarrow$ `Bearer [REDACTED_TOKEN]`
* `password="secret"` $\rightarrow$ `password=[REDACTED_PASSWORD]`
* `api_key="key"` $\rightarrow$ `api_key=[REDACTED_API_KEY]`
* `secret="val"` $\rightarrow$ `secret=[REDACTED_SECRET]`

---

## 2. Request Correlation & Tracing (`X-Request-ID`)

Every incoming HTTP request is assigned a unique correlation ID via [RequestTracingAndLatencyMiddleware](file:///c:/Users/hp/Desktop/RAG/backend/app/core/middleware.py).

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant MW as RequestTracingAndLatencyMiddleware
    participant API as FastAPI Router
    participant Core as RAG / Cache / DB

    Client->>MW: HTTP Request (Optional X-Request-ID)
    Note over MW: Extract or generate UUID4 hex
    MW->>MW: Bind request_id to ContextVar & request.state
    MW->>API: Forward request with active Context
    API->>Core: Execute pipeline (All logs enriched with request_id)
    Core-->>API: Return response
    MW-->>Client: HTTP Response (+ X-Request-ID, + X-Response-Time)
```

### Key Properties
1. **Client Header Preservation**: If the client provides `X-Request-ID`, it is validated, preserved, and echoed in the response.
2. **Auto-Generation**: If absent, a unique 32-character hexadecimal UUID is generated.
3. **Async ContextVar**: Propagates seamlessly across async coroutines, LangGraph state transitions, and database transactions without explicit function parameter passing.
4. **Response Headers**:
   - `X-Request-ID: 7d9a8c4b1234567890abcdef12345678`
   - `X-Response-Time: 12.45ms`

---

## 3. Access Latency Profiling

The timing middleware captures end-to-end wall-clock latency using Python's high-resolution `time.perf_counter()`.

* **Structured Access Log Output**:
  ```text
  GET /api/v1/documents -> 200 (14.20ms)
  POST /api/v1/chat/query -> 200 (0.04ms) [Cache HIT]
  POST /api/v1/chat/query -> 200 (187.09ms) [Cache MISS]
  ```
* **Client Visibility**: The `X-Response-Time` header allows frontend dashboards and API consumers to monitor network vs backend processing time.

---

## 4. Standardized API Error Envelopes

All errors (HTTP exceptions, Pydantic validation errors, custom domain exceptions, and unhandled server errors) conform to a uniform envelope:

```json
{
  "success": false,
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Document with ID 'doc_999' was not found.",
    "details": null,
    "request_id": "7d9a8c4b12345678"
  },
  "timestamp": "2026-09-16T02:30:00.000000Z"
}
```

### Safety Guarantee
* **Zero Stack Trace Leaks**: Raw Python tracebacks are logged on the server with full traceback details, but client responses receive safe, friendly error messages with an error correlation `request_id`.

---

## 5. RAG Pipeline Telemetry

Granular execution events are logged across the LangGraph Agentic RAG workflow:

| Stage | Logged Event | Metadata Captured |
| :--- | :--- | :--- |
| **Query Analysis** | `[Graph Node: analyze_query]` | Token count, technical keywords, referential pronouns |
| **Query Resolution** | `[Graph Node: resolve_query]` | Raw query vs resolved follow-up intent |
| **Hybrid Retrieval** | `[Graph Node: retrieve_node]` | Dense vs Sparse candidate counts, deduplicated count |
| **Cross-Encoder** | `Reranker completed` | Candidate count, top-k retained |
| **Context Evaluation** | `[Graph Node: evaluate_context]` | Sufficiency score, confidence threshold |
| **Generation** | `[Graph Node: generate_node]` | Model used, token count, citation count |
| **Groundedness Check** | `[Graph Node: check_groundedness]` | Groundedness score, claim validation |

---

## 6. Redis Cache Observability

The cache layer maintains in-memory observability metrics accessible via `GET /api/v1/chat/cache/stats`:

```json
{
  "enabled": true,
  "hits": 42,
  "misses": 8,
  "errors": 0,
  "total_requests": 50,
  "hit_rate": 0.84,
  "hit_rate_percentage": "84.0%"
}
```

---

## 7. Health Check Probes (Kubernetes Ready)

DocuMind AI provides three health probe endpoints:

### 1. General System Health (`GET /api/v1/health`)
Provides an overview of all platform subsystems:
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
  "services": {
    "api": "healthy",
    "database": "disabled",
    "redis": "healthy",
    "vector_index": "healthy",
    "bm25": "healthy"
  },
  "timestamp": "2026-09-16T02:30:00Z"
}
```

### 2. Liveness Probe (`GET /api/v1/health/live`)
* **Purpose**: Verifies that the FastAPI process is running and event loop is responsive.
* **Response**: `{"status": "ok", "service": "documind-api"}` (HTTP 200).

### 3. Readiness Probe (`GET /api/v1/health/ready`)
* **Purpose**: Verifies that index structures, vector stores, and backing services are ready to accept traffic.
* **Response**: `{"status": "ready", "services": {...}}` (HTTP 200 if ready, HTTP 503 if critical index offline).
