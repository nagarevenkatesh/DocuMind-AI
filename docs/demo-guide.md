# DocuMind AI — Live Product Demonstration Guide

This guide outlines an end-to-end, structured live demo flow suitable for technical interviews, product walkthroughs, and engineering reviews.

---

## 🎬 Demo Workflow (10 Steps)

```text
Step 1: System Health Probe
  ↓
Step 2: User Authentication & JWT Issuance
  ↓
Step 3: Document Ingestion & Chunk Inspection
  ↓
Step 4: Factual RAG Document Question-Answering
  ↓
Step 5: Verifying Citation Attributions
  ↓
Step 6: Multi-Turn Conversational Memory & Coreference
  ↓
Step 7: Insufficient Evidence & Anti-Hallucination Fallback
  ↓
Step 8: Grounded Document Summarization
  ↓
Step 9: Cross-Document Comparison & Conflict Detection
  ↓
Step 10: Redis Caching Acceleration (<5ms Response)
```

---

## Detailed Step-by-Step Script

### Step 1: Verify System Health
- **Action**: Open browser or run `curl http://localhost:8000/api/v1/health`
- **Talking Point**: *"DocuMind provides production health probes reporting the real-time status of the FAISS vector index, BM25 index, Redis cache, and PostgreSQL connectivity."*

### Step 2: Register / Login
- **Action**: Log in using `demo@documind.ai` / `DocuMind2026!` (or register a new user).
- **Talking Point**: *"Authentication uses salted PBKDF2 password hashing and issues signed JWT tokens that scope all subsequent operations to the user."*

### Step 3: Ingest a Multi-Page Document
- **Action**: Upload a PDF or DOCX file (e.g. an employee policy handbook).
- **Talking Point**: *"The ingestion engine validates MIME magic bytes, normalizes unicode text, repairs broken hyphenation, and splits the text using a recursive character chunker with token budgeting."*

### Step 4: Ask a Domain-Specific Question
- **Action**: Submit: *"What is the annual leave rollover policy?"*
- **Talking Point**: *"The query passes through LangGraph: concurrent FAISS dense retrieval and BM25 sparse retrieval are fused and scored with a Cross-Encoder reranker before generating the answer."*

### Step 5: Inspect Citation Badges
- **Action**: Hover over or click the citation badge.
- **Talking Point**: *"Every factual statement is anchored to a chunk citation containing the original filename, chunk index, page number, and similarity score."*

### Step 6: Test Multi-Turn Coreference Resolution
- **Action**: Follow up with: *"How many days can I carry over?"*
- **Talking Point**: *"The conversational memory resolves 'I' and 'carry over' to the earlier vacation discussion, reformulating the query without requiring the user to repeat the full context."*

### Step 7: Test Unanswerable Query (Refusal Guardrail)
- **Action**: Ask: *"What was the company revenue in 1995?"*
- **Talking Point**: *"When the retrieved context scores below the sufficiency threshold, the system abstains rather than inventing answers."*

### Step 8: Generate Document Summary
- **Action**: Navigate to Summarize tab and click Generate Summary.
- **Talking Point**: *"With a configured provider, the service summarizes chunked evidence and checks source anchors. If the provider is unavailable, the UI labels the extractive fallback rather than presenting it as an LLM summary."*

### Step 9: Compare Two Document Versions
- **Action**: Select `policy_v1.txt` and `policy_v2.txt` on the Compare page.
- **Talking Point**: *"Cross-document comparison analyzes shared topics, highlights differences, and flags conflicting numerical statements without arbitrarily picking a winner."*

### Step 10: Demonstrate High-Speed Redis Caching
- **Action**: Repeat a previous single-turn query.
- **Talking Point**: *"Eligible owner-scoped, grounded LLM responses may be served from Redis. Cache latency varies by deployment, and fallback or unverified answers are not cached."*
