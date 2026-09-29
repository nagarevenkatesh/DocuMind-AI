# 🧠 DocuMind AI

### Agentic RAG-Based Document Intelligence Platform

DocuMind AI is a document question-answering platform that helps users
interact with their documents using an AI-powered retrieval pipeline.

Instead of sending an entire document to an LLM, DocuMind first finds the
most relevant pieces of information and uses them as context for generating
an answer. This makes the system more focused on the uploaded documents and
allows answers to be traced back to their sources.

The project combines semantic search, keyword search, reranking, agentic
workflow orchestration, conversational memory, and citation generation into
one end-to-end application.

---

## ✨ What DocuMind AI Does

- 📄 Upload and process documents such as PDF, DOCX, TXT, MD and CSV
- 🔎 Search documents using both semantic and keyword retrieval
- 🤖 Generate answers using a RAG pipeline
- 🧩 Use LangGraph to coordinate multi-step retrieval and reasoning
- 💬 Maintain context across conversations
- 📚 Show document/page-level citations for retrieved information
- 📝 Generate document summaries
- 🔀 Compare information across multiple documents
- 📊 Evaluate retrieval and answer quality using RAG-specific metrics
- ⚡ Cache repeated queries using Redis
- 🔐 Provide JWT-based authentication

---

## 🧠 How the AI Pipeline Works

The core of DocuMind AI is not a simple
"upload → ask LLM → get answer" workflow.

A typical question goes through several stages:

```text
User Question
      │
      ▼
Query Analysis
      │
      ▼
Query Rewriting
      │
      ▼
 ┌───────────────┐
 │ Hybrid Search │
 └───────┬───────┘
         │
    ┌────┴─────┐
    ▼          ▼
 Semantic     Keyword
  Search       Search
  (FAISS)      (BM25)
    │          │
    └────┬─────┘
         ▼
   Result Fusion
         │
         ▼
     Reranking
   (Cross-Encoder)
         │
         ▼
 Context Evaluation
         │
         ▼
 Answer Generation
         │
         ▼
 Citation Building
         │
         ▼
 Groundedness Check
         │
         ▼
      Response
