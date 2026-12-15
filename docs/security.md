# DocuMind AI Security Notes

This document describes the Phase 1 authentication/isolation controls and Phase 2 PostgreSQL persistence implementation. It distinguishes code protections from deployment controls that still need to be supplied.

## LLM and prompt boundary (Phase 3 implementation)

- Chat, summarization, and comparison use the backend's OpenAI-compatible provider adapter (`openai`, `groq`, `ollama`, or `custom`). `LLM_API_KEY` is read only by backend settings and is not part of response schemas. Production/staging reject `none` and `mock`; a real provider and its required credentials must be configured.
- Provider timeouts and retries are bounded. Logs omit provider response bodies, request text, network exception details, and configured endpoint URLs. Do not put credentials in `LLM_BASE_URL`.
- Retrieved or summarized document text is escaped against context-boundary/source-marker forgery and is explicitly marked as untrusted data in prompts. Prompt injection can still influence a model despite these controls.
- Citation anchors are restricted to passages actually included in the current user's context, and only cited passages are returned. A deterministic lexical support check rejects unknown/missing citations and weak overlap; this is not semantic entailment proof and does not establish factual accuracy.
- When no provider is available, chat and summaries can return clearly labelled extractive fallback output. Comparisons return an explicit unavailable status rather than fabricated semantic results. Invalid structured summary/comparison output fails with a controlled validation error.
- LLM response caching is limited to owner-scoped answers passing grounding and citation checks. Cache keys include owner, corpus update signature, query scope, provider, model, and relevant budgets.

Phase 2 PostgreSQL verification remains pending; Phase 3 did not run live database migrations or the complete backend suite.

## Authentication and authorization

- Registration and login are public. Document, search, chat, conversation, and cache-observability routes require the centralized `get_current_user` dependency in `backend/app/core/security.py`. Health probes remain public.
- Access tokens are HS256 JWTs. The decoder requires `sub`, `iat`, and `exp`, rejects expired/invalid tokens with HTTP 401, and the dependency checks the corresponding active PostgreSQL user record and email claim on each private request.
- Resource access checks compare the authenticated subject with the owner recorded on the document or conversation. Cross-user access returns HTTP 403; unknown IDs return HTTP 404.
- PostgreSQL is the source of truth for user accounts, document ownership/status/extracted content, chunks, conversations, and messages. Application requests fail with HTTP 503 when PostgreSQL is not configured or unavailable; there is no in-memory persistence fallback.
- Demo account seeding is off by default. It is allowed only when `ENVIRONMENT=development` and `DEMO_ACCOUNT_ENABLED=true` are both set.

## Secrets and deployment configuration

- Staging/production startup requires `JWT_SECRET_KEY` to be at least 43 characters and pass a minimum 4.5 bits/character entropy check. Generate it using `python -c "import secrets; print(secrets.token_urlsafe(48))"` and keep it in a deployment secret store.
- Development/testing may generate an ephemeral signing key when none is configured. Tokens signed by an ephemeral key stop working after restart.
- Docker Compose no longer supplies a known JWT secret or PostgreSQL password. Set `JWT_SECRET_KEY` and `POSTGRES_PASSWORD` before starting the stack. Compose binds PostgreSQL and Redis ports to loopback and runs `alembic upgrade head` before the backend starts.
- Never log or return secret values. Authentication logs identify internal user IDs but do not include passwords, token strings, or emails.
- TLS termination and secret rotation remain deployment requirements. Nginx applies coarse per-peer limits to login, registration, upload, chat/summarization/comparison, and general API routes. Selected authenticated expensive operations also use a bounded, process-local per-user limiter. These limits are not distributed quotas or account lockout.

## Tenant-isolated retrieval

```mermaid
flowchart LR
    A[Bearer JWT] --> B[Required user dependency]
    B --> C[Owner check for requested document or conversation]
    C --> D[Dense candidates from owner's vector IDs]
    C --> E[Per-user BM25 candidates]
    D --> F[Authorized hybrid fusion]
    E --> F
    F --> G[Reranking and final owner filter]
    G --> H[Answer and citations from authorized candidates]
```

- Dense retrieval selects metadata records belonging to the requester before computing similarity scores. The existing shared FAISS index is preserved; the manager reconstructs only selected vectors for owner-scoped scoring.
- BM25 keeps per-user indexes and selects only the authenticated user's records. Hybrid fusion and the post-rerank result set both enforce owner identity.
- Document-specific search and chat first verify document ownership. Per-request retrieval also gets the requester's `PROCESSED` document IDs from PostgreSQL; only those document candidates can enter generation and citations. Conversation reads and writes check owner identity before message history is loaded or appended.
- Legacy vector metadata without an owner is excluded from retrieval and document listing. It needs an explicit trusted ownership reconciliation before it can be made visible.

## Upload protections

- The default maximum upload is 20 MiB (`MAX_UPLOAD_SIZE_MB`). The API rejects a known oversized multipart file before reading its content and otherwise reads in bounded 64 KiB increments from Starlette's spooled upload file.
- Upload processing has a configurable per-process concurrency cap (`MAX_CONCURRENT_UPLOADS`, default 2); excess requests receive 429. Compose runs one Uvicorn worker: the process lock protects FAISS mutation only within that worker and does not coordinate multiple backend replicas.
- Supported extensions are PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PNG, JPG/JPEG, and TIFF. Binary signatures are checked; Office ZIP packages are checked for required members, entry counts, expanded size, and compression ratio. Image dimensions are capped at 40 megapixels and 100 frames. Filenames are sanitized; internal storage names remain generated and owner-scoped.
- DOCX validation caps archive entries (2,000), aggregate uncompressed bytes (100 MiB), and compression ratio (100:1), and requires core package entries before extraction.
- XLSX and PPTX use the same bounded Office archive checks. Image validation uses Pillow before decoding. OCR is opt-in (`OCR_ENABLED=false` by default); Docker includes Tesseract English, while local deployments must install Tesseract and Python OCR dependencies. Per-page OCR has a configurable timeout. OCR confidence values are engine estimates, not measured accuracy.
- Original files are SHA-256 fingerprinted. An identical file already owned by the same account returns HTTP 409 and is not overwritten. A changed file uploaded with the same filename is retained as a new version with a `replaces_document_id` link and monotonically assigned version number.
- `GET /api/v1/documents/{document_id}/file` requires authentication and confirms ownership before serving the original upload. `POST /api/v1/documents/{document_id}/retry` reprocesses only an owned `FAILED` document from its stored original. These operations preserve the original generated storage path.
- Parsing, OCR, embedding, and indexing still run synchronously in the authenticated upload request. The PostgreSQL status lifecycle and startup recovery protect data/index consistency, but durable asynchronous job queueing/progress is not implemented in this phase. Keep the configured single Uvicorn worker; do not scale replicas because FAISS/BM25 mutations are process-local.
- Add an equivalent maximum request-body size at any external ingress/reverse proxy. Multipart parsing begins before the endpoint can inspect `UploadFile.size`, so upstream limits are still useful against oversized network bodies.

## Password and model-input handling

- Passwords are salted and hashed with PBKDF2-HMAC-SHA256 at 100,000 iterations. Password reset, refresh-token revocation, and account lockout are not implemented. Rate limiting is described above and remains process/edge scoped.
- Retrieved document text remains untrusted input to the LLM. Prompt delimiters and groundedness checks reduce risk but cannot guarantee resistance to prompt injection or hallucination. Citations identify retrieved chunks and do not independently prove that every answer claim is supported.

## Phase 2 persistence and recovery

- Original uploads are stored under `UPLOAD_STORAGE_DIR` using generated owner-scoped paths; Compose mounts the named `backend_upload_data` volume at `/app/data/uploads`. Client filenames are metadata only and are never used as storage paths.
- PostgreSQL persists chunk text, offsets, page number, token count, and owner/document IDs. FAISS and BM25 remain derived local search indexes. Startup rebuilds them from `PROCESSED` rows; they are not transactionally coupled to PostgreSQL.
- Uploads use `PROCESSING`, `PROCESSED`, and `FAILED` states. The file and document/chunk rows are written before indexing; a failed index is not reported as a successful upload. Startup retries recoverable failed indexing from persistent rows. Deletion first marks a document `DELETING`, rebuilds search state without it, then removes the file and cascaded database rows; startup finishes interrupted deletions.
- Pre-PostgreSQL FAISS and JSON files are copied once to `legacy-before-postgres-*` files before the derived index is rebuilt. They are not served as authorized data and require operator review if old content needs reconciliation.
- Back up PostgreSQL and the upload volume together. FAISS can be regenerated from PostgreSQL, but the original files cannot be reconstructed from a database backup alone if the upload volume is lost.

## Remaining security limitations

1. The local FAISS and BM25 indexes are derived files and are not coordinated across multiple backend replicas. Deploy one backend worker/replica until distributed index coordination is implemented.
2. Filesystem storage is local/shared-volume storage, not a managed object store. Volume access controls, encryption at rest, backups, and restore drills remain deployment responsibilities.
3. Rate limits are bounded but process-local for authenticated operations; use one API worker/replica. Nginx limits use the direct peer IP and require explicitly trusted proxy configuration behind another ingress.
4. Refresh-token revocation, password reset, and account lockout are not implemented.
5. Production use still needs HTTPS, secret lifecycle controls, verified backups/restores, and an external ingress body-size limit.

## Phase 5 deployment hardening

- Compose requires a configured database password, high-entropy JWT secret, and real LLM provider in production; it does not publish PostgreSQL or Redis ports. Frontend/backend host bindings default to loopback. `.env` values are operator-managed and must not be committed.
- The API remains one Uvicorn worker because FAISS/BM25 mutation locks and authenticated per-user limits are process-local. Redis is optional and cache-only. Ingestion remains synchronous; there is no durable queue.
- Nginx uses an unprivileged runtime, request-body size/time limits, coarse peer-IP rate limits, and response security headers. TLS is terminated by the selected host/load-balancer ingress; no private certificate is stored here.
- The protected `/api/v1/metrics` endpoint is disabled by default. Enable only with a 32-character or longer secret `METRICS_TOKEN`; it exposes only bounded-cardinality HTTP counters/histograms and is process-local.
- Readiness checks current PostgreSQL migration head, upload storage availability, and initialized retrieval components. It does not prove restart persistence, data durability, or LLM availability.
- See [deployment](deployment.md) and [backup/restore](backup-and-restore.md). These deployment controls have not been deployed or production-verified.
