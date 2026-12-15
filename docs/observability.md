# Observability

This describes mechanisms present in the application code; it does not claim production monitoring, alerting, or capacity validation.

## Request logs and correlation

The FastAPI middleware accepts a client `X-Request-ID` only when it matches a bounded safe character set and is at most 64 characters; otherwise it generates a UUID. The response includes `X-Request-ID` and `X-Response-Time`. Access records contain method, route template, status, duration, and an error category. They omit query strings, raw prompts, document text, credentials, and exception messages. Production JSON logs carry timestamp, level, request ID, logger, and those HTTP fields.

The frontend Nginx writes access/error output to container stdout/stderr, logs URI without query parameters, and includes response duration and the forwarded request ID. At an upstream TLS proxy, configure forwarding headers only from trusted sources.

## Metrics

Optional `GET /api/v1/metrics` returns Prometheus text with per-process HTTP request counters and latency histograms. It is disabled by default. To enable it, set `METRICS_ENABLED=true` and a random `METRICS_TOKEN` of at least 32 characters. Send `Authorization: Bearer <token>`. The endpoint returns 404 when disabled and 401 for missing/incorrect credentials. Keep it private at ingress as well.

Labels are limited to method, route template, and status. Metrics reset when the process restarts and do not aggregate across workers/replicas. The application currently does not publish dedicated database-pool, ingestion/OCR, retrieval, LLM, or queue-depth metrics. Do not infer those measurements from HTTP timings.

## Health checks

- `GET /api/v1/health/live` reports process liveness without contacting dependencies.
- `GET /api/v1/health/ready` returns 503 unless PostgreSQL is reachable at the checked-in migration head, upload storage is readable/writable, and FAISS/BM25 are initialized. Redis is reported as optional and does not make the service unready.
- `GET /api/v1/health` gives a broader status snapshot.

Readiness does not test the LLM provider, rebuild an index, or prove restart persistence. Compose probes readiness for the backend and frontend HTTP for Nginx.

## Operational limits

- One Uvicorn worker/replica is required because index update locks and in-process per-user rate limits are not distributed.
- Rate limiting at the Nginx edge is based on the immediate peer IP. Behind a load balancer, configure real-client IP handling for trusted networks or limits will apply to the load balancer address.
- Redis cache hit/miss statistics, where enabled, are local service data and are not a Prometheus metric.
- There is no durable worker queue or alerting stack.
