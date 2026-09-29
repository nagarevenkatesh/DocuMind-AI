# 🛡️ Production Readiness & Deployment Hardening Guide

This document defines the operational standards, environment configuration, database management, security controls, and deployment considerations for **DocuMind AI** in staging and production environments.

---

## 1. Environment Configuration & Secrets Management

All production settings are strictly controlled via environment variables.

| Variable | Recommended Production Value | Description |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `production` | Enables JSON logging, disables debug endpoints, and enforces strict security. |
| `DEBUG` | `false` | Disables verbose debug flags and internal error reflection. |
| `LOG_LEVEL` | `INFO` (or `WARNING`) | Production logging verbosity. |
| `DATABASE_URL` | `postgresql://user:pass@host:5432/documind` | Asynchronous PostgreSQL connection string. |
| `DATABASE_POOL_SIZE` | `10`–`20` | SQLAlchemy connection pool size. |
| `REDIS_ENABLED` | `true` | Enables Redis RAG response caching. |
| `REDIS_URL` | `redis://:authpass@host:6379/0` | Secure Redis connection URI. |
| `REDIS_TTL_SECONDS` | `3600` | Default cache expiration time (1 hour). |
| `JWT_SECRET_KEY` | *(High-entropy 256-bit string)* | Cryptographic secret for signing access tokens. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT token validity window. |
| `CORS_ORIGINS` | `["https://app.documind.ai"]` | Strictly whitelisted production web origins. |

### Secrets Security Rules
* Never commit `.env` or plain text secrets into version control.
* Use secret managers (e.g. AWS Secrets Manager, HashiCorp Vault, Kubernetes Secrets) in CI/CD pipelines.
* Ensure all application logs pass through automated masking for bearer tokens, passwords, and API keys.

---

## 2. Security Hardening Matrix

| Security Domain | Implemented Control | Location |
| :--- | :--- | :--- |
| **Authentication** | Argon2 password hashing + stateless signed JWTs | `app.auth` / `app.core.config` |
| **Data Isolation** | Multi-tenant SHA-256 cache key scoping & user document filtering | `app.cache.cache_keys` |
| **Error Handling** | Uniform error envelopes with correlation IDs; zero stack trace leaks | `app.core.exceptions` |
| **Input Validation** | Strict Pydantic v2 model validation & MIME type verification | `app.schemas` / `app.ingestion` |
| **Path Traversal** | Sanitization of uploaded document filenames | `app.ingestion.extractors` |
| **Prompt Injection** | Strict role demarcation in PromptBuilder | `app.rag.prompt_builder` |

---

## 3. Container & Process Deployment

### Recommended Execution Command
Run FastAPI using Uvicorn with asynchronous workers:
```bash
uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers 4 \
  --loop uvloop \
  --no-access-log \
  --proxy-headers
```
*(Note: Access logging is handled natively by `RequestTracingAndLatencyMiddleware` with exact microsecond precision and Request ID headers).*

### Recommended Resource Limits (per container)
* **CPU**: 2.0 Cores (handles concurrent embedding & tokenization)
* **Memory**: 4.0 GB RAM (accommodates Hugging Face transformer models + FAISS index)

---

## 4. Kubernetes Probes Specification

```yaml
livenessProbe:
  httpGet:
    path: /api/v1/health/live
    port: 8000
  initialDelaySeconds: 15
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /api/v1/health/ready
    port: 8000
  initialDelaySeconds: 20
  periodSeconds: 10
  timeoutSeconds: 5
  failureThreshold: 2
```
