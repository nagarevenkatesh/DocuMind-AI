# DocuMind AI — Technical Interview Pitch & Deep-Dive Guide

## 1. "Explain DocuMind AI in 60 Seconds"

> *"DocuMind AI is an agentic RAG platform designed to solve the two biggest failure modes of LLMs in enterprise document intelligence: hallucinations and keyword search blind spots.*
> 
> *Instead of relying on basic single-vector search, I built a hybrid retrieval engine combining 384-dimensional dense embeddings in FAISS with sparse BM25 keyword matching, reranked by a Cross-Encoder transformer. I then orchestrated the workflow with LangGraph, creating a stateful agentic loop that dynamically rewrites ambiguous questions, evaluates context sufficiency, self-corrects on poor retrievals, and verifies answer faithfulness before returning grounded answers with page-level citations.*
> 
> *The entire system is backed by FastAPI, PostgreSQL for relational state, Redis for sub-5ms cached responses, and fully containerized with Docker Compose."*

---

## 2. "Explain DocuMind AI in 2–3 Minutes"

> *"When companies try to query unstructured documents with standard LLMs or basic RAG, they hit three major bottlenecks: first, dense embeddings often miss exact part numbers or acronyms; second, static linear pipelines blindly pass bad context to the generator; and third, multi-turn chat breaks down when users ask follow-up questions.*
> 
> *To solve this, I designed DocuMind AI around four core architectural pillars:*
> 
> *First is **Multi-Format Ingestion**: I built custom extractors for PDF, DOCX, TXT, Markdown, and CSV that clean unicode artifacts, repair broken hyphenation, and split documents using a recursive character chunker that preserves page numbers and section headers.*
> 
> *Second is **Hybrid Retrieval & Reranking**: For every query, the system runs parallel searches across FAISS for semantic similarity and BM25 for exact keyword matching. We fuse the candidate sets using Reciprocal Rank Fusion and pass the top 20 candidates through a Cross-Encoder model (`ms-marco-MiniLM-L-6-v2`) to accurately score cross-attention relevance.*
> 
> *Third is the **LangGraph Agentic Loop**: Instead of a rigid linear pipeline, the system uses a state graph. The Query Analyzer detects user intent; if the query is a follow-up, the Query Rewriter resolves coreferences using conversation history. The Context Evaluator grades retrieved passages; if context is insufficient, the agent loops back with an expanded query before generating an answer. Before returning, the Faithfulness Validator checks that every claim is grounded in source chunks.*
> 
> *Fourth is **Production Infrastructure**: The application is built on FastAPI with asynchronous endpoints, JWT authentication, request tracing via correlation IDs, Redis caching for repeated non-conversational queries, PostgreSQL for durable persistence, and a modern React frontend. The entire stack runs in Docker Compose with health checks and persistent storage volumes."*

---

## 3. High-Frequency Interview Topics & Defensible Answers

### Why Hybrid Search instead of Dense Vectors Alone?
Dense bi-encoder embeddings project text into semantic vector spaces, which excel at thematic matching (e.g. "car" $\approx$ "automobile"). However, they frequently fail on exact out-of-vocabulary tokens, such as serial numbers (`X-9021`), legal statute codes (`Section 404(b)`), or acronyms. BM25 indexes exact term frequencies ($TF \times IDF$), providing high precision for exact tokens. Combining both via Reciprocal Rank Fusion ensures high recall across all query types.

### Why LangGraph instead of a standard linear LangChain Chain?
Linear chains execute sequentially with no ability to self-correct. If the initial retrieval fetches irrelevant context, a linear chain passes garbage directly to the LLM, leading to hallucinations or premature refusals. LangGraph allows a cyclic state machine: we evaluate the retrieved context and dynamically branch back to rewrite the query if relevance is below our threshold, capping retries to guarantee deterministic termination.

### Why Cross-Encoder Reranking?
Bi-encoders embed the query and document chunks independently into vectors. This is fast ($O(1)$ cosine similarity lookup), but loses fine-grained cross-token interactions. A Cross-Encoder feeds the concatenated `(Query, Chunk)` pair simultaneously into a transformer model with full cross-attention across all tokens. Because cross-attention is computationally expensive, we use a two-stage retrieve-and-rerank design: retrieve top 20 candidates with hybrid search, then rerank with the Cross-Encoder to produce the final top 5.
