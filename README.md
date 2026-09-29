# 🧠 DocuMind AI

### Agentic RAG-Based Document Intelligence Platform

DocuMind AI is a full-stack document intelligence application that lets users
upload documents, ask questions about them, continue conversations, generate
summaries, and compare information across documents.

The main idea behind the project is simple:

> Instead of asking an LLM to answer from its general knowledge, first retrieve
> the relevant information from the user's documents and then use that context
> to generate the response.

I built DocuMind AI to understand what happens behind a practical
Retrieval-Augmented Generation (RAG) system rather than creating just another
chat interface.

The project combines document processing, embeddings, vector search, keyword
search, hybrid retrieval, reranking, LangGraph-based orchestration,
conversation memory, citations, evaluation, caching, and a React frontend
into one application.

---

## 📌 Table of Contents

- [Overview](#-overview)
- [Why I Built This](#-why-i-built-this)
- [Problem](#-problem)
- [Solution](#-solution)
- [Key Features](#-key-features)
- [How the System Works](#-how-the-system-works)
- [Document Processing Pipeline](#-document-processing-pipeline)
- [RAG Pipeline](#-rag-pipeline)
- [Hybrid Retrieval](#-hybrid-retrieval)
- [Reranking](#-reranking)
- [Agentic RAG with LangGraph](#-agentic-rag-with-langgraph)
- [Citations and Grounded Responses](#-citations-and-grounded-responses)
- [Conversational Memory](#-conversational-memory)
- [Summarization and Document Comparison](#-summarization-and-document-comparison)
- [RAG Evaluation](#-rag-evaluation)
- [Caching and Performance](#-caching-and-performance)
- [System Architecture](#-system-architecture)
- [Technology Stack](#-technology-stack)
- [Project Structure](#-project-structure)
- [API Overview](#-api-overview)
- [Environment Configuration](#-environment-configuration)
- [Running Locally](#-running-locally)
- [Testing](#-testing)
- [Evaluation](#-evaluation-1)
- [Engineering Decisions](#-engineering-decisions)
- [Current Limitations](#-current-limitations)
- [Future Improvements](#-future-improvements)
- [Development Phases](#-development-phases)
- [What I Learned](#-what-i-learned)
- [Project Information](#-project-information)

---

# 🔎 Overview

DocuMind AI is designed around a document-first AI workflow.

A user can upload documents and interact with them through a conversational
interface. Behind the interface, the application processes the documents,
creates searchable representations, retrieves relevant content for each
question, reranks the retrieved results, and generates a response using the
selected context.

The system does not depend on a single retrieval technique.

It combines:

- Semantic retrieval using embeddings and FAISS
- Keyword retrieval using BM25
- Hybrid result fusion
- Cross-encoder reranking
- Agentic workflow orchestration with LangGraph
- Context evaluation
- Citation generation
- Groundedness checking
- Conversational context
- RAG-specific evaluation

The frontend provides the user-facing experience while FastAPI handles the
backend APIs and the AI/RAG pipeline.

---

# 💡 Why I Built This

I wanted to build a project where I could understand the complete lifecycle
of an AI application.

A basic chatbot is relatively easy to build:

```text
Question → LLM → Answer
