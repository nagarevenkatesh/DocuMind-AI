# DocuMind AI — Development Strategy & Placement Defense Guide

## 1. Architectural Strategy & Engineering Roadmap

DocuMind AI is structured into a 16-phase milestone roadmap designed to deliver an end-to-end, production-ready system where every single layer is independently testable, mathematically justifiable, and defensible in technical placement interviews.

```mermaid
gantt
    title DocuMind AI Engineering Execution Roadmap
    dateFormat  X
    axisFormat Phase %d
    
    section Foundation & Ingestion
    Phase 0: Architecture & Specs        :done, 0, 1
    Phase 1: FastAPI Backend Setup       :done, 1, 2
    Phase 2: Multi-Format Ingestion Engine :done, 2, 3
    Phase 3: Embeddings & FAISS Indexing  :done, 3, 4
    
    section Core RAG & Agentic Workflow
    Phase 4: Baseline RAG & Prompting     :done, 4, 5
    Phase 5: Hybrid Search & Cross-Encoder:done, 5, 6
    Phase 6: LangGraph Agentic Engine     :done, 6, 7
    Phase 7: Conversational Memory Buffer :done, 7, 8
    
    section Advanced Features & Interface
    Phase 8: Summarization & Comparison   :done, 8, 9
    Phase 9: JWT Auth & PostgreSQL Schema :done, 9, 10
    Phase 10: React 18 + Tailwind Frontend:done, 10, 11
    
    section Evaluation, Production & DevOps
    Phase 11: RAG Evaluation Benchmark    :done, 11, 12
    Phase 12: Redis Caching & Perf Tuning :done, 12, 13
    Phase 13: Hardening & Observability   :done, 13, 14
    Phase 14: Docker Compose & Deployment :done, 14, 15
    Phase 15: Final Review & Polish       : 15, 16
```

---

## 2. Evaluation Framework & Mathematical Metrics

To adhere to strict engineering integrity (**no fake metrics or unmeasured claims**), DocuMind AI incorporates a deterministic benchmarking harness over real test datasets.

### 2.1 Information Retrieval Metrics

1. **Precision@K**:
   $$\text{Precision@K} = \frac{|\text{Retrieved Documents in Top-K} \cap \text{Relevant Documents}|}{K}$$
   Measures the proportion of retrieved chunks that are genuinely relevant to the query.

2. **Recall@K**:
   $$\text{Recall@K} = \frac{|\text{Retrieved Documents in Top-K} \cap \text{Relevant Documents}|}{|\text{Total Relevant Documents}|}$$
   Measures the system's ability to retrieve all relevant evidence from the document corpus.

3. **Mean Reciprocal Rank (MRR)**:
   $$\text{MRR} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$$
   Where $\text{rank}_i$ is the position of the first relevant document for query $i$.

### 2.2 Generation & Groundedness Metrics

1. **Faithfulness / Groundedness**:
   $$\text{Faithfulness} = \frac{\text{Number of Claims Entailed by Context}}{\text{Total Claims Made in Answer}}$$
   Prevents model hallucinations by scoring semantic entailment.

2. **Context Relevance**:
   $$\text{Context Relevance} = \frac{\text{Number of Context Sentences Relevant to Query}}{\text{Total Context Sentences Retained}}$$
   Measures retrieval noise and prompt compactness.

3. **Answer Relevance**:
   Cosine similarity between the user query embedding and generated answer embedding, penalizing evasive responses.

### 2.3 Latency Profiling SLA Targets
- **Dense Vector Search (FAISS)**: $< 15\text{ ms}$
- **Sparse Search (BM25)**: $< 20\text{ ms}$
- **Cross-Encoder Reranking (Top 15)**: $< 60\text{ ms}$
- **End-to-End Generation (Streaming first token)**: $< 600\text{ ms}$

---

## 3. Placement Interview Defense Guide

During technical interviews for Software Engineering (SWE), AI/ML Engineer, or GenAI roles, interviewers probe candidate projects for architectural depth, design trade-offs, and fundamental understanding.

Below are core defense scenarios specifically planned into DocuMind AI:

### Question 1: "Why use Hybrid Retrieval (FAISS + BM25) instead of just Vector Search?"
- **Candidate Defense**:
  - Dense vector embeddings (e.g. BGE, MiniLM) excel at semantic similarity and conceptual matching, but often fail on exact keyword lookups like part numbers (e.g., `X-8042`), financial identifiers, or specific acronyms.
  - Sparse BM25 utilizes term frequency and inverse document frequency (TF-IDF) matching, guaranteeing exact keyword capture.
  - Combining them with **Reciprocal Rank Fusion (RRF)** provides rank-invariant score combination, achieving higher Recall@K across diverse query types without calibrating disparate score scales.

### Question 2: "Why LangGraph over standard LangChain sequential chains?"
- **Candidate Defense**:
  - Real-world RAG queries frequently fail due to ambiguity or bad initial retrieval. Sequential chains have no backward edges or self-healing mechanisms; they blindly generate on bad context, producing hallucinations.
  - LangGraph introduces a stateful cyclic state machine. If context sufficiency is evaluated as inadequate, the graph loops back to the Query Rewriter to expand terms and re-retrieves before attempting generation.
  - It bounds execution with deterministic retry caps to prevent infinite loops while providing transparent step-by-step state inspection.

### Question 3: "How do you prevent hallucinations in high-stakes documents?"
- **Candidate Defense**:
  - We use a three-tiered defense:
    1. **Pre-generation Reranking**: Eliminating low-confidence chunks using a Cross-Encoder ($p < 0.35$).
    2. **Strict System Prompt Constraints**: Directives prohibiting reliance on parametric memory and requiring explicit `[Doc: filename, Page: X]` source tags.
    3. **Post-generation NLI Entailment**: Decomposing answer claims and calculating a groundedness score against source chunks. If the score falls below $0.70$, the answer is rejected or regenerated.

### Question 4: "How is multi-tenant document security enforced?"
- **Candidate Defense**:
  - Document isolation operates at every layer:
    - **PostgreSQL**: Strict foreign key constraints and `WHERE user_id = :authenticated_user_id` query filters.
    - **FAISS Vector Store**: Vector candidate filtering using `faiss.IDSelectorArray` containing only the authorized user's integer chunk IDs before vector distance is computed.
    - **Disk Storage**: Files stored in segregated user UUID directories `/data/documents/{user_id}/`.

---

## 4. Definition of Done (DoD) for Subsystems

| Subsystem | Definition of Done (DoD) Criteria |
| :--- | :--- |
| **Document Ingestion** | Extracts text with >98% accuracy on PDF, DOCX, TXT, MD, CSV; retains page numbers/headings; passes MIME validation; rejects files >20MB. |
| **Vector Engine** | Chunks normalized and embedded; FAISS index persists and loads without data corruption; exact cosine similarity verified. |
| **LangGraph Agent** | Graph handles all 5 intents; executes conditional retries when retrieval is poor; terminates within bounded retry limit. |
| **API & Database** | 100% Pydantic v2 type validation; Alembic migrations run cleanly; zero orphaned chunk rows on document deletion. |
| **Frontend UI** | Responsive, dark-mode-first React UI; renders clickable citation popovers; displays side-by-side document comparison matrix. |
| **Evaluation Suite** | Automated benchmark test outputs true measured Precision, Recall, MRR, and Faithfulness metrics saved to PostgreSQL. |
