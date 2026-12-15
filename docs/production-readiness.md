# Production deployment baseline

This repository has deployment hardening configuration, but has not been deployed and verified in a production environment. Phase 2 live PostgreSQL persistence verification is still pending. Read [deployment.md](deployment.md) for the supported Compose command and [security.md](security.md) for limitations.

## Required production settings

Compose requires `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `LLM_PROVIDER`, and (for remote LLM providers) `LLM_API_KEY`. The application also validates production `DEBUG=false`, strong JWT entropy, non-local CORS origins, and metrics authentication when metrics are enabled. Use a secret manager or deployment platform secret store; `.env` is only a local operator convenience and must not be committed.

Connection pool and timeout settings are `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_TIMEOUT_SECONDS`, and `DATABASE_CONNECT_TIMEOUT_SECONDS`. Configure `UPLOAD_STORAGE_DIR` as persistent storage. Set CORS to the exact allowed origins or leave it empty for the same-origin Nginx SPA. Keep OCR optional unless the executable and language data are installed.

## Process topology and constraints

Use the repository's Docker Compose configuration. It runs one Uvicorn worker because FAISS/BM25 mutation locks and the per-user request limiter are process-local. Do not add `--workers 4`, another backend replica, or multiple writers until shared index coordination and distributed rate limiting exist. The application does not currently use a durable job queue; parsing and indexing run during upload requests.

The `migrate` Compose service runs Alembic once after PostgreSQL passes `pg_isready`; the migration environment acquires a PostgreSQL advisory lock. API startup checks database reachability and migration head but does not perform migrations. Review migration source and create a verified backup before deployment. Health probing cannot prove data persistence.

## Security and ingress

The Compose frontend binds to loopback port 8080 and backend to loopback port 8000. PostgreSQL and Redis have no published ports. Place a TLS terminator and firewall in front of Nginx, configure HTTPS/HSTS there, and keep the backend direct port private. Nginx applies request-size and coarse peer-IP rate limits. Its client IP is the immediate connection peer; trusted proxy address handling must be explicitly configured for the deployment. Authenticated expensive API routes also have process-local per-user limits.

Passwords currently use salted PBKDF2-HMAC-SHA256 (not Argon2). Access-token revocation, password reset, and account lockout are not implemented. Error logs avoid exception messages/tracebacks in production by default, but logs and backups still need access controls and retention policies.

## Probes and monitoring

- `GET /api/v1/health/live`: process liveness.
- `GET /api/v1/health/ready`: PostgreSQL/schema, writable upload volume, FAISS/BM25 initialized; HTTP 503 on required dependency failure. Redis remains optional.
- `GET /api/v1/metrics`: disabled by default; when enabled, requires `Authorization: Bearer <METRICS_TOKEN>` and exposes bounded-cardinality process-local HTTP counts and latency histograms.

Metrics reset at process restart and are not a distributed monitoring backend. Request ID, route, status, and duration are logged; private document contents and query strings are intentionally excluded. No latency or capacity targets are claimed without measurement.

## Safe operational sequence

1. Provision PostgreSQL and persistent upload storage; use a dedicated test database for tests.
2. Create secrets and production environment variables.
3. Review `docker compose config --quiet` output and migration diff.
4. Back up PostgreSQL and uploads as a consistent pair.
5. Run `docker compose up --build -d`; inspect the one-shot migration result and readiness.
6. Verify login, document upload/download, retrieval ownership, and restore procedures before accepting real user data.

Use [backup-and-restore.md](backup-and-restore.md) for operator commands. Deployment, migration, restart persistence, capacity, and disaster recovery remain unverified until exercised against the target environment.
