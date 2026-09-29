# 🐳 Container Deployment & Orchestration Guide

This document describes the multi-container Docker Compose architecture, configuration, persistent volume mapping, and operational commands for deploying **DocuMind AI**.

---

## 1. System Deployment Architecture

DocuMind AI is containerized as an isolated 4-service topology communicating over a private bridge network (`documind_network`):

```text
Browser / Client
      │
      ▼ (Port 80 / 5173)
┌────────────────────────────────────────────────────────┐
│  documind-frontend (Nginx Alpine)                      │
│  - Static React SPA Assets (try_files $uri /index.html)│
│  - Reverse Proxy: /api/* ───► http://backend:8000/api/*│
└───────────────────────────┬────────────────────────────┘
                            │ (documind_network)
                            ▼ (Port 8000)
┌────────────────────────────────────────────────────────┐
│  documind-backend (FastAPI + Uvicorn)                  │
│  - Python 3.11-Slim Runtime (Non-root user)            │
│  - LangGraph Agentic RAG Engine                        │
│  - Persistent FAISS Index Mount (/app/data/faiss)      │
└───────────┬───────────────────────────────┬────────────┘
            │                               │
            ▼ (Port 5432)                   ▼ (Port 6379)
┌──────────────────────────┐    ┌──────────────────────────┐
│  documind-postgres       │    │  documind-redis          │
│  (PostgreSQL 16 Alpine)  │    │  (Redis 7 Alpine)        │
│  - Volume: postgres_data │    │  - Volume: redis_data    │
└──────────────────────────┘    └──────────────────────────┘
```

---

## 2. Prerequisites

* **Docker Engine**: Version `24.0.0` or higher ([Install Docker](https://docs.docker.com/engine/install/))
* **Docker Compose**: Version `v2.20.0` or higher (included with Docker Desktop)

Verify your installation:
```bash
docker --version
docker compose version
```

---

## 3. Configuration & Environment Setup

Copy the sample environment file to create your local runtime configuration:

```bash
cp .env.example .env
```

### Key Configuration Parameters
* `JWT_SECRET_KEY`: High-entropy cryptographic secret string for JWT authentication.
* `LLM_PROVIDER`: `"mock"` (default offline generator for placement tests) or `"groq"` / `"openai"` / `"ollama"`.
* `LLM_API_KEY`: API token for external LLM inference providers.
* `POSTGRES_USER` / `POSTGRES_PASSWORD`: Database credentials for the PostgreSQL container.

---

## 4. Starting the Application

### Option A: Start in Background (Detached Mode)
```bash
docker compose up --build -d
```

### Option B: Start in Foreground with Live Logs
```bash
docker compose up --build
```

---

## 5. Verifying Service Health

Once the containers are running, verify health probes:

```bash
# 1. Check container runtime status and healthcheck states
docker compose ps

# 2. Test backend liveness probe
curl -i http://localhost:8000/api/v1/health/live

# 3. Test backend readiness probe (checks PostgreSQL, Redis, and FAISS)
curl -i http://localhost:8000/api/v1/health/ready

# 4. Access Frontend
# Open browser at http://localhost or http://localhost:5173
```

### Expected Endpoints
| Service | URL | Description |
| :--- | :--- | :--- |
| **Frontend Web App** | `http://localhost` (or `http://localhost:5173`) | React Dashboard with dark mode |
| **Backend API Docs** | `http://localhost:8000/docs` | Swagger / OpenAPI 3.0 UI |
| **Health Overview** | `http://localhost:8000/api/v1/health` | Comprehensive subsystem health |
| **Cache Metrics** | `http://localhost:8000/api/v1/chat/cache/stats` | Redis hit/miss observability |

---

## 6. Inspecting Container Logs

Stream logs in real-time per service:

```bash
# Stream all service logs
docker compose logs -f

# Backend FastAPI logs (with Request ID correlation)
docker compose logs -f backend

# Frontend Nginx logs
docker compose logs -f frontend

# PostgreSQL logs
docker compose logs -f postgres

# Redis logs
docker compose logs -f redis
```

---

## 7. Data Persistence & Named Volumes

All stateful data is preserved in Docker named volumes and will survive container restarts and updates:

| Named Volume | Mounted Path | Purpose |
| :--- | :--- | :--- |
| `documind_postgres_data` | `/var/lib/postgresql/data` | PostgreSQL relational tables, user records, and chat history. |
| `documind_backend_faiss_data` | `/app/data/faiss` | FAISS vector index binary (`index.faiss`) and metadata mapping (`metadata.json`). |
| `documind_redis_data` | `/data` | Redis cache store. |

### Testing Persistence Across Restarts
```bash
# 1. Upload a document or create a user via http://localhost
# 2. Restart containers
docker compose restart

# 3. Verify data is intact upon reload
curl http://localhost:8000/api/v1/documents
```

---

## 8. Stopping & Teardown

```bash
# Stop containers without removing network or volumes
docker compose stop

# Stop and remove containers and network (preserves volumes & data)
docker compose down

# Complete teardown (removes containers, networks, and named volumes)
docker compose down -v
```

---

## 9. Local Development vs Containerized Deployment

| Feature | Local Development (`npm run dev` + `uvicorn`) | Containerized Deployment (`docker compose up`) |
| :--- | :--- | :--- |
| **Frontend Server** | Vite Dev Server (`localhost:5173`) with HMR | Nginx Alpine (`localhost:80`) with SPA routing |
| **API Proxying** | Vite proxy config in `vite.config.js` | Nginx reverse proxy `location /api/` |
| **Database** | Local PostgreSQL or SQLite fallback | Containerized `postgres:16-alpine` |
| **Cache** | Local Redis or In-Memory Mock fallback | Containerized `redis:7-alpine` |
| **Access Logging** | Dev colored terminal format | Structured access lines with `X-Response-Time` |
