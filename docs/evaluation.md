# 📊 DocuMind AI — RAG Evaluation & Performance Measurement Guide

## 1. Overview & Evaluation Architecture

DocuMind AI implements a comprehensive, decoupled, zero-fabrication RAG evaluation harness designed to assess:
1. **Information Retrieval Efficacy**: Multi-stage retrieval evaluation comparing Dense Semantic (FAISS), Sparse Lexical (BM25), Hybrid Rank Fusion, and Cross-Encoder Reranking (`ms-marco-MiniLM-L-6-v2`).
2. **Generation Quality & Factual Groundedness**: Token-level and claim-level semantic entailment to prevent and measure hallucinations.
3. **Citation Validity & Relevance**: Source chunk existence, provenance integrity, and citation grounding.
4. **Safe Abstention / Fallback**: Safe system refusal on unanswerable queries without hallucinating.
5. **High-Resolution Stage Latencies**: Nanosecond-accurate execution timers across every discrete pipeline stage.

```mermaid
graph TD
    subgraph "Evaluation Pipeline Harness"
        Dataset["Evaluation Dataset (7 Categories)"] --> Evaluator["RAGEvaluator Orchestrator"]
        
        Evaluator --> Stage1["1. Query Preprocessing & Rewriting"]
        Evaluator --> Stage2["2. Comparative Retrieval (FAISS, BM25, Fusion, Rerank)"]
        Evaluator --> Stage3["3. LLM Generation (LangGraph RAG)"]
        Evaluator --> Stage4["4. Context & Claim Groundedness Check"]
        Evaluator --> Stage5["5. Citation Verification & Abstention Check"]
        
        Stage1 & Stage2 & Stage3 & Stage4 & Stage5 --> Aggregator["Metric Aggregation & Failure Classifier"]
        
        Aggregator --> JSONReport["latest_evaluation.json"]
        Aggregator --> MDReport["latest_evaluation.md"]
    end
```

---

## 2. Mathematical Metric Definitions

### 2.1 Information Retrieval Metrics

#### 1. Precision@K
$$\text{Precision@K} = \frac{|\text{Retrieved}_K \cap \text{Relevant}|}{K}$$
Measures the proportion of retrieved chunks in top $K$ that match ground-truth relevant chunk IDs.

#### 2. Recall@K
$$\text{Recall@K} = \frac{|\text{Retrieved}_K \cap \text{Relevant}|}{|\text{Relevant}|}$$
Measures the proportion of total ground-truth relevant chunks successfully retrieved in top $K$.

#### 3. Mean Reciprocal Rank (MRR)
$$\text{MRR} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$$
Where $\text{rank}_i$ is the 1-based position of the first ground-truth relevant chunk found for query $i$. If no relevant chunk is retrieved, $\text{RR} = 0$.

#### 4. Hit Rate@K
$$\text{Hit Rate@K} = \begin{cases} 1.0 & \text{if } |\text{Retrieved}_K \cap \text{Relevant}| > 0 \\ 0.0 & \text{otherwise} \end{cases}$$

---

### 2.2 Generation Quality & Factual Integrity Metrics

#### 1. Factual Groundedness / Faithfulness
$$\text{Faithfulness} = \frac{\text{Number of Supported Claims}}{\text{Total Claims Generated}}$$
Evaluates whether each statement generated in the answer is entailed by the retrieved context snippets. If the score is $< 0.85$, a hallucination flag is raised.

#### 2. Answer Point Coverage (Factual Recall)
$$\text{Coverage Ratio} = \frac{\text{Expected Factual Points Covered}}{\text{Total Expected Ground-Truth Points}}$$
Verifies whether the generated answer contains the necessary key facts without omitting critical details.

#### 3. Citation Validity Rate
$$\text{Citation Validity} = \frac{\text{Valid Cited Chunk UUIDs Present in Document Store}}{\text{Total Cited Chunks}}$$
Ensures that 100% of cited sources correspond to verifiable chunks in the storage index.

#### 4. Abstention Accuracy
$$\text{Abstention Accuracy} = \frac{\text{Unanswerable Queries Safely Refused}}{\text{Total Unanswerable Queries in Benchmark}}$$
Tests the system's ability to refrain from generating fictitious information when required facts are absent.

---

## 3. High-Resolution Latency Profiling

The framework measures granular execution latencies in milliseconds using `time.perf_counter()`:

$$\text{P95 Latency} = \text{Percentile}_{95}(\{\text{latency}_1, \text{latency}_2, \dots, \text{latency}_N\})$$

| Pipeline Stage | Measurement Scope | Typical SLA Target |
| :--- | :--- | :--- |
| `query_preprocessing_ms` | Input sanitization, whitespace stripping | $< 1\text{ ms}$ |
| `query_rewriting_ms` | Multi-turn history resolution, query expansion | $< 5\text{ ms}$ |
| `semantic_retrieval_ms` | Embedding generation & FAISS vector search | $< 100\text{ ms}$ |
| `bm25_retrieval_ms` | Inverted index tokenization and BM25 scoring | $< 20\text{ ms}$ |
| `hybrid_fusion_ms` | Score normalization and rank fusion | $< 2\text{ ms}$ |
| `reranking_ms` | Cross-encoder joint transformer inference | $< 600\text{ ms}$ (CPU) / $< 50\text{ ms}$ (GPU) |
| `context_evaluation_ms` | Evidence sufficiency scoring | $< 1\text{ ms}$ |
| `llm_generation_ms` | LLM token generation & prompt completion | $< 1500\text{ ms}$ |
| `citation_generation_ms` | Citation provenance assembly | $< 1\text{ ms}$ |
| `groundedness_check_ms` | Real-time semantic claim entailment verification | $< 2\text{ ms}$ |
| `end_to_end_ms` | Full end-to-end turnaround latency | $< 2500\text{ ms}$ |

---

## 4. Benchmark Query Categories (7-Category Dataset)

The benchmark dataset (`evaluation/datasets/rag_eval_dataset.json`) evaluates 7 distinct query categories:

| Category | Description | Real Example |
| :--- | :--- | :--- |
| **`factual`** | Direct factual questions with exact in-doc answers | *"What is the mandatory password rotation period?"* |
| **`multi_hop`** | Synthesizes across multiple distinct chunks | *"What are all security requirements for remote employee laptops?"* |
| **`cross_document`** | Cross-document correlation and comparison | *"How do remote security protocols connect to the HR equipment policy?"* |
| **`keyword_heavy`** | Technical IDs, model names, cryptographic ciphers | *"Which cross-encoder model ms-marco-MiniLM-L-6-v2 is used?"* |
| **`semantic`** | Paraphrased and conceptual queries | *"How quickly must urgent cybersecurity breaches be escalated?"* |
| **`unanswerable`** | Missing or absent information | *"What is the company reimbursement policy for pet healthcare insurance?"* |
| **`ambiguous`** | Multi-turn conversational follow-up questions | *"Can they be adjusted for different time zones?"* (Turn 2) |

---

## 5. Failure Mode Taxonomy

The evaluation framework automatically classifies sub-optimal query runs:

```mermaid
graph TD
    QueryRun["Query Evaluation Output"] --> CheckAbstain{"Expected Abstention?"}
    CheckAbstain -- Yes --> DidAbstain{"Did System Refuse?"}
    DidAbstain -- No --> F1["abstention_failure"]
    DidAbstain -- Yes --> Pass["PASSED"]
    
    CheckAbstain -- No --> CheckMRR{"MRR == 0.0?"}
    CheckMRR -- Yes --> F2["retrieval_miss"]
    CheckMRR -- No --> CheckTop1{"Precision@1 == 0.0?"}
    CheckTop1 -- Yes --> F3["poor_ranking"]
    CheckTop1 -- No --> CheckGrounded{"Groundedness < 0.85?"}
    CheckGrounded -- Yes --> F4["hallucination"]
    CheckGrounded -- No --> CheckCoverage{"Coverage < 0.50?"}
    CheckCoverage -- Yes --> F5["coverage_gap"]
    CheckCoverage -- No --> CheckCitations{"Citations Valid?"}
    CheckCitations -- No --> F6["invalid_citation"]
    CheckCitations -- Yes --> Pass
```

---

## 6. How to Run the Benchmark

### CLI Runner
```bash
# Run benchmark on default dataset and export latest_evaluation.json + latest_evaluation.md
python evaluation/run.py

# Custom dataset and output prefix
python evaluation/run.py --dataset evaluation/datasets/rag_eval_dataset.json --output-prefix my_run_v1
```

### Python Programmatic Usage
```python
import asyncio
from app.evaluation.evaluator import RAGEvaluator

async def main():
    evaluator = RAGEvaluator()
    report, results = await evaluator.run_evaluation("evaluation/datasets/rag_eval_dataset.json")
    print(f"Mean MRR: {report.mean_mrr:.4f}")
    print(f"Groundedness: {report.mean_faithfulness * 100:.1f}%")

if __name__ == "__main__":
    asyncio.run(main())
```

---

## 7. Placement Interview Defense Cheat-Sheet

### Q1: "How do you evaluate RAG systems in production?"
> **Candidate Answer:**  
> "We separate RAG evaluation into two decoupled stages: **Retrieval Evaluation** and **Generation Evaluation**. For retrieval, we measure Precision@K, Recall@K, Hit Rate@K, and Mean Reciprocal Rank (MRR) across FAISS, BM25, Rank Fusion, and Cross-Encoder stages. For generation, we measure Factual Groundedness (claim entailment against retrieved context), Expected Point Coverage, Citation Validity (verifying cited UUIDs in the metadata store), and Abstention Accuracy on unanswerable questions. We also instrument high-resolution stage latencies to identify bottlenecks."

### Q2: "Why evaluate retrieval configurations comparatively?"
> **Candidate Answer:**  
> "Dense vector search often exhibits semantic drift on exact keywords (e.g. part numbers or cryptographic standard codes), whereas BM25 lacks semantic understanding. By comparing Semantic, BM25, Hybrid Fusion, and Cross-Encoder Reranked on identical ground-truth queries, we demonstrate mathematically that reranking maximizes Precision@1 and filters noise before context assembly."

### Q3: "How do you ensure the system does not hallucinate when information is missing?"
> **Candidate Answer:**  
> "Our benchmark explicitly includes an **unanswerable query category**. In our LangGraph agentic workflow, an evidence sufficiency node evaluates retrieved candidate relevance. If confidence falls below threshold after retry budget, the state machine routes to a safe refusal fallback rather than passing low-quality context to the LLM."
