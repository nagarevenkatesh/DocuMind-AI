# Deployment guide

This guide documents the current Compose topology. It is a deployment baseline, not evidence of a production deployment; Phase 2 PostgreSQL restart and migration verification remains pending.

## Runtime topology

```text
Browser / TLS ingress (TLS terminates here)
  └─ Nginx frontend :8080 (SPA, API proxy, edge request limits)
       └─ FastAPI :8000, one Uvicorn worker
            ├─ PostgreSQL 16 (required; internal network only)
            ├─ persistent upload and FAISS volumes
            └─ Redis 7 (optional `cache` profile only)
```

Only the frontend and backend are published on host loopback by default (`8080` and `8000`). PostgreSQL and Redis are not published. Bind the frontend to an externally reachable interface only behind a TLS terminator and suitable network controls. The backend's direct host port is intended for local administration/testing; leave it loopback-only in shared environments.

## Prerequisites and configuration

- Docker Engine and Docker Compose v2.
- A real LLM provider and API key for the production Compose profile (`LLM_PROVIDER`, `LLM_API_KEY`; Ollama does not require an API key but needs a separately reachable Ollama server).
- Unique URL-safe `POSTGRES_PASSWORD`, high-entropy `JWT_SECRET_KEY` (at least 43 characters), and the externally hosted UI origin in `CORS_ORIGINS` when cross-origin access is needed.

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set the generated values in `.env`; do not commit it. The Compose stack enforces a real LLM provider and secret values at interpolation/startup. Set `LLM_MODEL` to a model supported by the selected provider. `CORS_ORIGINS` should be a JSON list such as `["https://docs.example.com"]`, or empty for the same-origin frontend. Set `FRONTEND_HOST_PORT` and `BACKEND_HOST_PORT` to change loopback ports.

## Start and operate

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Compose waits for PostgreSQL health, runs the separate `migrate` one-shot container, and then starts the API. The migration process takes a PostgreSQL advisory lock to avoid concurrent migration execution. Do not run `alembic upgrade head` from multiple API containers. Startup verifies the migration head and fails clearly if the schema is behind; it does not migrate automatically from the API process.

Check probes through the published API port:

```powershell
curl.exe -i http://127.0.0.1:8000/api/v1/health/live
curl.exe -i http://127.0.0.1:8000/api/v1/health/ready
curl.exe -i http://127.0.0.1:8080/api/v1/health/ready
```

Liveness only confirms the process is responding. Readiness checks PostgreSQL at the current migration head, upload storage readability/writability, and whether retrieval components initialized; optional Redis health is informational. Model downloads/initialization can make the first startup slow. API documentation is at `http://127.0.0.1:8000/docs`; protect or disable it at an external ingress if public documentation is not desired.

```powershell
docker compose logs -f backend
docker compose logs -f frontend
docker compose restart backend
docker compose down
```

`docker compose down` preserves named volumes. **Do not use `docker compose down -v`** for routine operations; it deletes persistent volumes.

## Services and optional Redis

The default stack uses PostgreSQL, API, migration task, and frontend. Redis is optional and disabled by default. If enabling caching, set `REDIS_ENABLED=true` and start the profile:

```powershell
docker compose --profile cache up --build -d
```

The current Redis container is a disposable cache with persistence disabled. Do not store canonical data there. Redis failure is intended to fail open for cache operations. This profile does not provide a durable document worker; document ingestion remains synchronous in the API request.

## Host TLS and network configuration

The bundled Nginx serves HTTP only. Terminate TLS at a managed load balancer, ingress, or host reverse proxy. Forward `Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, and request IDs deliberately. Keep the application bound to loopback or a private network. Configure HSTS at the TLS terminator after HTTPS is enforced. Nginx's rate limits use the direct peer address; behind another proxy they aggregate by proxy address unless real-client IP handling is explicitly configured for trusted proxy networks. Never trust arbitrary client-supplied forwarded-IP headers.

The Nginx defaults include response security headers, an API request-body cap, and separate coarse limits: auth 20/minute with burst 10; upload 15/minute with burst 5; chat/summary/compare 15/minute with burst 5; general API 120/minute with burst 60. Rejected requests receive 429. Tune these for real traffic. The application also limits selected expensive operations per authenticated user (upload 8, retry 5, summary 10, compare 5, chat 20, search 60 per minute), but that limiter is process-local and is not a distributed quota.

## Production boundaries and limitations

- One Uvicorn worker and one backend replica only: FAISS/BM25 mutations and the per-user limiter are process-local. Do not scale horizontally until index coordination and distributed request limits are implemented.
- Ingestion is synchronous; there is no durable queue/worker or stage progress system.
- FAISS/BM25 are derived and can be rebuilt from persistent PostgreSQL chunks; uploaded originals require the upload volume.
- PostgreSQL live migration/restart persistence has not yet been independently verified. A healthy container or successful build is not proof of data durability.
- The Nginx image supports the SPA and reverse proxy; it does not provision certificates or provide an external firewall/WAF.

See [backup and restore](backup-and-restore.md), [security](security.md), and [observability](observability.md).
