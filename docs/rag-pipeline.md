# DocuMind AI — RAG Pipeline Technical Specification

## 1. Pipeline Architecture Overview

The DocuMind AI Retrieval-Augmented Generation (RAG) subsystem is engineered to transform unstructured multi-format documents into semantically searchable, metadata-enriched representations, followed by high-precision **Hybrid Retrieval + Cross-Encoder Reranking** and citation-grounded generation.

### Phase 5 Hybrid Retrieval & Reranking Architecture

```mermaid
flowchart TD
    Q[User Query] --> S[Semantic Retriever]
    Q --> K[BM25 Keyword Retriever]

    S --> A[Candidate Pool]
    K --> A

    A --> D[Deduplicate]
    D --> N[Score Normalization]
    N --> F[Weighted Fusion]
    F --> R[Reranker]
    R --> T[Final Top-K]

    T --> C[Context Builder]
    C --> L[LLM]
    L --> O[Answer + Sources]
```

---

## 2. Ingestion & Retrieval Evolution: Phase 4 vs. Phase 5

| Characteristic | Phase 4 Baseline RAG | Phase 5 Hybrid Retrieval + Reranking |
| :--- | :--- | :--- |
| **Retrieval Mechanism** | Single-channel dense vector search (`FAISS IndexFlatIP`). | Dual-channel: Dense FAISS (`all-MiniLM-L6-v2`) + Sparse Lexical (`BM25Plus`). |
| **Vocabulary & Query Strengths** | Semantic similarity, concept matching, paraphrases. | Semantic concepts + Exact keyword codes, acronyms, product identifiers, numbers. |
| **Candidate Generation** | Directly returns top-K from vector store. | Over-retrieves candidate pools (`SEMANTIC_CANDIDATE_K=10`, `KEYWORD_CANDIDATE_K=10`). |
| **Score Harmonization** | Raw cosine similarity inner product. | Min-Max Normalization over candidate score distributions. |
| **Ranking Fusion** | None. | Configurable: Weighted Linear Combination ($0.6 \times \text{Dense} + 0.4 \times \text{Sparse}$) or Reciprocal Rank Fusion (RRF). |
| **Reranking** | None. | Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) computing joint query-chunk cross-attention. |
| **Failure Resilience** | If FAISS fails or has low score, pipeline degrades. | Multi-tier fallback: if Cross-Encoder fails, gracefully falls back to Fusion ranking. |

---

## 3. Why Hybrid Retrieval?

### 3.1 Semantic Retrieval (Bi-Encoder Embeddings)
- **Strengths**: Captures conceptual meaning, intent, synonyms, and generalized topical queries without requiring literal keyword overlap.
- **Example**:
  - Query: *"How much time off can employees take?"*
  - Retrieved Chunk: *"Employees receive 18 annual paid leave days."* (Retrieved despite zero literal word overlap).
- **Weakness**: Vulnerable to "semantic drift" on technical jargon, alphanumeric codes, exact entity names, and numbers.

### 3.2 Keyword Retrieval (Sparse BM25 / BM25Plus)
- **Strengths**: Excels at exact term matching, part IDs, policy numbers, error codes, and unique proper nouns.
- **Example**:
  - Query: *"What is policy ID POL-SEC-998?"*
  - Retrieved Chunk: *"Access control policy POL-SEC-998 requires hardware MFA tokens..."*
- **Weakness**: Fails on paraphrases or vocabulary mismatch where query terms differ from document text.

### 3.3 Hybrid Combination
Hybrid retrieval combines the high recall of semantic search with the exact precision of lexical matching. **Note:** Hybrid retrieval is not guaranteed to be universally superior for every single query; rather, it provides systematic robustness across diverse enterprise workloads and must be validated empirically.

---

## 4. Subsystem Components & Mathematical Foundations

### 4.1 Explainable Tokenization Strategy (`Tokenizer`)
Sparse retrieval requires deterministic tokenization that does not destroy domain-specific terminology:
- **Case Normalization**: Case-folding to lowercase.
- **Preservation of Technical Identifiers**: Employs regex `r"[a-z0-9]+(?:[-_.:][a-z0-9]+)*"` to preserve:
  - Technical policy codes: `pol-sec-998`, `hr-2026-17`
  - Version numbers & decimals: `v1.5`, `3.14`
  - Alphanumeric serial numbers: `vpc-001`, `x86_64`
- **Stop Words**: Stop words are preserved by default to prevent loss of technical phrasing and structural context.

### 4.2 Sparse Keyword Indexing (`BM25Plus`)
Standard BM25Okapi can suffer from IDF pathologies in small corpora when a query term appears in 50% of documents ($\ln(1.0) = 0.0$). DocuMind AI utilizes `BM25Plus` with an added lower-bound delta ($\delta = 1.0$) combined with token-intersection verification:

$$\text{Score}_{\text{BM25+}}(D, Q) = \sum_{q_i \in Q} \text{IDF}(q_i) \cdot \left[ \frac{f(q_i, D) \cdot (k_1 + 1)}{f(q_i, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)} + \delta \right]$$

Parameters: $k_1 = 1.5, b = 0.75, \delta = 1.0$.

### 4.3 Score Normalization
Because FAISS inner products (cosine similarity $\in [0, 1]$) and BM25 scores (unbounded $\in [0, \infty)$) occupy different mathematical ranges, raw addition is invalid.

DocuMind AI applies **Min-Max Score Normalization** across the candidate pool:

$$S_{\text{norm}}(c) = \begin{cases} 
\frac{S(c) - S_{\min}}{S_{\max} - S_{\min}} & \text{if } S_{\max} > S_{\min} \\
1.0 & \text{if } S_{\max} = S_{\min} \text{ and } S(c) > 0 \\
0.0 & \text{otherwise}
\end{cases}$$

*Limitation*: Min-max normalization is sensitive to outlier scores in the candidate pool. However, it preserves relative rank distance within each retriever's batch without requiring complex calibration distributions.

### 4.4 Result Fusion Strategies

#### Method A: Weighted Linear Combination (Default)
$$S_{\text{hybrid}}(c) = w_{\text{semantic}} \cdot S_{\text{norm, sem}}(c) + w_{\text{keyword}} \cdot S_{\text{norm, kw}}(c)$$
Configurable via `SEMANTIC_WEIGHT=0.6` and `KEYWORD_WEIGHT=0.4`.

#### Method B: Reciprocal Rank Fusion (RRF)
$$S_{\text{RRF}}(c) = \sum_{m \in \{\text{semantic}, \text{bm25}\}} \frac{1}{k + r_m(c)}$$
Where $k = 60$ and $r_m(c)$ is the 1-indexed rank position of chunk $c$ in method $m$.

### 4.5 Cross-Encoder Joint Reranking (`ms-marco-MiniLM-L-6-v2`)
Bi-encoders embed query and document separately into single vector representations $\mathbf{u}_q$ and $\mathbf{v}_d$.
In contrast, a **Cross-Encoder** feeds the query and chunk simultaneously through full bidirectional cross-attention layers:

$$\text{Input} = \text{[CLS]} \circ \text{Query} \circ \text{[SEP]} \circ \text{Chunk Text} \circ \text{[SEP]}$$

This allows every token in the query to attend directly to every token in the candidate passage, capturing fine-grained semantic nuances and negations that bi-encoders miss.

#### Reranker Graceful Fallback
If the Cross-Encoder model encounters an execution anomaly (e.g. out-of-memory or missing runtime dependencies), the `Reranker` logs a warning and returns the top candidates ordered by their Hybrid Fusion score. The system never crashes.

---

## 5. Measured Performance Benchmarks

Actual empirical latencies measured locally on CPU across 40 query executions (synthetic enterprise corpus):

| Pipeline Stage | Min Latency (ms) | Mean Latency (ms) | P95 Latency (ms) |
| :--- | :--- | :--- | :--- |
| **Semantic Retrieval (FAISS)** | 21.82 ms | 37.26 ms | 109.56 ms |
| **Keyword Retrieval (BM25)** | 0.26 ms | 0.45 ms | 0.58 ms |
| **Score Normalization & Fusion** | 0.05 ms | 0.10 ms | 0.17 ms |
| **Cross-Encoder Reranking (Top 10)** | 101.43 ms | 154.92 ms | 238.27 ms |
| **End-to-End Hybrid Retrieval** | 124.16 ms | 192.73 ms | 266.09 ms |

### Key Takeaways for Technical Interviews
1. **Negligible Hybrid Overhead**: BM25 retrieval and score fusion execute in $< 0.6\text{ ms}$, meaning hybrid candidate generation adds virtually zero latency over pure dense search.
2. **The Reranker Latency Trade-off**: Cross-attention accounts for ~80% of total retrieval time ($155\text{ ms}$ on CPU). This mathematically demonstrates why candidate filtering ($K=10$) is essential prior to reranking ($N=5$).

---

## 6. Context Assembly & LLM Generation

```mermaid
flowchart TD
    A[Hybrid Retrieved & Reranked Chunks] --> B[Deduplicate + char and estimated-token budgets]
    B --> C[Prompt: untrusted document boundary]
    C --> D[Configured OpenAI-compatible provider]
    D --> E[Answer with exact S-number anchors]
    B --> F[Validate anchors + lexical support]
    E & F --> G[Return cited passages or controlled refusal]
```

Production/staging do not allow a mock provider. Provider-unavailable chat can return labelled extractive text; summary output is similarly labelled and comparison reports unavailability. Citation validation verifies provenance and lexical overlap only, not semantic entailment.

---

## 7. Explainability & Debug Metadata

Every candidate processed through the hybrid pipeline preserves its complete analytical score trace internally:

```json
{
  "chunk_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "document_id": "a40c6b41-9877-40b9-8e41-0f48f43b679c",
  "filename": "security_policy.pdf",
  "page_number": 1,
  "chunk_index": 0,
  "retrieval_methods": ["semantic", "bm25"],
  "semantic_score": 0.8842,
  "normalized_semantic_score": 0.9412,
  "bm25_score": 14.281,
  "normalized_bm25_score": 1.0000,
  "fusion_score": 0.9647,
  "reranker_score": 0.9915,
  "final_rank": 1
}
```
