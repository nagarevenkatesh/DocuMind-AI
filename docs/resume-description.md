# DocuMind AI — Resume-Ready Descriptions & Talking Points

Use these as draft descriptions only. Verify every claim against the current checkout before publishing. PostgreSQL live verification is pending; do not claim production readiness or measured latency from this audit.

---

## 1. One-Line Project Summary
> **DocuMind AI**: A document intelligence prototype built with FastAPI, React, PostgreSQL persistence code, LangGraph, FAISS, BM25 hybrid retrieval, and configurable LLM generation with source-anchor checks.

---

## 2. Two-Line Summary
> **DocuMind AI — Agentic RAG Document Intelligence Platform**
> Built a multi-format document Q&A system combining FAISS and BM25 retrieval with Cross-Encoder reranking, a bounded LangGraph workflow, configurable LLM generation, and citation provenance/lexical checks.

---

## 3. Resume Bullet Points (Select 3 for your Resume)

- **Engineered an Agentic RAG Pipeline using LangGraph & FastAPI**, implementing hybrid retrieval (FAISS dense vectors + BM25 keyword matching) and Cross-Encoder reranking (`ms-marco-MiniLM-L-6-v2`) to achieve high-precision context assembly across multi-page PDF, DOCX, TXT, and CSV documents.
- **Implemented a bounded retrieval workflow** with deterministic follow-up query resolution, heuristic evidence checks, authorized source anchors, and capped retrieval retries.
- **Integrated configurable LLM-backed chat and document intelligence** with bounded provider retries, context limits, structured-output validation, and explicitly labelled extractive fallback behavior.
- **Implemented PostgreSQL persistence and ownership checks** for accounts, documents, chunks, conversations, and messages; live migration/restart verification is still required before claiming durable production behavior.

---

## 4. Technical Skills Keywords for Resume

- **Languages & Frameworks**: Python 3.11+, JavaScript (ES2022), FastAPI, React 18, Vite, Tailwind CSS, SQLAlchemy (Async), Pydantic v2.
- **AI & RAG Engineering**: LangGraph, LangChain, FAISS, Sentence-Transformers (`all-MiniLM-L6-v2`), BM25 (`rank-bm25`), Cross-Encoders, RAG Evaluation (MRR, Precision@K, Faithfulness), Prompt Engineering.
- **Storage & Caching**: PostgreSQL, Redis, Disk Serialization.
- **DevOps & Infrastructure**: Docker, Docker Compose, Nginx, Pytest, AsyncIO, REST APIs, JWT Authentication, Request Tracing.
