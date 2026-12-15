# 🧠 DocuMind AI

### Agentic RAG-Based Document Intelligence Platform

DocuMind AI is a full-stack AI-powered document intelligence platform that allows users to upload documents and interact with them through conversational question answering.

It combines document ingestion, semantic search, keyword retrieval, hybrid retrieval, reranking, and agentic RAG to generate context-aware answers with supporting citations.

---

## ✨ Features

- 📄 **Multi-Format Document Processing** — PDF, DOCX, TXT, Markdown, CSV, XLSX, PPTX, and image formats with optional OCR.
- 🔍 **Semantic Search** — Hugging Face embeddings with FAISS.
- 🔤 **Keyword Search** — BM25-based retrieval.
- 🔀 **Hybrid Retrieval** — Combines semantic and keyword search.
- 🎯 **Reranking** — Cross-encoder-based result reranking.
- 🤖 **Agentic RAG** — LangGraph-based workflow orchestration.
- 💬 **Conversational Chat** — Multi-turn document conversations.
- 📚 **Source Citations** — Supporting document references.
- 📝 **Document Summarization** — Structured document summaries.
- 🔄 **Document Comparison** — Compare information across multiple documents.
- 📊 **RAG Evaluation** — Retrieval and answer quality metrics.
- ⚡ **Redis Caching** — Optional caching for suitable repeated queries.
- 🔐 **JWT Authentication** — Token-based user authentication.
- 🌐 **REST APIs** — FastAPI backend.
- 💻 **Web Interface** — React-based frontend.
- 🐳 **Docker Deployment** — Containerized application setup.

---

## 🔄 How It Works

1. User uploads a document.
2. The ingestion pipeline extracts document text.
3. Extracted text is cleaned and divided into chunks.
4. Hugging Face generates embeddings.
5. FAISS performs semantic retrieval.
6. BM25 performs keyword retrieval.
7. Hybrid retrieval combines the results.
8. A cross-encoder reranks the retrieved chunks.
9. LangGraph orchestrates context evaluation and answer generation.
10. The system generates a response with supporting citations.

---

## 🤖 Agentic RAG Workflow

DocuMind AI uses LangGraph to orchestrate its retrieval-augmented generation workflow.

```text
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
```

The workflow supports bounded retrieval retries and fallback handling when the available context is insufficient.

---

## 🔎 Retrieval System

### Semantic Retrieval

Documents are converted into vector embeddings using:

`sentence-transformers/all-MiniLM-L6-v2`

The embeddings are stored and searched using FAISS.

The embedding configuration uses 384-dimensional vectors.

### Keyword Retrieval

BM25 (Okapi BM25) is used for keyword-based document retrieval.

### Hybrid Retrieval

Semantic and keyword retrieval results are combined using Reciprocal Rank Fusion.

### Reranking

Candidate results can be reranked using:

`cross-encoder/ms-marco-MiniLM-L-6-v2`

This improves the ordering of retrieved document chunks before answer generation.

---

## 🧠 Core Components

1. **Multi-Format Ingestion:** Extracts text from supported document formats while preserving relevant page, row, sheet, and slide references.
2. **Hybrid Retrieval:** Combines FAISS vector search and BM25 keyword search.
3. **Cross-Encoder Reranking:** Reorders retrieved chunks based on query relevance.
4. **LangGraph Workflow:** Coordinates query analysis, retrieval, context evaluation, and answer generation.
5. **Conversational Memory:** Uses conversation history to interpret follow-up questions.
6. **Document Summarization:** Generates structured summaries with supporting citations and a labelled extractive fallback.
7. **Cross-Document Comparison:** Compares information across selected documents.
8. **Security and User Isolation:** Includes password hashing, JWT authentication, file validation, and ownership checks.
9. **Redis Caching:** Supports optional caching for suitable non-conversational queries.
10. **Observability:** Includes request correlation IDs, response timing, standardized errors, and health probes.

---

## 🏗️ System Architecture

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, Axios, React Router |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| AI / RAG | LangGraph, LangChain Core, Hugging Face |
| Embeddings | Sentence Transformers |
| Vector Search | FAISS |
| Keyword Search | BM25 |
| Reranking | Cross-Encoder |
| Database | PostgreSQL, SQLAlchemy, Psycopg |
| Caching | Redis |
| Authentication | JWT |
| Document Processing | pypdf, pdfplumber, python-docx, openpyxl, python-pptx |
| OCR | Tesseract (optional) |
| Testing | Pytest, HTTPX |
| Deployment | Docker, Docker Compose, Nginx |

---

## 📁 Project Structure

```text
DocuMind-AI/
│
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── api/                 # REST API endpoints
│   │   ├── cache/               # Redis caching
│   │   ├── conversation/        # Conversation management
│   │   ├── core/                # Configuration and security
│   │   ├── embeddings/          # Embedding generation
│   │   ├── evaluation/          # Evaluation components
│   │   ├── graph/               # LangGraph workflow
│   │   ├── ingestion/           # Document extraction and chunking
│   │   ├── rag/                 # RAG services
│   │   ├── retrieval/           # Hybrid retrieval and reranking
│   │   ├── schemas/             # Request and response schemas
│   │   ├── services/            # Application services
│   │   └── vectorstore/         # FAISS vector storage
│   ├── tests/                   # Backend tests
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/          # Reusable UI components
│   │   ├── context/             # Authentication context
│   │   ├── pages/               # Application pages
│   │   └── services/            # API services
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
│
├── evaluation/
│   ├── datasets/                # Evaluation datasets
│   ├── reports/                 # Benchmark reports
│   └── run.py
│
├── .github/
│   └── workflows/               # CI workflows
│
├── docker-compose.yml
├── .env.example
├── PHASES.md
└── README.md
```

---

## 📄 Document Processing

Supported formats:

- PDF
- DOCX
- TXT
- Markdown
- CSV
- XLSX
- PPTX
- PNG
- JPEG
- TIFF

Image extraction and scanned PDF OCR require optional Tesseract configuration.

The document processing pipeline:

```text
Document Upload
      ↓
Text Extraction
      ↓
Text Cleaning
      ↓
Chunking
      ↓
Embedding Generation
      ↓
FAISS / BM25 Indexing
```

---

## 💬 Conversational Memory

DocuMind AI supports multi-turn conversations.

Example:

```text
User: What is the main objective?

AI: The main objective is ...

User: What challenges are mentioned?

AI: The document mentions ...

User: How can the second challenge be addressed?

AI: Based on the document ...
```

Conversation history helps interpret follow-up questions while uploaded documents remain the primary evidence for document-based answers.

---

## 📝 Document Summarization

The platform supports structured document summarization.

It can generate:

- Key points
- Main topics
- Important findings
- Relevant risks
- Conclusions
- Supporting sources

---

## 🔄 Cross-Document Comparison

Multiple documents can be compared to identify:

- Common information
- Differences
- Unique information
- Important variations

---

## 📊 RAG Evaluation

DocuMind AI includes an evaluation layer for measuring retrieval and generation quality.

### Retrieval Metrics
- Precision@K
- Recall@K
- Mean Reciprocal Rank (MRR)
- Hit Rate@K

### Generation Metrics
- Context Relevance
- Answer Relevance
- Groundedness / Faithfulness
- Citation Quality
- Abstention Handling

### Performance Metrics
- Mean Latency
- P50 Latency
- P95 Latency

---

## ⚡ Redis Caching

Redis supports caching for suitable repeated non-conversational queries.

```text
User Query
    ↓
Redis Cache
    │
    ├── HIT  → Cached Response
    │
    └── MISS → RAG Pipeline
                    ↓
               Store Result
```

Conversational queries may bypass caching because conversation history can affect query meaning.

---

## 🔐 Authentication and Security

The application includes:

- JWT-based authentication.
- Password hashing.
- File validation.
- Path traversal protection.
- Upload restrictions.
- User ownership checks.
- Environment-based configuration.

Never commit `.env` files or API credentials to GitHub.

---

## 🗄️ Persistence and Recovery

- PostgreSQL stores account, document, chunk, and conversation data.
- Uploaded originals are stored in persistent filesystem storage.
- FAISS and BM25 indexes are derived from processed document data and can be rebuilt.
- Redis is optional and used as a disposable cache.
- Database migrations are managed through Alembic.

Back up PostgreSQL and uploaded document storage together.

---

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/nagarevenkatesh/DocuMind-AI.git
cd DocuMind-AI
```

### 2. Configure Environment Variables

Copy the sample environment file:

**Windows PowerShell:**

```powershell
Copy-Item .env.example backend/.env
```

Configure the required database, JWT, CORS, and LLM settings in `backend/.env`.

Generate a secure JWT secret:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

For an actual LLM-powered deployment, configure a supported provider such as Groq and supply its model and API key through environment variables.

Never hardcode API keys in source code.

### 3. Start with Docker

Validate the Compose configuration:

```bash
docker compose config --quiet
```

Build and start the application:

```bash
docker compose up --build -d
```

View application logs:

```bash
docker compose logs -f
```

Stop the application:

```bash
docker compose down
```

The normal `docker compose down` command preserves named volumes. Avoid `docker compose down -v` unless you intentionally want to delete persistent data.

### 4. Access the Application

- **Frontend Dashboard:** `http://127.0.0.1:8080`
- **Backend API:** `http://127.0.0.1:8000`
- **Swagger API Documentation:** `http://127.0.0.1:8000/docs`
- **Readiness Probe:** `http://127.0.0.1:8000/api/v1/health/ready`

---

## 🧪 Testing

Run backend tests against a dedicated PostgreSQL test database.

```powershell
cd backend
$env:TEST_DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/documind_test"
alembic upgrade head
python -m pytest tests -v
```

**Important:** Use a dedicated database whose name contains `test`. Never point the test database variable to development or production data.

Build the frontend:

```bash
cd frontend
npm ci
npm run build
```

The automated CI workflow checks backend tests, frontend dependencies and production builds, and Docker Compose image builds.

---

## ⚠️ Current Limitations

DocuMind AI is an evolving project. Some areas still require further production validation:

- Production deployment and operational monitoring.
- Large-scale document processing.
- Background job queues and stage-by-stage processing progress.
- Distributed vector indexing and multi-worker synchronization.
- Extended performance and load testing.
- Further strengthening of authentication and authorization.

Citations and groundedness checks improve answer traceability but do not guarantee factual accuracy.

---

## 📈 Future Improvements

- Streaming responses.
- Background document processing.
- Advanced monitoring and observability.
- Cloud deployment.
- Scalable vector storage.
- Production performance optimization.
- Multi-user production scaling.

---

## 🎓 What I Learned

Building DocuMind AI helped me understand how a complete RAG application works beyond basic vector search.

Key areas include:

- Retrieval-Augmented Generation.
- Embeddings and vector search.
- Hybrid retrieval.
- Reranking.
- Agentic workflows with LangGraph.
- Conversational memory.
- FastAPI backend development.
- React frontend development.
- PostgreSQL and Redis.
- Authentication and application security.
- RAG evaluation.
- Docker and automated testing.

---

## 👨‍💻 Author

**Venkatesh Mahesh Nagare**

Computer Science & Engineering

GitHub: [nagarevenkatesh](https://github.com/nagarevenkatesh)
