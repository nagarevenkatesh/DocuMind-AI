# 🧠 DocuMind AI

### 📚 Agentic RAG-Based Document Intelligence Platform

**DocuMind AI** is a full-stack AI application that allows users to upload documents and interact with them through conversational question answering.

It combines **document ingestion, semantic search, keyword retrieval, hybrid retrieval, reranking, and agentic RAG** to generate context-aware answers with supporting citations.

> 💡 Built to explore how modern RAG systems can combine multiple retrieval strategies with agent-based orchestration for document question answering.

---

## ✨ Features

 HEAD
* 📄 **Multi-format Documents** — PDF, DOCX, TXT, Markdown and CSV
* 🔍 **Semantic Search** — Hugging Face embeddings with FAISS
* 🔤 **Keyword Search** — BM25-based retrieval
* 🔀 **Hybrid Retrieval** — Combines semantic and keyword results
* 🎯 **Reranking** — Cross-encoder based result reranking
* 🤖 **Agentic RAG** — LangGraph-based RAG workflow
* 💬 **Conversational Chat** — Multi-turn document conversations
* 📚 **Source Citations** — Retrieved document sources for answers
* 📝 **Document Summarization** — Generate structured summaries
* 🔄 **Document Comparison** — Compare information across documents
* 📊 **RAG Evaluation** — Retrieval and answer quality metrics
* ⚡ **Redis Caching** — Cache suitable repeated queries
* 🔐 **JWT Authentication** — Token-based authentication
* 🌐 **REST APIs** — FastAPI backend
* 💻 **Web Interface** — React-based frontend
* 📖 **API Documentation** — Swagger / OpenAPI
=======
**DocuMind AI** is an agentic Retrieval-Augmented Generation (RAG) platform built with **FastAPI**, **LangGraph**, **Hugging Face Embeddings**, **FAISS**, **BM25**, **PostgreSQL**, **Redis**, and **React 18 / Vite**. PostgreSQL is the source of truth for accounts, document/chunk metadata, and conversation/message history. Uploaded originals live in a persistent filesystem volume; FAISS and BM25 are rebuildable indexes.

The platform allows users to upload PDF, DOCX, TXT, Markdown, CSV, XLSX, PPTX, PNG, JPEG, and TIFF files, ask questions using a configurable OpenAI-compatible LLM, engage in multi-turn conversations, generate structured summaries, and compare owned documents. OCR is optional and requires `OCR_ENABLED=true` plus Tesseract. Citations are validated against the selected context and a conservative lexical support heuristic; this does not guarantee factual accuracy. Live PostgreSQL migration and restart verification remain pending as recorded in the audit.
5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

---

## 🔄 How It Works

                         📄 DOCUMENT
                              │
                              ▼
                     Document Ingestion
                              │
                              ▼
                  Text Extraction & Chunking
                              │
                              ▼
                  🤗 Hugging Face Embeddings
                              │
                              ▼
                    ┌─────────┴─────────┐
                    │                   │
                    ▼                   ▼
                  FAISS               BM25
             Semantic Search      Keyword Search
                    │                   │
                    └─────────┬─────────┘
                              ▼
                       Hybrid Retrieval
                              │
                              ▼
                         Reranking
                              │
                              ▼
                       Context Evaluation
                              │
                              ▼
                      Answer Generation
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
                Citations         Groundedness
                    │                   │
                    └─────────┬─────────┘
                              ▼
                       🎯 Final Answer

---

## 🤖 Agentic RAG

 HEAD
DocuMind AI uses **LangGraph** to orchestrate the RAG workflow.

    User Query
        ↓
    Query Analysis
        ↓
    Query Rewriting
        ↓
    Hybrid Retrieval
        ↓
    Result Fusion
        ↓
    Reranking
        ↓
    Context Evaluation
        ↓
    Answer Generation
        ↓
    Citation Building
        ↓
    Groundedness Check
        ↓
    Final Response

The workflow evaluates retrieved context and supports retry or fallback handling when the available context is insufficient.

1. **Multi-Format Ingestion**: PDF, DOCX, TXT, Markdown, CSV, XLSX, and PPTX parsers preserve page, row, sheet, slide, and table references. PNG/JPEG/TIFF require optional Tesseract OCR. Chunking respects page/sheet/slide blocks and carries provenance metadata.
2. **Hybrid Retrieval + Cross-Encoder Reranking**: Combines dense vector similarity (`all-MiniLM-L6-v2` + FAISS) with sparse lexical search (Okapi BM25) via Reciprocal Rank Fusion, reordered by `cross-encoder/ms-marco-MiniLM-L-6-v2`.
3. **Bounded LangGraph Workflow**: Typed state graph with deterministic query analysis, history-based follow-up resolution, heuristic context sufficiency evaluation, bounded retrieval retries, citation-anchor checks, and a lexical support heuristic. It is not an autonomous agent system or a guarantee against hallucinations.
4. **Conversational Memory**: Multi-turn message history buffers and coreference resolution for contextual follow-up questions.
5. **Document Summarization**: Configured LLM map/reduce summaries with citation checks, optional lexical section filtering, and concise/detailed modes. A visibly labelled extractive fallback is available when the provider is unavailable.
6. **Cross-Document Comparison**: LLM-backed comparison over chunked evidence from all selected documents. Provider-unavailable output is explicitly labelled; malformed or invalidly cited provider results fail closed.
7. **Security & User Isolation**: Salted PBKDF2 password hashing, Bearer JWT access tokens, path traversal sanitization, and strict ownership scoping.
8. **Redis Caching**: Optional Cache-Aside for non-conversational RAG queries with corpus-invalidation triggers. Latency depends on deployment and model/index configuration.
9. **Observability & Health Probes**: End-to-end request correlation tracing (`X-Request-ID`), response timing (`X-Response-Time`), standardized error envelopes, and Kubernetes-style `/api/v1/health/live` & `/api/v1/health/ready` probes.
10. **Containerized Deployment**: Multi-stage Docker Compose topology with persistent volumes and Nginx reverse proxy.
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

---

## 🔎 Retrieval System

 HEAD
### 🤗 Semantic Retrieval

Documents are converted into vector embeddings using:

    sentence-transformers/all-MiniLM-L6-v2

The embeddings are stored and searched using **FAISS**.

The current embedding configuration uses **384-dimensional vectors**.

### 🔤 Keyword Retrieval

**BM25** is used for keyword-based retrieval.

### 🔀 Hybrid Retrieval

Semantic and keyword results are combined before reranking.

    FAISS Semantic Search
              +
    BM25 Keyword Search
              ↓
         Result Fusion
              ↓
          Reranking

### 🎯 Reranking

Candidate results can be reranked using:

    cross-encoder/ms-marco-MiniLM-L-6-v2

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite 6, Tailwind CSS, Lucide React, Axios, React Router |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, Pydantic-Settings, PyJWT, Python-Multipart |
| **AI / RAG / NLP** | LangGraph, LangChain Core, Sentence-Transformers (`all-MiniLM-L6-v2`), FAISS-CPU (`IndexFlatIP`), `rank-bm25`, Cross-Encoder (`ms-marco-MiniLM-L-6-v2`), pypdf, pdfplumber, python-docx, openpyxl, python-pptx, Pillow, pytesseract |
| **Storage & Caching** | PostgreSQL 16 (Async SQLAlchemy / Psycopg), Redis 7, Disk FAISS Index Serialization |
| **DevOps & Infra** | Docker, Docker Compose, Nginx 1.31 Alpine (unprivileged container) |
| **Testing** | Pytest, Pytest-AsyncIO, HTTPX, TestClient; full cumulative suite and live PostgreSQL verification pending |
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

---

## 💬 Conversational Memory

 HEAD
DocuMind AI supports multi-turn conversations.

    User: What is the main objective?

    AI: The main objective is ...

    User: What challenges are mentioned?

    AI: The document mentions ...

    User: How can the second challenge be addressed?

    AI: Based on the document ...

Conversation history helps interpret follow-up questions while uploaded documents remain the primary evidence for document-based answers.

```text
RAG/
├── backend/                  # FastAPI Application
│   ├── alembic/              # PostgreSQL migration history
│   ├── app/core/models.py    # SQLAlchemy persistence models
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
│   ├── tests/                # Unit, API, security, and PostgreSQL integration tests
│   ├── Dockerfile            # Python 3.11-slim container definition
│   └── requirements.txt      # Python dependencies
├── frontend/                 # React + Vite Dashboard
│   ├── src/
│   │   ├── components/       # Reusable UI, Layout, Chat, Documents, Summary, Compare
│   │   ├── context/          # AuthContext with token lifecycle
│   │   ├── pages/            # Login, Register, Dashboard, Documents, Chat, Summarize, Compare
│   │   └── services/         # Axios API client services
│   ├── Dockerfile            # Multi-stage Node builder + unprivileged Nginx runner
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
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

---

## 📄 Document Processing

Supported formats include:

 HEAD
* 📕 PDF
* 📘 DOCX
* 📄 TXT
* 📝 Markdown
* 📊 CSV

```bash
# 1. Clone the repository
git clone https://github.com/nagarevenkatesh/DocuMind-AI.git
cd DocuMind-AI
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

The document processing pipeline is:

HEAD
    Document
       ↓
    Text Extraction
       ↓
    Cleaning
       ↓
    Chunking
       ↓
    Embedding Generation
       ↓
    FAISS / BM25 Indexing

# 3. Set POSTGRES_PASSWORD and JWT_SECRET_KEY in .env. Generate a JWT secret with:
python -c "import secrets; print(secrets.token_urlsafe(48))"

# 4. Configure a real LLM provider for the production Compose stack (for example LLM_PROVIDER=groq,
#    LLM_MODEL=<provider model>, LLM_API_KEY=<secret> in .env).

# 5. Validate and start the stack (Compose migrates PostgreSQL before API startup)
docker compose config --quiet
docker compose up --build -d
```

`LLM_PROVIDER=none` is suitable for local inspection and returns a visibly labelled extractive fallback when evidence exists. Production and staging reject `none` and `mock`. Supported OpenAI-compatible provider values are `openai`, `groq`, `ollama`, and `custom`; configure `LLM_MODEL`, `LLM_API_KEY` where required, and `LLM_BASE_URL` for custom endpoints. API keys stay in the backend environment. Retry count, timeout, context-token estimate, and maximum output tokens are configurable with the `LLM_*` settings in `.env.example`.

Use a URL-safe `POSTGRES_PASSWORD` because Compose assembles the PostgreSQL connection URL from this value. `docker compose down` keeps database, upload, and FAISS volumes; avoid `down -v` unless deleting stored data is intended.

### Document processing notes

PDF, DOCX, TXT, Markdown, CSV, XLSX, and PPTX extraction is enabled by the backend parser packages. XLSX and PPTX preserve sheet/slide boundaries; PDF extraction optionally adds tables via pdfplumber. PNG, JPEG, and TIFF uploads, and scanned PDF pages, use local Tesseract OCR only when `OCR_ENABLED=true`. The Docker image includes Tesseract English; local installations need the Tesseract executable and language data installed separately. Configure `OCR_TESSERACT_LANG`, `OCR_TESSERACT_PSM`, and `OCR_TIMEOUT_SECONDS` in `.env`. OCR confidence is Tesseract's own estimate and is not a validated accuracy metric. The API currently processes each file synchronously; durable queued jobs and stage-by-stage progress are not yet available.

Every upload is SHA-256 fingerprinted. Re-uploading identical bytes to the same account returns HTTP 409. A changed upload with the same filename is stored as the next linked version; it does not overwrite the previous source. Failed indexing can be retried from the preserved original using `POST /api/v1/documents/{document_id}/retry`.

- **Frontend Dashboard**: `http://127.0.0.1:8080`
- **Backend API & Swagger Docs**: `http://127.0.0.1:8000/docs` (loopback only)
- **Readiness**: `http://127.0.0.1:8000/api/v1/health/ready`

```bash
# View logs
docker compose logs -f

# Teardown (preserves database and vector volumes)
docker compose down
```
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

Redis is optional and disabled in the default stack. Enable it with `REDIS_ENABLED=true` and `docker compose --profile cache up --build -d`; it is a disposable cache. PostgreSQL and Redis ports are not published. Frontend and backend host ports bind to loopback; use a TLS terminating host ingress/reverse proxy for remote access. The API runs one worker because FAISS/BM25 synchronization and authenticated request limits are process-local. See [deployment](docs/deployment.md) and [backup and restore](docs/backup-and-restore.md). This Compose stack has not been deployed or production verified; live PostgreSQL migration/restart checks remain pending.

---

## 📝 Summarization

DocuMind AI supports structured document summarization.

The system can extract information such as:

 HEAD
* 📌 Key points
* 📚 Main topics
* 🔎 Important findings
* ⚠️ Relevant risks
* 📝 Conclusions
* 📖 Supporting sources

# Windows:
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements-dev.txt
# Copy the root sample to backend/.env, then set DATABASE_URL and development CORS origins:
# Windows: Copy-Item ..\.env.example .env
# Linux/macOS: cp ../.env.example .env
# Example CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
# Keep ENVIRONMENT=development and set LLM_PROVIDER=none for the explicitly labelled extractive fallback.
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

#### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

---

## 🔄 Cross-Document Comparison

 HEAD
Multiple documents can be compared to identify:

* 🔗 Common information
* ⚖️ Differences
* 📌 Unique information
* 📊 Important variations

Run the backend suite against a dedicated, migrated PostgreSQL database whose name contains `test`:

```bash
cd backend
export TEST_DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/documind_test"  # PowerShell: $env:TEST_DATABASE_URL=...
alembic upgrade head
python -m pytest tests -v
```

The test fixture refuses non-PostgreSQL URLs and database names without `test`, then clears test rows using foreign-key cascades before and after each test. Do not point this variable to a development or production database.

Build the frontend production bundle:

```bash
cd frontend
npm run build
```
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

---

## 📊 RAG Evaluation

 HEAD
DocuMind AI includes an evaluation layer for measuring retrieval and generation quality.

### 🔍 Retrieval Metrics

* Precision@K
* Recall@K
* MRR
* Hit Rate@K

### 🤖 Generation Metrics

* Context Relevance
* Answer Relevance
* Groundedness / Faithfulness
* Citation Quality
* Abstention Handling

### ⚡ Performance Metrics

* Mean Latency
* P50 Latency
* P95 Latency

Evaluation resources are available in:

    evaluation/

### Persistence and recovery

- PostgreSQL stores user accounts, document ownership/status/extracted text, chunks and provenance, conversations, and messages. Requests fail with a controlled service error if PostgreSQL is unavailable; there is no memory-only fallback.
- Uploaded originals are stored under `UPLOAD_STORAGE_DIR` (`/app/data/uploads` in Compose) on named volume `backend_upload_data`. Back up this volume and PostgreSQL together.
- FAISS and BM25 are derived indexes rebuilt at startup from processed PostgreSQL chunks. They are not part of the PostgreSQL transaction. Compose uses one API worker because index locking is process local.
- Apply migrations with `cd backend && alembic upgrade head`. Compose has a one-shot `migrate` service and does not reset database data. Back up before production migration and review migration changes first.
- Example backup: `pg_dump --format=custom --file=documind.dump "$DATABASE_URL"`. Example restore into a prepared target: `pg_restore --dbname="$DATABASE_URL" documind.dump`. Validate the restored database and upload volume before switching the application.

[Final Architecture Specification](docs/final-architecture.md)
[RAG Pipeline Deep Dive](docs/rag-pipeline.md)
[LangGraph Agentic Workflow](docs/langgraph-workflow.md)
[Data Storage & System Boundaries](docs/data-storage.md)
[Database Schema & Relationships](docs/database-design.md)
[REST API Reference](docs/api-reference.md)
[Security Architecture & Threat Mitigation](docs/security.md)
[RAG Evaluation Framework](docs/evaluation.md)
[Caching & Performance Optimization](docs/caching.md)
 [Deployment & Operations Runbook](docs/deployment.md)
 [Backup & Restore Runbook](docs/backup-and-restore.md)
 [Observability & Health Checks](docs/observability.md)
 [Troubleshooting Guide](docs/troubleshooting.md)
 [Live Product Demonstration Guide](docs/demo-guide.md)
 [Technical Interview Guide](docs/interview-guide.md)
 [Technical Interview Question Bank (35+ Q&A)](docs/interview-questions.md)
 [Engineering Design Decisions & Trade-Offs](docs/design-decisions.md)
 [Resume-Ready Descriptions](docs/resume-description.md)
 5bd8c28 (Upgrade DocuMind AI with production-ready deployment and security)

---

## ⚡ Redis Caching

Redis is used for suitable repeated non-conversational queries.

    User Query
        ↓
     Redis Cache
        │
        ├── HIT  → Cached Response
        │
        └── MISS → RAG Pipeline
                        ↓
                   Store Result

Conversational queries can bypass caching because conversation history may affect query meaning.

---

## 🔐 Authentication

DocuMind AI includes JWT-based authentication.

    User
      │
      ▼
    Login / Register
      │
      ▼
    Authentication
      │
      ▼
    JWT Token
      │
      ▼
    Authenticated API Requests

Passwords are stored using password hashing rather than plain text.

---

## 🛠️ Tech Stack

### 🤖 AI / RAG

* 🐍 Python
* 🤗 Hugging Face
* 🧠 Sentence Transformers
* 🔎 FAISS
* 🔤 BM25
* 🎯 Cross-Encoder
* 🕸️ LangGraph
* 📚 Retrieval-Augmented Generation

### ⚙️ Backend

* 🚀 FastAPI
* ✅ Pydantic
* 🗄️ SQLAlchemy
* 🐘 PostgreSQL infrastructure
* 🔐 JWT Authentication
* ⚡ Redis
* 🔄 Uvicorn

### 💻 Frontend

* ⚛️ React
* ⚡ Vite
* 🎨 Tailwind CSS
* 🧭 React Router
* 📡 Axios
* 🖼️ Lucide Icons

### 🔧 Development & Testing

* 🧪 Pytest
* 🐳 Docker
* 🔄 Git
* 🐙 GitHub

---

## 📁 Project Structure

    DocuMind-AI/
    │
    ├── 🧩 backend/
    │   ├── app/
    │   │   ├── api/
    │   │   ├── cache/
    │   │   ├── conversation/
    │   │   ├── core/
    │   │   ├── embeddings/
    │   │   ├── evaluation/
    │   │   ├── graph/
    │   │   ├── ingestion/
    │   │   ├── rag/
    │   │   ├── retrieval/
    │   │   └── services/
    │   │
    │   └── tests/
    │
    ├── 💻 frontend/
    │   └── src/
    │       ├── components/
    │       ├── pages/
    │       ├── services/
    │       └── hooks/
    │
    ├── 📊 evaluation/
    ├── 📚 docs/
    ├── 🐳 docker-compose.yml
    ├── ⚙️ .env.example
    ├── 📋 PHASES.md
    └── 📖 README.md

---

## 🚀 Getting Started

### 1️⃣ Clone the Repository

    git clone https://github.com/nagarevenkatesh/DocuMind-AI.git
    cd DocuMind-AI

### 2️⃣ Backend Setup

Create a virtual environment:

    python -m venv venv

Activate it on Windows:

    .\venv\Scripts\Activate.ps1

Install dependencies:

    pip install -r backend/requirements.txt

Start the backend:

    cd backend
    python -m uvicorn app.main:app --reload

Backend:

    http://127.0.0.1:8000

Swagger API documentation:

    http://127.0.0.1:8000/docs

### 3️⃣ Frontend Setup

Open another terminal:

    cd frontend
    npm install
    npm run dev

Vite will display the frontend URL in the terminal.

---

## 🧪 Testing

Run the test suite:

    python -m pytest backend/tests -q

Tests cover areas including:

* 🔌 API functionality
* 📄 Document processing
* 🔎 Retrieval
* 🤖 RAG workflows
* 💬 Conversations
* 📊 Evaluation
* ⚡ Caching
* 🔐 Authentication

---

## 🐳 Docker

Docker configuration is included for running the project using containers.

    docker compose up --build

Stop the containers:

    docker compose down

---

## 🔐 Security

The project includes security-related functionality such as:

* 🔐 JWT-based authentication
* 🔑 Password hashing
* 📁 File validation
* 🛡️ Path traversal protection
* 📦 Upload restrictions
* ⚙️ Environment-based configuration

> ⚠️ Never commit `.env` files or API credentials to GitHub.

---

## ⚠️ Current Limitations

DocuMind AI is an ongoing project.

The current implementation uses a combination of **in-memory/file-based persistence and FAISS/JSON storage** for parts of the application, while PostgreSQL and SQLAlchemy infrastructure are also included.

Some areas can be further strengthened for production use, particularly:

* Complete PostgreSQL persistence
* Resource-level authorization
* Production-scale vector storage
* Advanced monitoring and observability

---

## 📈 Future Improvements

* 🗄️ Complete PostgreSQL persistence
* 🔐 Stronger resource-level authorization
* 📡 Streaming responses
* ⚙️ Background document processing
* 📊 Advanced observability
* ☁️ Cloud deployment
* 📦 Scalable vector storage
* ⚡ Production performance optimization
* 👥 Multi-user production scaling

---

## 🎓 What I Learned

Building DocuMind AI helped me understand how a complete RAG application works beyond basic vector search.

Key areas include:

* RAG architecture
* Embeddings and vector search
* Hybrid retrieval
* Reranking
* Agentic workflows
* LangGraph
* Conversational memory
* FastAPI
* React
* Redis
* Authentication
* RAG evaluation
* Docker and testing

---

## 💼 Interview Summary

> **DocuMind AI is an agentic RAG-based document intelligence platform. I implemented multi-format document ingestion, Hugging Face embeddings, FAISS semantic retrieval, BM25 keyword retrieval, hybrid retrieval, reranking, and a LangGraph-based workflow for query processing, context evaluation, answer generation, citations, and groundedness checking. The system is exposed through FastAPI and integrated with a React frontend, with Redis used for suitable query caching.**

---

## 👨‍💻 Author

### **Venkatesh Mahesh Nagare**



---

