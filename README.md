# 🧠 DocuMind AI

### Agentic RAG-Based Document Intelligence Platform

> A full-stack AI application for chatting with documents using hybrid retrieval, reranking, and agentic RAG.

---

## 📌 Overview

**DocuMind AI** allows users to upload documents and ask questions about their content through a conversational AI interface.

Instead of directly asking an LLM to answer a question, the system first retrieves relevant information from the uploaded documents and then generates an answer using that context.

The project combines **semantic search, keyword search, reranking, LangGraph orchestration, citations, conversational memory, and RAG evaluation** into one application.

---

## ✨ Features

- 📄 PDF, DOCX, TXT, Markdown and CSV document ingestion
- 🔎 Semantic search using FAISS
- 🔤 Keyword search using BM25
- 🔀 Hybrid retrieval and result fusion
- 🎯 Cross-encoder reranking
- 🤖 Agentic RAG using LangGraph
- 💬 Multi-turn conversational memory
- 📚 Source and citation generation
- 📝 Document summarization
- 🔄 Cross-document comparison
- 📊 RAG evaluation
- ⚡ Redis query caching
- 🔐 JWT authentication
- 🌐 React + FastAPI architecture
- 🐳 Docker configuration

---

## 🧠 Architecture

```text
                     USER
                       │
                       ▼
                React Frontend
                       │
                       ▼
                 FastAPI API
                       │
          ┌────────────┴────────────┐
          │                         │
          ▼                         ▼
   Document Ingestion          User Query
          │                         │
          ▼                         ▼
      Chunking              Query Processing
          │                         │
          ▼                 ┌───────┴───────┐
     Embeddings             ▼               ▼
          │               FAISS           BM25
          ▼                 │               │
        FAISS               └───────┬───────┘
                                    ▼
                              Hybrid Fusion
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
                           ┌────────┴────────┐
                           ▼                 ▼
                       Citations       Groundedness
                           │                 │
                           └────────┬────────┘
                                    ▼
                              Final Answer

🔄 RAG Pipeline
Document
   ↓
Text Extraction
   ↓
Cleaning & Chunking
   ↓
Hugging Face Embeddings
   ↓
FAISS + BM25
   ↓
Hybrid Retrieval
   ↓
Reranking
   ↓
Context Evaluation
   ↓
Answer Generation
   ↓
Citations + Groundedness Check
   ↓
Final Response

🤖 Agentic RAG

LangGraph is used to orchestrate the RAG workflow.

The workflow includes:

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

🛠️ Tech Stack
Layer	Technologies
Frontend	React, Vite, Tailwind CSS
Backend	Python, FastAPI, Uvicorn
RAG	LangGraph, Retrieval-Augmented Generation
Embeddings	Hugging Face, Sentence Transformers
Vector Search	FAISS
Keyword Search	BM25
Reranking	Cross-Encoder
Database Layer	PostgreSQL, SQLAlchemy
Cache	Redis
Authentication	JWT
Testing	Pytest
DevOps	Docker, Docker Compose
Version Control	Git, GitHub

📁 Project Structure
DocuMind-AI/
│
├── backend/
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
├── frontend/
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── services/
│       └── hooks/
│
├── docs/
├── evaluation/
├── .env.example
├── docker-compose.yml
├── PHASES.md
└── README.md
