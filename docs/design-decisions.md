# DocuMind AI — Engineering Design Decisions & Trade-Offs

Every architectural choice in DocuMind AI reflects deliberate engineering trade-offs balancing performance, operational complexity, accuracy, and reliability.

---

## 1. Vector Storage: FAISS vs. PostgreSQL `pgvector`

| Dimension | In-Memory FAISS (Selected) | PostgreSQL `pgvector` (Alternative) |
| :--- | :--- | :--- |
| **Retrieval Latency** | Sub-millisecond (<2ms in-memory C++ index) | 10–30ms due to relational disk I/O & index traversal |
| **Operational Overhead** | Extremely lightweight; runs locally with zero external DB dependencies | Requires installing extensions & configuring maintenance vacuuming |
| **Persistence** | Serialized binary (`index.faiss`) on disk with atomic write | Managed directly by relational database ACID logs |
| **Trade-Off Rationale** | *FAISS was chosen for maximum query throughput and zero-dependency local execution. Relational application state is cleanly decoupled into PostgreSQL, preventing vector index indexing operations from impacting transactional workloads.* |

---

## 2. Retrieval Strategy: Hybrid (FAISS + BM25) vs. Dense-Only

| Dimension | Hybrid Retrieval (Selected) | Dense Vector Search Only (Alternative) |
| :--- | :--- | :--- |
| **Exact Token Recall** | High (captures serial numbers, acronyms, code identifiers) | Poor (out-of-vocabulary terms get mapped to nearest semantic centroid) |
| **Semantic Matching** | High (FAISS captures paraphrased queries) | High |
| **Computational Cost** | Small in-memory inverted index (~negligible CPU cost) | Embedding computation only |
| **Trade-Off Rationale** | *Enterprise documents contain specific domain terminology, codes, and section numbers. Combining dense semantic embeddings with Okapi BM25 via Reciprocal Rank Fusion ensures high recall across all query types.* |

---

## 3. Workflow Engine: LangGraph State Machine vs. Linear Chains

| Dimension | LangGraph Cyclic State Graph (Selected) | Linear LangChain Pipeline (Alternative) |
| :--- | :--- | :--- |
| **Error Recovery** | Dynamic self-correction (loops back to rewriter on poor retrieval) | None (passes bad context directly to generator) |
| **State Management** | Explicit, strongly typed `AgentState` object | Implicit dictionary passed through chain |
| **Explainability** | Granular node execution tracking and step-by-step latency profiling | Monolithic black box execution |
| **Trade-Off Rationale** | *LangGraph introduces a cyclic state machine with bounded retries, preventing hallucinations by actively evaluating context sufficiency before generation.* |

---

## 4. Two-Stage Ranking: Retrieve-and-Rerank vs. Direct Top-K

| Dimension | Cross-Encoder Reranking (Selected) | Direct Vector Top-K (Alternative) |
| :--- | :--- | :--- |
| **Ranking Accuracy** | Superior (evaluates complete cross-attention token interactions) | Moderate (limited by bi-encoder vector dot product) |
| **Inference Cost** | Scored on top 20 candidates only (~15–30ms) | Low |
| **Trade-Off Rationale** | *Reranking the top 20 hybrid candidates with `cross-encoder/ms-marco-MiniLM-L-6-v2` delivers state-of-the-art context precision without incurring the extreme latency of scoring hundreds of chunks.* |

---

## 5. Deployment: Docker Compose vs. Kubernetes

| Dimension | Docker Compose (Selected) | Kubernetes (Alternative) |
| :--- | :--- | :--- |
| **Deployment Complexity** | Single command (`docker compose up --build`), reproducible on any laptop/VM | Requires Helm charts, Ingress controllers, PV provisioners |
| **Resource Footprint** | Low (<2GB RAM overhead for complete multi-container stack) | High baseline cluster overhead |
| **Trade-Off Rationale** | *Docker Compose provides a single-command reproducible local and staging deployment with health checks, persistent volumes, and internal bridge networking.* |
