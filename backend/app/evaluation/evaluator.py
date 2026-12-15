"""Master RAG Evaluator coordinating dataset ingestion, multi-stage evaluation, timing, and reporting."""

from datetime import datetime, timezone
import os
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from app.core.config import get_settings
from app.core.logging import get_logger
from app.evaluation.dataset import EvaluationDataset, EvaluationDatasetLoader, ReferenceDocument
from app.evaluation.generation_evaluator import GenerationEvaluator
from app.evaluation.latency import LatencyTimer, compute_latency_statistics
from app.evaluation.models import (
    AggregateEvaluationReport,
    EvaluationQuery,
    LatencyBreakdown,
    MethodRetrievalComparison,
    QueryEvaluationResult,
    RetrievalMetrics,
)
from app.evaluation.report import EvaluationReportGenerator
from app.evaluation.retrieval_evaluator import RetrievalEvaluator
from app.ingestion.chunker import RecursiveCharacterChunker
from app.ingestion.models import DocumentChunk, IngestedDocument
from app.rag.rag_service import RAGService, rag_service
from app.retrieval.hybrid_retriever import HybridRetriever, hybrid_retriever
from app.vectorstore.manager import VectorStoreManager

logger = get_logger("evaluation.evaluator")
EVALUATION_USER_ID = "documind-evaluation-runner"


class RAGEvaluator:
    """End-to-end evaluation orchestrator for DocuMind AI RAG system."""

    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        rag_svc: Optional[RAGService] = None,
        retrieval_evaluator: Optional[RetrievalEvaluator] = None,
        generation_evaluator: Optional[GenerationEvaluator] = None,
        report_generator: Optional[EvaluationReportGenerator] = None,
    ) -> None:
        self.settings = get_settings()
        self.retriever = retriever or hybrid_retriever
        self.rag_service = rag_svc or rag_service
        self.retrieval_evaluator = retrieval_evaluator or RetrievalEvaluator(self.retriever)
        self.generation_evaluator = generation_evaluator or GenerationEvaluator()
        self.report_generator = report_generator or EvaluationReportGenerator()
        self.chunker = RecursiveCharacterChunker()

        self._valid_chunk_ids: Set[str] = set()
        self._valid_doc_ids: Set[str] = set()

    def ingest_reference_documents(self, documents: List[ReferenceDocument]) -> int:
        """
        Ingest benchmark reference documents into vector store and BM25 index.
        Supports both pre-chunked reference items and raw document text.
        """
        from app.vectorstore.manager import VectorStoreManager

        v_manager = VectorStoreManager()
        v_manager.initialize()
        v_manager.faiss_store.clear()
        v_manager.metadata_store.clear()

        total_chunks = 0
        self._valid_chunk_ids.clear()
        self._valid_doc_ids.clear()

        for doc in documents:
            self._valid_doc_ids.add(doc.document_id)
            doc_chunks: List[DocumentChunk] = []

            if doc.chunks:
                # Use explicitly specified chunks with exact chunk IDs
                for idx, c_dict in enumerate(doc.chunks):
                    cid = c_dict.get("chunk_id", f"{doc.document_id}_c{idx:03d}")
                    content = c_dict.get("content", "")
                    self._valid_chunk_ids.add(cid)
                    doc_chunks.append(
                        DocumentChunk(
                            chunk_id=cid,
                            document_id=doc.document_id,
                            chunk_index=idx,
                            content=content,
                            char_start=0,
                            char_end=len(content),
                            token_count=len(content.split()),
                            metadata={"original_filename": doc.filename, **doc.metadata, "user_id": EVALUATION_USER_ID},
                            user_id=EVALUATION_USER_ID,
                        )
                    )
            else:
                # Chunk document text recursively
                generated_chunks = self.chunker.chunk_document(
                    text=doc.content,
                    document_id=doc.document_id,
                    original_filename=doc.filename,
                    source_type=doc.source_type,
                    base_metadata=doc.metadata,
                )
                for c in generated_chunks:
                    c.user_id = EVALUATION_USER_ID
                    c.metadata["user_id"] = EVALUATION_USER_ID
                    self._valid_chunk_ids.add(c.chunk_id)
                doc_chunks = generated_chunks

            ingested_doc = IngestedDocument(
                document_id=doc.document_id,
                original_filename=doc.filename,
                sanitized_filename=doc.filename,
                file_type=doc.source_type,
                file_size_bytes=len(doc.content.encode("utf-8")),
                source_type=doc.source_type,
                extracted_text=doc.content,
                chunk_count=len(doc_chunks),
                chunks=doc_chunks,
                metadata={**doc.metadata, "user_id": EVALUATION_USER_ID},
                user_id=EVALUATION_USER_ID,
            )

            indexed_count = v_manager.index_document(ingested_doc)
            total_chunks += indexed_count

        # Synchronize BM25 keyword retriever
        self.retriever.sync_keyword_index()
        logger.info(
            f"Successfully indexed {len(documents)} reference documents ({total_chunks} chunks) for evaluation."
        )
        return total_chunks

    async def evaluate_single_query(self, query: EvaluationQuery) -> QueryEvaluationResult:
        """Run complete multi-stage evaluation pipeline on a single benchmark query."""
        timer = LatencyTimer()
        timer.start_total()

        # 1. Stage Latency: Query Preprocessing
        with timer.stage("query_preprocessing_ms"):
            cleaned_question = query.question.strip()

        # 2. Stage Latency: Query Rewriting / Follow-up Analysis
        active_conv_id = None
        eval_query_text = cleaned_question
        with timer.stage("query_rewriting_ms"):
            # If multi-turn conversational context is attached
            if query.conversation_context:
                from app.conversation.models import ChatMessage, MessageRole
                from app.conversation.service import conversation_service
                history = []
                for turn in query.conversation_context:
                    history.extend([
                        ChatMessage(conversation_id="evaluation", role=MessageRole.USER, content=turn.get("user", "")),
                        ChatMessage(conversation_id="evaluation", role=MessageRole.ASSISTANT, content=turn.get("assistant", "")),
                    ])
                eval_query_text = conversation_service.resolve_followup_query(
                    current_query=cleaned_question,
                    history=history,
                )

        # 3. Comparative Multi-Stage Retrieval Evaluation
        with timer.stage("semantic_retrieval_ms"):
            sem_cands = self.retriever.semantic_retriever.retrieve(
                query=eval_query_text, user_id=EVALUATION_USER_ID, top_k=10
            )

        with timer.stage("bm25_retrieval_ms"):
            kw_cands = self.retriever.keyword_retriever.retrieve(
                query=eval_query_text, user_id=EVALUATION_USER_ID, top_k=10
            )

        with timer.stage("hybrid_fusion_ms"):
            fused_cands = self.retriever.fusion_engine.fuse(
                semantic_candidates=sem_cands,
                keyword_candidates=kw_cands,
            )

        with timer.stage("reranking_ms"):
            reranked_cands = self.retriever.reranker.rerank(
                query=eval_query_text, candidates=fused_cands, top_k=10
            )

        # Compute comparative retrieval metrics
        sem_metrics = self.retrieval_evaluator.evaluate_candidates(sem_cands, query.relevant_chunk_ids)
        kw_metrics = self.retrieval_evaluator.evaluate_candidates(kw_cands, query.relevant_chunk_ids)
        hybrid_metrics = self.retrieval_evaluator.evaluate_candidates(fused_cands[:10], query.relevant_chunk_ids)
        reranked_metrics = self.retrieval_evaluator.evaluate_candidates(reranked_cands, query.relevant_chunk_ids)

        retrieval_comp = MethodRetrievalComparison(
            semantic_metrics=sem_metrics,
            keyword_metrics=kw_metrics,
            hybrid_metrics=hybrid_metrics,
            reranked_metrics=reranked_metrics,
        )

        # 4. End-to-End RAG Answer Generation
        with timer.stage("llm_generation_ms"):
            rag_response = await self.rag_service.answer_question(
                query=cleaned_question,
                top_k=self.settings.RAG_TOP_K,
                conversation_id=active_conv_id,
                user_id=EVALUATION_USER_ID,
            )

        # 5. Citation Verification
        with timer.stage("citation_generation_ms"):
            citation_res = self.generation_evaluator.evaluate_citations(
                sources=rag_response.sources,
                valid_chunk_ids=self._valid_chunk_ids,
                relevant_chunk_ids=set(query.relevant_chunk_ids),
            )

        # 6. Context & Answer Quality Evaluation
        with timer.stage("context_evaluation_ms"):
            context_text = "\n".join([s.snippet for s in rag_response.sources])
            context_res = self.generation_evaluator.evaluate_context_relevance(
                retrieved_chunk_ids=[s.chunk_id for s in rag_response.sources],
                relevant_chunk_ids=query.relevant_chunk_ids,
                context_text=context_text,
            )

        # 7. Groundedness & Faithfulness Check
        with timer.stage("groundedness_check_ms"):
            faith_res = self.generation_evaluator.evaluate_faithfulness(
                answer=rag_response.answer,
                context=context_text,
            )

        # 8. Answer Relevance & Coverage
        answer_res = self.generation_evaluator.evaluate_answer_relevance(
            answer=rag_response.answer,
            expected_points=query.expected_answer_points,
            is_fallback=rag_response.is_fallback,
            expected_abstention=query.expected_abstention,
        )

        # 9. Abstention Check
        abstention_res = self.generation_evaluator.evaluate_abstention(
            answer=rag_response.answer,
            is_fallback=rag_response.is_fallback,
            expected_abstention=query.expected_abstention,
        )

        timer.stop_total()
        timings = timer.get_timings()

        latency_breakdown = LatencyBreakdown(
            query_preprocessing_ms=round(timings.get("query_preprocessing_ms", 0.0), 2),
            query_rewriting_ms=round(timings.get("query_rewriting_ms", 0.0), 2),
            semantic_retrieval_ms=round(timings.get("semantic_retrieval_ms", 0.0), 2),
            bm25_retrieval_ms=round(timings.get("bm25_retrieval_ms", 0.0), 2),
            hybrid_fusion_ms=round(timings.get("hybrid_fusion_ms", 0.0), 2),
            reranking_ms=round(timings.get("reranking_ms", 0.0), 2),
            context_evaluation_ms=round(timings.get("context_evaluation_ms", 0.0), 2),
            llm_generation_ms=round(timings.get("llm_generation_ms", 0.0), 2),
            citation_generation_ms=round(timings.get("citation_generation_ms", 0.0), 2),
            groundedness_check_ms=round(timings.get("groundedness_check_ms", 0.0), 2),
            end_to_end_ms=round(timings.get("end_to_end_ms", 0.0), 2),
        )

        # 10. Failure Mode Classification
        failure_cat = None
        if query.expected_abstention and not abstention_res.correctly_abstained:
            failure_cat = "abstention_failure"
        elif not query.expected_abstention and reranked_metrics.mrr == 0.0:
            failure_cat = "retrieval_miss"
        elif not query.expected_abstention and reranked_metrics.precision_at_k.get(1, 0.0) == 0.0 and reranked_metrics.mrr > 0.0:
            failure_cat = "poor_ranking"
        elif not faith_res.grounded:
            failure_cat = "hallucination"
        elif not answer_res.passed:
            failure_cat = "coverage_gap"
        elif not citation_res.citation_valid:
            failure_cat = "invalid_citation"

        cat_str = query.category.value if hasattr(query.category, "value") else str(query.category)

        return QueryEvaluationResult(
            query_id=query.query_id,
            question=query.question,
            category=cat_str,
            difficulty=query.difficulty,
            generated_answer=rag_response.answer,
            retrieval_comparison=retrieval_comp,
            context_relevance=context_res,
            answer_relevance=answer_res,
            faithfulness=faith_res,
            citation_metrics=citation_res,
            abstention_result=abstention_res,
            latency=latency_breakdown,
            failure_category=failure_cat,
            trace=[f"Category: {cat_str}", f"Failure: {failure_cat or 'None'}"],
        )

    async def run_evaluation(
        self,
        dataset_or_path: Union[str, EvaluationDataset, Dict[str, Any]],
        save_reports: bool = True,
        output_prefix: str = "latest_evaluation",
    ) -> Tuple[AggregateEvaluationReport, List[QueryEvaluationResult]]:
        """
        Execute benchmark evaluation over all queries in dataset and compile aggregate report.
        """
        # Load dataset
        if isinstance(dataset_or_path, str):
            dataset = EvaluationDatasetLoader.load_from_file(dataset_or_path)
        elif isinstance(dataset_or_path, dict):
            dataset = EvaluationDatasetLoader.load_from_dict(dataset_or_path)
        elif isinstance(dataset_or_path, EvaluationDataset):
            dataset = dataset_or_path
        else:
            raise ValueError("Invalid dataset provided. Must be file path, dict, or EvaluationDataset.")

        logger.info(
            f"Starting RAG evaluation benchmark for '{dataset.dataset_name}' (v{dataset.version}) "
            f"containing {len(dataset.documents)} documents and {len(dataset.queries)} queries..."
        )

        # Ingest benchmark documents if present
        if dataset.documents:
            self.ingest_reference_documents(dataset.documents)

        query_results: List[QueryEvaluationResult] = []
        for idx, q in enumerate(dataset.queries, start=1):
            logger.info("Evaluating item %s/%s (query_id=%s).", idx, len(dataset.queries), q.query_id)
            res = await self.evaluate_single_query(q)
            query_results.append(res)

        # Compute aggregate metrics
        report = self.compute_aggregate_report(dataset, query_results)

        if save_reports:
            self.report_generator.save_json_report(
                report=report,
                query_results=query_results,
                filename=f"{output_prefix}.json",
            )
            self.report_generator.save_markdown_report(
                report=report,
                query_results=query_results,
                filename=f"{output_prefix}.md",
            )

        logger.info(
            f"Completed RAG evaluation. Evaluated {len(query_results)} queries. "
            f"Mean MRR: {report.mean_mrr:.4f}, Faithfulness: {report.mean_faithfulness:.4f}, "
            f"P95 E2E Latency: {report.latency_summary.get('end_to_end_ms', {}).get('p95', 0.0):.2f}ms."
        )

        return report, query_results

    def compute_aggregate_report(
        self,
        dataset: EvaluationDataset,
        query_results: List[QueryEvaluationResult],
    ) -> AggregateEvaluationReport:
        """Compute summary statistical distributions across all query evaluation records."""
        total_q = len(query_results)
        if total_q == 0:
            raise ValueError("Cannot compute aggregate report for 0 query results.")

        # Filter answerable queries for retrieval metrics
        answerable_results = [
            qr for qr in query_results if qr.retrieval_comparison.reranked_metrics.precision_at_k
        ]
        ans_count = max(len(answerable_results), 1)

        # Primary (Reranked) retrieval aggregates
        p1_list = [qr.retrieval_comparison.reranked_metrics.precision_at_k.get(1, 0.0) for qr in answerable_results]
        p3_list = [qr.retrieval_comparison.reranked_metrics.precision_at_k.get(3, 0.0) for qr in answerable_results]
        p5_list = [qr.retrieval_comparison.reranked_metrics.precision_at_k.get(5, 0.0) for qr in answerable_results]
        p10_list = [qr.retrieval_comparison.reranked_metrics.precision_at_k.get(10, 0.0) for qr in answerable_results]

        r1_list = [qr.retrieval_comparison.reranked_metrics.recall_at_k.get(1, 0.0) for qr in answerable_results]
        r3_list = [qr.retrieval_comparison.reranked_metrics.recall_at_k.get(3, 0.0) for qr in answerable_results]
        r5_list = [qr.retrieval_comparison.reranked_metrics.recall_at_k.get(5, 0.0) for qr in answerable_results]
        r10_list = [qr.retrieval_comparison.reranked_metrics.recall_at_k.get(10, 0.0) for qr in answerable_results]

        mrr_list = [qr.retrieval_comparison.reranked_metrics.mrr for qr in answerable_results]

        hr1_list = [qr.retrieval_comparison.reranked_metrics.hit_rate_at_k.get(1, 0.0) for qr in answerable_results]
        hr3_list = [qr.retrieval_comparison.reranked_metrics.hit_rate_at_k.get(3, 0.0) for qr in answerable_results]
        hr5_list = [qr.retrieval_comparison.reranked_metrics.hit_rate_at_k.get(5, 0.0) for qr in answerable_results]
        hr10_list = [qr.retrieval_comparison.reranked_metrics.hit_rate_at_k.get(10, 0.0) for qr in answerable_results]

        # Comparative retrieval table
        methods = {
            "Semantic (FAISS)": [qr.retrieval_comparison.semantic_metrics for qr in answerable_results],
            "Lexical (BM25)": [qr.retrieval_comparison.keyword_metrics for qr in answerable_results],
            "Hybrid Fusion": [qr.retrieval_comparison.hybrid_metrics for qr in answerable_results],
            "Cross-Encoder Reranked": [qr.retrieval_comparison.reranked_metrics for qr in answerable_results],
        }

        method_comparison: Dict[str, Dict[str, float]] = {}
        for m_name, m_list in methods.items():
            method_comparison[m_name] = {
                "precision_at_1": round(sum(m.precision_at_k.get(1, 0.0) for m in m_list) / ans_count, 4),
                "precision_at_3": round(sum(m.precision_at_k.get(3, 0.0) for m in m_list) / ans_count, 4),
                "recall_at_1": round(sum(m.recall_at_k.get(1, 0.0) for m in m_list) / ans_count, 4),
                "recall_at_3": round(sum(m.recall_at_k.get(3, 0.0) for m in m_list) / ans_count, 4),
                "recall_at_5": round(sum(m.recall_at_k.get(5, 0.0) for m in m_list) / ans_count, 4),
                "mrr": round(sum(m.mrr for m in m_list) / ans_count, 4),
                "hit_rate_at_3": round(sum(m.hit_rate_at_k.get(3, 0.0) for m in m_list) / ans_count, 4),
            }

        # Generation & Groundedness aggregates
        mean_ctx_rel = sum(qr.context_relevance.relevance_score for qr in query_results) / total_q
        mean_ans_rel = sum(qr.answer_relevance.relevance_score for qr in query_results) / total_q
        mean_faith = sum(qr.faithfulness.faithfulness_score for qr in query_results) / total_q
        grounded_count = sum(1 for qr in query_results if qr.faithfulness.grounded)
        overall_grounded_rate = grounded_count / total_q

        cit_valid_count = sum(1 for qr in query_results if qr.citation_metrics.citation_valid)
        citation_validity_rate = cit_valid_count / total_q

        unans_results = [qr for qr in query_results if qr.abstention_result and qr.abstention_result.is_unanswerable]
        if unans_results:
            abstention_acc = sum(1 for qr in unans_results if qr.abstention_result.correctly_abstained) / len(unans_results)
        else:
            abstention_acc = 1.0

        # Latency statistics by stage
        stages = [
            "query_preprocessing_ms",
            "query_rewriting_ms",
            "semantic_retrieval_ms",
            "bm25_retrieval_ms",
            "hybrid_fusion_ms",
            "reranking_ms",
            "context_evaluation_ms",
            "llm_generation_ms",
            "citation_generation_ms",
            "groundedness_check_ms",
            "end_to_end_ms",
        ]
        latency_summary: Dict[str, Dict[str, float]] = {}
        for stg in stages:
            stg_values = [getattr(qr.latency, stg) for qr in query_results]
            latency_summary[stg] = compute_latency_statistics(stg_values)

        # Failure mode classification counts
        failure_counts: Dict[str, int] = {}
        failed_ids: List[str] = []
        for qr in query_results:
            if qr.failure_category:
                failure_counts[qr.failure_category] = failure_counts.get(qr.failure_category, 0) + 1
                failed_ids.append(qr.query_id)

        cat_dist = EvaluationDatasetLoader.get_category_distribution(dataset)

        return AggregateEvaluationReport(
            dataset_name=dataset.dataset_name,
            dataset_version=dataset.version,
            timestamp=datetime.now(timezone.utc).isoformat(),
            total_queries=total_q,
            category_distribution=cat_dist,
            mean_precision_at_1=round(sum(p1_list) / ans_count, 4),
            mean_precision_at_3=round(sum(p3_list) / ans_count, 4),
            mean_precision_at_5=round(sum(p5_list) / ans_count, 4),
            mean_precision_at_10=round(sum(p10_list) / ans_count, 4),
            mean_recall_at_1=round(sum(r1_list) / ans_count, 4),
            mean_recall_at_3=round(sum(r3_list) / ans_count, 4),
            mean_recall_at_5=round(sum(r5_list) / ans_count, 4),
            mean_recall_at_10=round(sum(r10_list) / ans_count, 4),
            mean_mrr=round(sum(mrr_list) / ans_count, 4),
            hit_rate_at_1=round(sum(hr1_list) / ans_count, 4),
            hit_rate_at_3=round(sum(hr3_list) / ans_count, 4),
            hit_rate_at_5=round(sum(hr5_list) / ans_count, 4),
            hit_rate_at_10=round(sum(hr10_list) / ans_count, 4),
            method_comparison=method_comparison,
            mean_context_relevance=round(mean_ctx_rel, 4),
            mean_answer_relevance=round(mean_ans_rel, 4),
            mean_faithfulness=round(mean_faith, 4),
            overall_grounded_rate=round(overall_grounded_rate, 4),
            citation_validity_rate=round(citation_validity_rate, 4),
            abstention_accuracy=round(abstention_acc, 4),
            latency_summary=latency_summary,
            failure_counts=failure_counts,
            failed_query_ids=failed_ids,
        )
