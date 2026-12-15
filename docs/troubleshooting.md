# 🔧 Production Troubleshooting & Operations Runbook

This runbook outlines standard operating procedures (SOPs) and diagnostic steps for resolving common production issues in **DocuMind AI**.

---

## 1. Quick Diagnostic Checklist

When diagnosing an incident, check the following endpoints in order:

```bash
# 1. Check process liveness
curl -i http://localhost:8000/api/v1/health/live

# 2. Check subsystem readiness
curl -i http://localhost:8000/api/v1/health/ready

# 3. Inspect detailed component status
curl -i http://localhost:8000/api/v1/health
```

---

## 2. Common Issues & Resolution Playbooks

### Issue 1: Redis Offline or Unreachable
* **Symptoms**: `/api/v1/health` reports `"redis": "unhealthy"` or logs show `Redis connection refused`.
* **Impact**: Zero downtime. The system operates in **fail-open** mode; cache lookups are bypassed and normal RAG query execution continues automatically.
* **Resolution**:
  1. Check Redis container/daemon status: `docker ps | grep redis` or `systemctl status redis`.
  2. Verify network connectivity and `REDIS_URL` in environment.
  3. Check Redis memory utilization: `redis-cli info memory`.

---

### Issue 2: Database Connectivity Failure
* **Symptoms**: `/api/v1/health` reports `"database": "unhealthy"`.
* **Impact**: Document upload and conversation persistence will return database error responses.
* **Resolution**:
  1. Verify PostgreSQL is listening: `pg_isready -h localhost -p 5432`.
  2. Check `DATABASE_URL` credentials and database existence.
  3. Inspect PostgreSQL logs for connection limit exhaustion or deadlocks.

---

### Issue 3: FAISS Vector Store Index Missing
* **Symptoms**: Semantic search returns 0 results or startup logs show `Vector store initialization issue`.
* **Impact**: Dense retrieval yields no candidates; fallback to BM25 keyword retrieval.
* **Resolution**:
  1. Verify index directory exists at `FAISS_INDEX_DIR` (default: `./data/faiss`).
  2. Check write permissions on the data directory.
  3. Re-index documents via ingestion API or CLI runner.

---

### Issue 4: CORS Errors from Frontend Dashboard
* **Symptoms**: Browser console shows `Access to XMLHttpRequest at 'http://localhost:8000' from origin 'http://localhost:5173' has been blocked by CORS policy`.
* **Resolution**:
  1. Update `CORS_ORIGINS` in `.env` to include the exact frontend origin:
     ```bash
     CORS_ORIGINS=["http://localhost:5173","http://localhost:3000","http://127.0.0.1:5173"]
     ```
  2. Restart the FastAPI backend server to reload settings.

---

### Issue 5: LLM Generation Timeout or Rate Limit
* **Symptoms**: API returns HTTP 504 Gateway Timeout or HTTP 429 Rate Limit Exceeded.
* **Impact**: LangGraph workflow executes controlled retry; if exhausted, returns safe fallback answer.
* **Resolution**:
  1. Check LLM provider quota/credits in the cloud provider console.
  2. Increase `LLM_TIMEOUT_SECONDS` (default: 30s) in `.env` for complex documents.
  3. For isolated test/development use only, set `LLM_PROVIDER="mock"`; this returns deterministic mock output and is rejected in staging/production. With `LLM_PROVIDER="none"`, the app labels any extractive fallback explicitly.

---

### Issue 6: Trace an API Request with Request ID
* **Workflow**:
  1. Locate the `X-Request-ID` from the client response header or error envelope (e.g. `7d9a8c4b12345678`).
  2. Grep server logs for the request ID:
     ```bash
     grep "7d9a8c4b12345678" /var/log/documind.log
     ```
  3. Trace the request from entry, authentication, hybrid retrieval, LLM generation, to response emission.
