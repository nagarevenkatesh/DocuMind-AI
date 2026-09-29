"""Benchmark script for measuring real retrieval latencies across pipeline stages in Phase 5.

Methodology:
1. Initializes VectorStoreManager, SemanticRetriever, KeywordRetriever, FusionEngine, Reranker, and HybridRetriever.
2. Ingests a representative set of synthetic test document chunks (varying from technical specs to policies).
3. Executes a series of queries (exact keyword match, semantic paraphrase, hybrid technical).
4. Measures wall-clock execution time (via time.perf_counter()) for:
   - Semantic retrieval (FAISS dense query + vector search)
   - BM25 keyword retrieval (tokenization + BM25Plus scoring)
   - Candidate merge + min-max score normalization + weighted fusion
   - Cross-encoder reranking (query-candidate cross-attention)
   - End-to-end hybrid retrieval pipeline
5. Computes min, mean, and p95 latency over repeated iterations (warmup + 10 iterations).
"""

import os
import sys
import time
import uuid
import numpy as np

# Ensure backend directory is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.embeddings.service import EmbeddingService
from app.vectorstore.manager import VectorStoreManager
from app.retrieval.semantic_retriever import SemanticRetriever
from app.retrieval.keyword_retriever import KeywordRetriever
from app.retrieval.fusion import FusionEngine
from app.retrieval.reranker import Reranker
from app.retrieval.hybrid_retriever import HybridRetriever
from app.ingestion.models import IngestedDocument, DocumentChunk

SAMPLE_DATA = [
    {
        "filename": "security_policy.pdf",
        "type": "pdf",
        "chunks": [
            {
                "page": 1,
                "text": "Access control policy POL-SEC-998 requires all engineering staff to utilize hardware multi-factor authentication (MFA) tokens when accessing production VPC clusters."
            },
            {
                "page": 2,
                "text": "Incident response protocol SEC-IR-104 mandates that any suspected credential leakage must be reported to security-ops within 15 minutes of detection."
            }
        ]
    },
    {
        "filename": "hr_handbook.docx",
        "type": "docx",
        "chunks": [
            {
                "page": 1,
                "text": "Full-time employees receive 18 days of paid annual vacation leave and 10 days of medical leave each fiscal year."
            },
            {
                "page": 2,
                "text": "Remote work stipend policy HR-REM-2026 provides a quarterly allowance of $400 for home office utilities and ergonomic equipment."
            }
        ]
    },
    {
        "filename": "architecture_guide.md",
        "type": "md",
        "chunks": [
            {
                "page": 1,
                "text": "The vector database utilizes FAISS IndexFlatIP with L2 normalized 384-dimensional embeddings from sentence-transformers/all-MiniLM-L6-v2."
            },
            {
                "page": 2,
                "text": "The hybrid retrieval engine combines BM25Plus keyword indexing with dense FAISS retrieval using min-max normalization and weighted score fusion."
            }
        ]
    },
    {
        "filename": "financial_report.csv",
        "type": "csv",
        "chunks": [
            {
                "page": 1,
                "text": "In Q4 fiscal year 2025, operating profit increased by 14.8% reaching $12.4M compared to $10.8M in Q3."
            },
            {
                "page": 1,
                "text": "R&D expenditures were allocated primarily to AI model optimization and distributed vector search infrastructure."
            }
        ]
    }
]

BENCHMARK_QUERIES = [
    "What is the policy ID for MFA access control?",
    "How much vacation time do full-time employees get?",
    "Tell me about FAISS vector database embeddings dimensionality",
    "What was the operating profit in Q4 2025?"
]


def run_benchmark():
    print("=" * 65)
    print("DocuMind AI — Phase 5 Hybrid Retrieval Performance Benchmark")
    print("=" * 65)

    test_index_dir = "./data/faiss_benchmark"
    os.makedirs(test_index_dir, exist_ok=True)
    
    from app.embeddings.service import embedding_service
    store_manager = VectorStoreManager(
        embedder=embedding_service,
        index_dir=test_index_dir
    )
    store_manager.initialize()
    store_manager.clear()

    # Index sample documents
    for doc_item in SAMPLE_DATA:
        doc_id = str(uuid.uuid4())
        chunks = []
        for idx, c in enumerate(doc_item["chunks"]):
            chunks.append(
                DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    document_id=doc_id,
                    chunk_index=idx,
                    content=c["text"],
                    char_start=0,
                    char_end=len(c["text"]),
                    token_count=len(c["text"].split()),
                    metadata={"page_number": c["page"]}
                )
            )
        full_txt = " ".join([c["text"] for c in doc_item["chunks"]])
        doc = IngestedDocument(
            document_id=doc_id,
            original_filename=doc_item["filename"],
            sanitized_filename=doc_item["filename"],
            file_type=doc_item["type"],
            file_size_bytes=1024,
            source_type="benchmark",
            extracted_text=full_txt,
            chunks=chunks,
            chunk_count=len(chunks),
            metadata={}
        )
        store_manager.index_document(doc)

    semantic_retriever = SemanticRetriever(store_manager=store_manager)
    keyword_retriever = KeywordRetriever(store_manager=store_manager)
    keyword_retriever.sync_from_store()
    
    fusion_engine = FusionEngine()
    reranker = Reranker()
    
    hybrid_retriever = HybridRetriever(
        semantic_retriever=semantic_retriever,
        keyword_retriever=keyword_retriever,
        fusion_engine=fusion_engine,
        reranker=reranker
    )

    # Warmup
    print("Warming up Cross-Encoder and FAISS indexes...")
    _ = hybrid_retriever.search(query="warmup query", top_k=5)
    print("Warmup complete.\n")

    times_semantic = []
    times_keyword = []
    times_fusion = []
    times_rerank = []
    times_e2e = []

    iterations = 10

    for it in range(iterations):
        for query in BENCHMARK_QUERIES:
            t0 = time.perf_counter()
            
            # Step 1: Semantic
            t_sem_start = time.perf_counter()
            sem_candidates = semantic_retriever.retrieve(query=query, top_k=settings.SEMANTIC_CANDIDATE_K)
            t_sem_end = time.perf_counter()
            times_semantic.append((t_sem_end - t_sem_start) * 1000.0)

            # Step 2: Keyword
            t_kw_start = time.perf_counter()
            kw_candidates = keyword_retriever.retrieve(query=query, top_k=settings.KEYWORD_CANDIDATE_K)
            t_kw_end = time.perf_counter()
            times_keyword.append((t_kw_end - t_kw_start) * 1000.0)

            # Step 3: Fusion
            t_fus_start = time.perf_counter()
            fused_candidates = fusion_engine.fuse(
                semantic_candidates=sem_candidates,
                keyword_candidates=kw_candidates
            )
            t_fus_end = time.perf_counter()
            times_fusion.append((t_fus_end - t_fus_start) * 1000.0)

            # Step 4: Reranking
            t_rrk_start = time.perf_counter()
            final_candidates = reranker.rerank(
                query=query,
                candidates=fused_candidates,
                top_k=settings.FINAL_TOP_K
            )
            t_rrk_end = time.perf_counter()
            times_rerank.append((t_rrk_end - t_rrk_start) * 1000.0)

            t1 = time.perf_counter()
            times_e2e.append((t1 - t0) * 1000.0)

    print("-" * 65)
    print(f"Benchmark Results across {len(times_e2e)} query executions (in milliseconds):")
    print("-" * 65)
    print(f"{'Component Stage':<28} | {'Min (ms)':<10} | {'Mean (ms)':<10} | {'P95 (ms)':<10}")
    print("-" * 65)
    
    stages = [
        ("Semantic Retrieval (FAISS)", times_semantic),
        ("Keyword Retrieval (BM25)", times_keyword),
        ("Score Norm & Fusion", times_fusion),
        ("Cross-Encoder Reranking", times_rerank),
        ("End-to-End Hybrid Retrieval", times_e2e),
    ]

    for name, latencies in stages:
        arr = np.array(latencies)
        print(f"{name:<28} | {arr.min():<10.3f} | {arr.mean():<10.3f} | {np.percentile(arr, 95):<10.3f}")

    print("-" * 65)
    print("\nBenchmark completed successfully.")


if __name__ == "__main__":
    run_benchmark()
