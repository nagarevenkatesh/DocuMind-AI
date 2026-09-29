# 📊 DocuMind AI — RAG Evaluation Framework

This module provides a rigorous, decoupled, reproducible evaluation framework for measuring information retrieval precision, answer point coverage, factual groundedness, citation validity, and latency across the DocuMind AI platform.

---

## 🎯 Evaluation Objectives

The framework answers four fundamental engineering questions:

1. **Retrieval Quality:** How effectively do Semantic (FAISS), Lexical (BM25), Hybrid Fusion, and Cross-Encoder Reranking retrieve ground-truth chunks?
2. **Factual Groundedness:** Does the generated response strictly reflect source document context, or does it hallucinate unverified assertions?
3. **Citation Validity:** Are cited chunk UUIDs valid, present, and relevant to the user query?
4. **Stage Latencies:** What are the exact Mean, Median, Min, Max, and P95 latencies for each pipeline stage (retrieval, fusion, reranking, LLM, citation, groundedness)?

---

## 📂 Directory Structure

```
evaluation/
├── datasets/
│   └── rag_eval_dataset.json     # 7-Category ground-truth benchmark dataset
├── reports/
│   ├── latest_evaluation.json   # Machine-readable evaluation output
│   └── latest_evaluation.md     # Full formatted scorecard and analysis report
├── run.py                       # Standalone CLI runner
└── README.md                    # Framework guide & metric specifications
```

---

## 🏷️ Benchmark Query Categories

The evaluation dataset (`rag_eval_dataset.json`) evaluates queries across 7 distinct categories:

| Category | Description | Purpose |
| :--- | :--- | :--- |
| **`factual`** | Direct factual questions with exact in-doc answers | Measure top-1 precision and direct fact retrieval |
| **`multi_hop`** | Multi-step reasoning across multiple sections of a document | Test multi-chunk retrieval and synthesis |
| **`cross_document`** | Questions requiring information across separate documents | Verify global corpus retrieval across document boundaries |
| **`keyword_heavy`** | Technical identifiers, model names, and crypto codes | Validate BM25 lexical search superiority over dense drift |
| **`semantic`** | Paraphrased and conceptual questions | Validate dense vector embeddings (FAISS) semantic matching |
| **`unanswerable`** | Questions with missing or absent information | Verify safe system abstention and zero hallucination |
| **`ambiguous`** | Multi-turn conversational follow-ups | Test conversational query resolution and context tracking |

---

## 🚀 How to Run Evaluation

### 1. Execute Benchmark via CLI

Run the evaluation runner from the project root:

```bash
# Run with default dataset and output settings
python evaluation/run.py

# Run with custom dataset and output prefix
python evaluation/run.py --dataset evaluation/datasets/rag_eval_dataset.json --output-prefix benchmark_v1
```

### 2. Run Evaluation via Python SDK

```python
import asyncio
from app.evaluation.evaluator import RAGEvaluator

async def run():
    evaluator = RAGEvaluator()
    report, results = await evaluator.run_evaluation("evaluation/datasets/rag_eval_dataset.json")
    print(f"Mean MRR: {report.mean_mrr:.4f}")
    print(f"Faithfulness: {report.mean_faithfulness * 100:.1f}%")

asyncio.run(run())
```

---

## 📐 Mathematical Formulas

### 1. Precision@K
$$\text{Precision@K} = \frac{|\text{Retrieved}_K \cap \text{Relevant}|}{K}$$

### 2. Recall@K
$$\text{Recall@K} = \frac{|\text{Retrieved}_K \cap \text{Relevant}|}{|\text{Relevant}|}$$

### 3. Mean Reciprocal Rank (MRR)
$$\text{MRR} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$$
Where $\text{rank}_i$ is the 1-based index position of the first ground-truth relevant chunk found.

### 4. Hit Rate@K
$$\text{Hit Rate@K} = \begin{cases} 1.0 & \text{if } |\text{Retrieved}_K \cap \text{Relevant}| > 0 \\ 0.0 & \text{otherwise} \end{cases}$$

### 5. Groundedness / Faithfulness
$$\text{Faithfulness} = \frac{|\text{Supported Claims}|}{|\text{Total Generated Claims}|}$$

---

## 🛡️ Failure Mode Analysis

The evaluator classifies any defective query runs into deterministic failure classes:

- **`retrieval_miss`**: Relevant chunk was not retrieved in top $K$ ($MRR = 0$).
- **`poor_ranking`**: Relevant chunk retrieved but placed outside rank 1.
- **`hallucination`**: Generated answer contains claims unsupported by context.
- **`coverage_gap`**: Answer failed to cover at least 50% of expected key factual points.
- **`invalid_citation`**: Cited chunk UUIDs do not exist or are unrelated.
- **`abstention_failure`**: System generated an answer instead of safely abstaining on unanswerable query.
