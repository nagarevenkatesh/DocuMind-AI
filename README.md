# 🧠 DocuMind AI

### 📚 Agentic RAG-Based Document Intelligence Platform

**DocuMind AI** is a full-stack AI application that allows users to upload documents and interact with them through conversational question answering.

It combines **document ingestion, semantic search, keyword retrieval, hybrid retrieval, reranking, and agentic RAG** to generate context-aware answers with supporting citations.

> 💡 Built to explore how modern RAG systems can combine multiple retrieval strategies with agent-based orchestration for document question answering.

---

## ✨ Features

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

---

## 🔎 Retrieval System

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

---

## 💬 Conversational Memory

DocuMind AI supports multi-turn conversations.

    User: What is the main objective?

    AI: The main objective is ...

    User: What challenges are mentioned?

    AI: The document mentions ...

    User: How can the second challenge be addressed?

    AI: Based on the document ...

Conversation history helps interpret follow-up questions while uploaded documents remain the primary evidence for document-based answers.

---

## 📄 Document Processing

Supported formats include:

* 📕 PDF
* 📘 DOCX
* 📄 TXT
* 📝 Markdown
* 📊 CSV

The document processing pipeline is:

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

---

## 📝 Summarization

DocuMind AI supports structured document summarization.

The system can extract information such as:

* 📌 Key points
* 📚 Main topics
* 🔎 Important findings
* ⚠️ Relevant risks
* 📝 Conclusions
* 📖 Supporting sources

---

## 🔄 Cross-Document Comparison

Multiple documents can be compared to identify:

* 🔗 Common information
* ⚖️ Differences
* 📌 Unique information
* 📊 Important variations

---

## 📊 RAG Evaluation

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

