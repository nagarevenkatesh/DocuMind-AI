# DocuMind AI

**Agentic RAG-Based Document Intelligence Platform**

---

## 🌟 Overview

**DocuMind AI** is a production-engineered, agentic Retrieval-Augmented Generation (RAG) platform built with **FastAPI**, **LangGraph**, **Hugging Face Embeddings**, **FAISS**, **BM25**, **PostgreSQL**, **Redis**, and **React 18 / Vite**.

The platform allows users to upload heterogeneous document formats (`.pdf`, `.docx`, `.txt`, `.md`, `.csv`), ask questions grounded with page-level citations, engage in multi-turn conversations with coreference resolution, generate structured executive summaries, and perform cross-document comparisons with conflict detection.

---

## 🏗️ Architecture

```text
                         ┌─────────────────────┐
                         │     React/Vite      │
                         │      Frontend       │
                         └──────────┬──────────┘
                                    │ HTTP / REST
                                    ▼
                         ┌─────────────────────┐
                         │       Nginx         │
                         │  Reverse Proxy      │
                         └──────────┬──────────┘
                                    │ /api/
                                    ▼
                         ┌─────────────────────┐
                         │      FastAPI        │
                         │       Backend       │
                         └──────────┬──────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              │                     │                     │
              ▼                     ▼                     ▼
       ┌─────────────┐       ┌─────────────┐       ┌─────────────┐
       │ PostgreSQL  │       │    Redis    │       │ File/FAISS  │
       │ Relational  │       │    Cache    │       │   Storage   │
       │    Data     │       │             │       │             │
       └─────────────┘       └─────────────┘       └─────────────┘
                                   │
                         ┌─────────▼───────────┐
                         │  LangGraph Workflow │
                         └──────────┬──────────┘
                                    │
                         ┌──────────▼──────────┐
                         │ Hybrid Retrieval    │
                         │ Dense (FAISS) +     │
                         │ Sparse (BM25)       │
                         └──────────┬──────────┘
                                    ▼
                         ┌─────────────────────┐
                         │ Cross-Encoder       │
                         │ Reranker            │
                         └──────────┬──────────┘
                                    ▼
                         ┌─────────────────────┐
                         │ Context Evaluator   │
                         │ & Self-Correction   │
                         └──────────┬──────────┘
                                    ▼
                         ┌─────────────────────┐
                         │ Grounded Answer     │
                         │ + Chunk Citations   │
                         └─────────────────────┘
```

---

## 🚀 Key Features

1. **Multi-Format Ingestion**: Parsers for `.pdf`, `.docx`, `.txt`, `.md`, and `.csv` with unicode normalization, hyphenation repair, and metadata-aware recursive character chunking.
2. **Hybrid Retrieval + Cross-Encoder Reranking**: Combines dense vector similarity (`all-MiniLM-L6-v2` + FAISS) with sparse lexical search (Okapi BM25) via Reciprocal Rank Fusion, reordered by `cross-encoder/ms-marco-MiniLM-L-6-v2`.
3. **LangGraph Agentic Loop**: Stateful reasoning graph featuring query intent analysis, coreference resolution, dynamic query rewriting on retries, context sufficiency evaluation, and anti-hallucination faithfulness checks.
4. **Conversational Memory**: Multi-turn message history buffers and coreference resolution for contextual follow-up questions.
5. **Document Summarization**: Grounded, structured summaries (executive summary, key points, main topics, important findings, conclusions, risks, action items) with chunk citations.
6. **Cross-Document Comparison**: Multi-document comparative analysis identifying similarities, differences, unique points, and factual discrepancies without arbitrary winner selection.
7. **Security & User Isolation**: Salted PBKDF2 password hashing, Bearer JWT access tokens, path traversal sanitization, and strict ownership scoping.
8. **High-Speed Redis Caching**: Cache-Aside pattern for non-conversational RAG queries with corpus-invalidation triggers, serving repeated queries in under 5ms.
9. **Observability & Health Probes**: End-to-end request correlation tracing (`X-Request-ID`), response timing (`X-Response-Time`), standardized error envelopes, and Kubernetes-style `/api/v1/health/live` & `/api/v1/health/ready` probes.
10. **Containerized Deployment**: Multi-stage Docker Compose topology with persistent volumes and Nginx reverse proxy.

---

## 🛠️ Verified Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite 6, Tailwind CSS, Lucide React, Axios, React Router |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, Pydantic-Settings, PyJWT, Python-Multipart |
| **AI / RAG / NLP** | LangGraph, LangChain Core, Sentence-Transformers (`all-MiniLM-L6-v2`), FAISS-CPU (`IndexFlatIP`), `rank-bm25`, Cross-Encoder (`ms-marco-MiniLM-L-6-v2`), PyPDF, python-docx |
| **Storage & Caching** | PostgreSQL 16 (Async SQLAlchemy / Psycopg), Redis 7, Disk FAISS Index Serialization |
| **DevOps & Infra** | Docker, Docker Compose, Nginx 1.27 Alpine |
| **Testing** | Pytest, Pytest-AsyncIO, HTTPX, TestClient (212 passing tests) |

---

## 📁 Repository Structure

```text
RAG/
├── backend/                  # FastAPI Application
│   ├── app/
│   │   ├── api/v1/           # REST Route Handlers (auth, documents, chat, conversations, search, health)
│   │   ├── cache/            # Redis cache service & key hashing
│   │   ├── conversation/     # Memory budgeting & conversation models
│   │   ├── core/             # Config, security, logging, exceptions, database
│   │   ├── embeddings/       # Hugging Face embeddings wrapper
│   │   ├── graph/            # LangGraph state, nodes, edges, compiled workflow
│   │   ├── ingestion/        # Document extractors & recursive chunker
│   │   ├── rag/              # Context builder, prompt builder, LLM service
│   │   ├── retrieval/        # Hybrid retriever, BM25, score fusion, reranker
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Auth, document, and intelligence services
│   │   └── vectorstore/      # FAISS vector store & chunk metadata store
│   ├── tests/                # 212 automated unit, integration, and security tests
│   ├── Dockerfile            # Python 3.11-slim container definition
│   └── requirements.txt      # Python dependencies
├── frontend/                 # React + Vite Dashboard
│   ├── src/
│   │   ├── components/       # Reusable UI, Layout, Chat, Documents, Summary, Compare
│   │   ├── context/          # AuthContext with token lifecycle
│   │   ├── pages/            # Login, Register, Dashboard, Documents, Chat, Summarize, Compare
│   │   └── services/         # Axios API client services
│   ├── Dockerfile            # Multi-stage Node builder + Nginx Alpine runner
│   ├── nginx.conf            # Nginx SPA routing & API reverse proxy
│   └── package.json
├── evaluation/               # RAG Quality & Performance Evaluation Framework
│   ├── datasets/             # Ground-truth benchmark dataset
│   ├── reports/              # Benchmark scorecards
│   └── run.py                # Standalone evaluation runner
├── docs/                     # Architecture, API design, security, and interview documentation
├── docker-compose.yml        # Multi-service container orchestration
├── .env.example              # Sample environment configuration
├── README.md
└── PHASES.md                 # Complete phase execution record (Phases 0–16)
```

---

## ⚡ Quick Start

### Option A: Running with Docker Compose (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/your-username/documind-ai.git
cd documind-ai

# 2. Copy environment template
cp .env.example .env

# 3. Build and run all services
docker compose up --build -d
```

- **Frontend Dashboard**: `http://localhost` (or `http://localhost:5173`)
- **Backend API & Swagger Docs**: `http://localhost:8000/docs`
- **System Health Overview**: `http://localhost:8000/api/v1/health`

```bash
# View logs
docker compose logs -f

# Teardown (preserves database and vector volumes)
docker compose down
```

---

### Option B: Running Locally

#### 1. Backend Setup

```bash
cd backend
python -m venv .venv

# Windows:
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

#### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

---

## 🧪 Testing & Quality Assurance

Run the complete backend test suite:

```bash
cd backend
python -m pytest backend/tests -v
```

*Results*: **212 / 212 passed (100%)** across authentication, security, vector search, hybrid retrieval, LangGraph, conversational memory, Redis caching, and observability.

Build the frontend production bundle:

```bash
cd frontend
npm run build
```

---

## 📚 Documentation Index

- [Final Architecture Specification](docs/final-architecture.md)
- [RAG Pipeline Deep Dive](docs/rag-pipeline.md)
- [LangGraph Agentic Workflow](docs/langgraph-workflow.md)
- [Data Storage & System Boundaries](docs/data-storage.md)
- [Database Schema & Relationships](docs/database-design.md)
- [REST API Reference](docs/api-reference.md)
- [Security Architecture & Threat Mitigation](docs/security.md)
- [RAG Evaluation Framework](docs/evaluation.md)
- [Caching & Performance Optimization](docs/caching.md)
- [Deployment & Operations Runbook](docs/deployment.md)
- [Troubleshooting Guide](docs/troubleshooting.md)
- [Live Product Demonstration Guide](docs/demo-guide.md)
- [Technical Interview Guide](docs/interview-guide.md)
- [Technical Interview Question Bank (35+ Q&A)](docs/interview-questions.md)
- [Engineering Design Decisions & Trade-Offs](docs/design-decisions.md)
- [Resume-Ready Descriptions](docs/resume-description.md)

---

## ⚖️ License

MIT License. See [LICENSE](LICENSE) for details.
