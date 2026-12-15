# DocuMind AI — Docker Startup Fix Report

Updated: 2026-12-15

## Root cause

The backend uses SQLAlchemy's async engine in `backend/app/core/database.py`, but `backend/requirements.txt` declared plain `sqlalchemy>=2.0.0,<3.0`. SQLAlchemy treats `greenlet` as an optional asyncio dependency, so installing plain SQLAlchemy did not guarantee that the async runtime dependency would be installed. Both Compose services `migrate` and `backend` build from `backend/Dockerfile`; that Dockerfile installs `backend/requirements.txt` into `/opt/venv` and copies that same venv into the runtime image. The migration and API images therefore shared the missing-extra issue.

The startup attempt also exposed three directly related container blockers:

1. `backend/app/graph/service.py` referenced `Any` in a function annotation without importing it, which raised `NameError` during FastAPI module import after the greenlet issue was removed.
2. The frontend Dockerfile attempted to remove Nginx default content as the unprivileged Nginx user, producing `Permission denied`.
3. The Nginx build-time config test tried to resolve the Compose-only hostname `backend` before a Compose network existed. Once routing was changed to runtime DNS, the health check still used `localhost`, which resolved to IPv6 `::1` while Nginx listened on IPv4 and caused a false unhealthy status.

## Files changed

- `backend/requirements.txt` — changed the single SQLAlchemy declaration to `sqlalchemy[asyncio]>=2.0.0,<3.0`; this extra installs the compatible `greenlet` dependency without a duplicate declaration or unrelated SQLAlchemy upgrade.
- `backend/app/graph/service.py` — imported `Any` alongside `Optional` to prevent application import failure.
- `frontend/Dockerfile` — removed an unnecessary delete step that could not run as the unprivileged Nginx user; changed its health check URL to IPv4 loopback.
- `frontend/nginx.conf` — configured Docker embedded DNS (`127.0.0.11`) for runtime service-name resolution.
- `frontend/nginx-snippets/documind-proxy.conf` — proxy target now resolves the Compose backend name at request time, allowing `nginx -t` to pass during image build.
- `docker-compose.yml` — changed the frontend container health check to `127.0.0.1`; changed the fallback Groq model to `openai/gpt-oss-120b`.
- `backend/app/core/config.py`, `.env.example` — changed the fallback model to `openai/gpt-oss-120b`.
- Local ignored `.env` — changed only `LLM_MODEL` to `openai/gpt-oss-120b`. The API key value was neither printed nor changed; `.env` remains ignored by `.gitignore`.

## Verification results

| Verification | Status | Observed result |
|---|---|---|
| Identify active dependency file and image path | **Passed** | `backend/Dockerfile` copies `requirements.txt` into its builder and installs it. Both `migrate` and `backend` use `context: ./backend` and this Dockerfile. `requirements-dev.txt` includes `-r requirements.txt`; it does not add a conflicting SQLAlchemy declaration. |
| SQLAlchemy version in rebuilt image | **Passed** | The rebuilt resolver selected SQLAlchemy **2.1.10**, within the existing `>=2,<3` range. No SQLAlchemy version constraint was widened or arbitrarily upgraded by this fix. |
| `greenlet` and async SQLAlchemy inside backend image | **Passed** | `docker run --rm --entrypoint python rag-backend -c "import greenlet; from sqlalchemy.ext.asyncio import create_async_engine; import app.core.database; ..."` printed `greenlet 3.5.6`, `SQLAlchemy 2.1.10`, and `Async SQLAlchemy dependencies OK`. |
| `greenlet` and database-module imports inside migration image | **Passed** | The same imports inside `rag-migrate` printed `greenlet 3.5.6`, `SQLAlchemy 2.1.10`, and `Migration database imports OK`. |
| Backend image rebuild | **Passed** | `docker compose build backend migrate` completed; final images were named `rag-backend` and `rag-migrate`. |
| Frontend image rebuild | **Passed** | `docker compose build frontend` completed after the Nginx fixes. Build output included `nginx: configuration file /etc/nginx/nginx.conf test is successful`. Vite transformed 1,945 modules and built successfully. |
| PostgreSQL health | **Passed** | Compose reports `rag-postgres-1` as `Up (healthy)`. Its existing named volume was retained. |
| Alembic migration service | **Passed** | Compose ran `migrate` and it exited **0**. `docker compose run --rm --no-deps --entrypoint alembic migrate current` reports `0002_document_lifecycle (head)`. The database was already at head; no new revision was needed. No volume was removed/reset. |
| Backend startup | **Passed** | `rag-backend-1` is `Up (healthy)`. `/api/v1/health/ready` returned HTTP 200 and reported database, vector index, BM25, and upload storage healthy; Redis was disabled/optional. |
| Frontend startup | **Passed** | `rag-frontend-1` is `Up (healthy)`. `GET http://127.0.0.1:8080/` returned HTTP 200. The earlier IPv6 health-check failure was reproduced (`localhost` failed, `127.0.0.1` succeeded) and fixed. |
| Frontend-to-backend route | **Passed** | `GET http://127.0.0.1:8080/api/v1/health/ready` returned HTTP 200 with the backend readiness JSON. This verifies the Nginx proxy path and Docker service DNS in the running Compose network. |
| In-image package consistency | **Passed** | `docker compose exec -T backend python -m pip check` returned `No broken requirements found`. |
| Recent startup logs | **Passed** | Targeted scan of the last 100 backend/frontend/migration log lines found no traceback, import/name error, exception, or ERROR-level startup entry. Initial failed attempts had the specific build/startup errors described above; they were corrected. |
| Groq environment loading | **Passed (presence only)** | Inside the Compose backend environment, output showed `provider=groq`, `model=openai/gpt-oss-120b`, and `api_key_configured=True`. The secret value was not printed. |
| Groq credential authentication | **Failed** | A non-generative `GET https://api.groq.com/openai/v1/models` from the Compose environment returned **HTTP 401**. The key is passed into the container but Groq rejected it. No completion/generation request was made; live LLM operation is not verified until a valid key is configured. |
| Groq model support | **Passed by current provider documentation** | Groq’s deprecation notice says `llama-3.3-70b-versatile` was shut down for developer-tier usage on 2026-08-16 and recommends `openai/gpt-oss-120b` as a replacement. The model list identifies `openai/gpt-oss-120b` as a production model. See [Groq deprecations](https://console.groq.com/docs/deprecations) and [Groq supported models](https://console.groq.com/docs/models). Live access remains blocked by the rejected key. |
| Secret visibility/commit status | **Passed** | `git check-ignore -v .env` confirms `.env` is ignored by `.gitignore`; a scan of recent backend/frontend/migration logs did not find the configured key. No secret was included in this report. |
| Docker Compose data safety | **Passed** | No `docker compose down -v`, volume deletion, database reset, or SQLite fallback was used. Existing PostgreSQL and upload volumes were preserved. |
| Frontend package audit notice | **Warning** | During Docker `npm ci`, npm reported **6 dependency vulnerabilities (1 moderate, 5 high)**. The frontend build passed, but this fix did not run `npm audit fix` or change unrelated dependencies. |

## Remaining issues

- Replace the rejected `LLM_API_KEY` in the ignored local `.env` with a valid Groq key. Then verify a minimal completion from the running service without logging the key. Until then, backend/frontend startup is healthy but LLM generation is not verified and requests requiring Groq can fail with 401.
- The Docker frontend dependency install reported 5 high and 1 moderate vulnerability; review with `npm audit` from a network-enabled environment and address under a dependency-maintenance change.
- The first uncached backend image build took about 10 minutes because the existing unconstrained `sentence-transformers` stack pulled a CUDA-enabled PyTorch distribution and several large CUDA wheels. This did not prevent the build, but it makes clean image builds very large/slow. It was left unchanged as unrelated to the reported missing-greenlet defect.
- PostgreSQL was already at migration head (`0002_document_lifecycle`), so this startup validates connectivity and current schema state, not a fresh-database migration or a migration against a separate test database.
- Startup emitted a Hugging Face unauthenticated-download warning and a Sentence Transformers deprecation warning; neither prevented readiness.

## Final status

The missing SQLAlchemy asyncio dependency is **fixed and verified in both rebuilt Docker images**. PostgreSQL, Alembic current-head check, backend readiness, frontend health, and frontend-to-backend proxy are **passed**. Overall Compose startup is **passed** and existing volumes remain in place. Groq API authentication is **failed** because the configured key receives HTTP 401, so live LLM generation remains unverified.
