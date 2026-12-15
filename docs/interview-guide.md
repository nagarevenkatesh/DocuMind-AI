# DocuMind AI — Technical Interview Pitch & Deep-Dive Guide

## 1. "Explain DocuMind AI in 60 Seconds"

> *"DocuMind AI is a document Q&A prototype that explores hybrid retrieval and source-grounded generation. Its checks reduce some common RAG errors but do not eliminate hallucinations."*
>
> *"The retrieval path combines Sentence Transformer embeddings in FAISS with BM25 and Cross-Encoder reranking. A bounded LangGraph workflow handles deterministic query analysis, follow-up resolution, and limited retrieval retries. Source anchors are checked against included chunks with lexical support heuristics, not an NLI entailment model."*
>
> *"The backend uses FastAPI and SQLAlchemy/PostgreSQL persistence code, with optional Redis caching. PostgreSQL live migration and restart checks remain pending, so I describe persistence as unverified rather than production-proven."*

---

## 2. "Explain DocuMind AI in 2–3 Minutes"

> *"When companies query unstructured documents, exact identifiers, retrieval quality, and follow-up context can be challenging. DocuMind explores hybrid retrieval and bounded context-aware workflows to address those issues, while retaining explicit accuracy limits."*
> 
> *To solve this, I designed DocuMind AI around four core architectural pillars:*
> 
> *First is **Multi-Format Ingestion**: I built custom extractors for PDF, DOCX, TXT, Markdown, and CSV that clean unicode artifacts, repair broken hyphenation, and split documents using a recursive character chunker that preserves page numbers and section headers.*
> 
> *Second is **Hybrid Retrieval & Reranking**: Dense FAISS and BM25 candidate lists are fused with the configured fusion method and reranked with a Cross-Encoder. This improves candidate ordering but does not establish answer correctness.*
> 
> *Third is the **Bounded LangGraph Workflow**: a typed workflow uses deterministic query analysis, history-based follow-up resolution, heuristic context sufficiency checks, and capped retries. After generation, source anchors are checked against the passages included in the prompt with lexical support heuristics; this is not NLI and does not prove every claim.*
> 
> *Fourth is **Application Infrastructure**: FastAPI endpoints enforce JWT and owner checks, PostgreSQL persistence is implemented but awaits live verification, Redis is optional, and the React frontend calls the versioned API. Production readiness requires migration, restart, and recovery verification that has not yet been completed.*

---

## 3. High-Frequency Interview Topics & Defensible Answers

### Why Hybrid Search instead of Dense Vectors Alone?
Dense bi-encoder embeddings project text into semantic vector spaces, which excel at thematic matching (e.g. "car" $\approx$ "automobile"). However, they frequently fail on exact out-of-vocabulary tokens, such as serial numbers (`X-9021`), legal statute codes (`Section 404(b)`), or acronyms. BM25 indexes exact term frequencies ($TF \times IDF$), providing high precision for exact tokens. Combining both via Reciprocal Rank Fusion ensures high recall across all query types.

### Why LangGraph instead of a standard linear LangChain Chain?
Linear chains execute sequentially with no ability to self-correct. If the initial retrieval fetches irrelevant context, a linear chain passes garbage directly to the LLM, leading to hallucinations or premature refusals. LangGraph allows a cyclic state machine: we evaluate the retrieved context and dynamically branch back to rewrite the query if relevance is below our threshold, capping retries to guarantee deterministic termination.

### Why Cross-Encoder Reranking?
Bi-encoders embed the query and document chunks independently into vectors. This is fast ($O(1)$ cosine similarity lookup), but loses fine-grained cross-token interactions. A Cross-Encoder feeds the concatenated `(Query, Chunk)` pair simultaneously into a transformer model with full cross-attention across all tokens. Because cross-attention is computationally expensive, we use a two-stage retrieve-and-rerank design: retrieve top 20 candidates with hybrid search, then rerank with the Cross-Encoder to produce the final top 5.
