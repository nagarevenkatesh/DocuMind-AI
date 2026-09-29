"""Integration tests for master RAGEvaluator orchestration flow."""

import os
import shutil
import tempfile
import pytest
from app.evaluation.dataset import EvaluationDataset, ReferenceDocument
from app.evaluation.evaluator import RAGEvaluator
from app.evaluation.models import EvaluationQuery, QueryCategory
from app.evaluation.report import EvaluationReportGenerator


@pytest.mark.asyncio
async def test_ragevaluator_end_to_end_flow():
    """Verify complete evaluation execution, metrics aggregation, and report generation."""
    temp_dir = tempfile.mkdtemp()
    try:
        report_gen = EvaluationReportGenerator(output_dir=temp_dir)
        evaluator = RAGEvaluator(report_generator=report_gen)

        dataset = EvaluationDataset(
            dataset_name="mini-test-benchmark",
            version="1.0.0",
            description="Integration test benchmark",
            documents=[
                ReferenceDocument(
                    document_id="doc-test-1",
                    filename="test_policy.txt",
                    content="Company policy requires all employees to rotate their passwords every 90 days. Full-disk encryption with AES-256 is mandatory.",
                    chunks=[
                        {
                            "chunk_id": "c-test-001",
                            "content": "Company policy requires all employees to rotate their passwords every 90 days. Full-disk encryption with AES-256 is mandatory.",
                        }
                    ],
                )
            ],
            queries=[
                EvaluationQuery(
                    query_id="q-test-01",
                    question="How often must passwords be rotated under company policy?",
                    category=QueryCategory.FACTUAL,
                    difficulty="easy",
                    document_ids=["doc-test-1"],
                    relevant_chunk_ids=["c-test-001"],
                    expected_answer_points=["90 days", "rotate", "passwords"],
                    expected_abstention=False,
                ),
                EvaluationQuery(
                    query_id="q-test-02",
                    question="What is the policy for extraterrestrial relocation reimbursement?",
                    category=QueryCategory.UNANSWERABLE,
                    difficulty="easy",
                    document_ids=[],
                    relevant_chunk_ids=[],
                    expected_answer_points=[],
                    expected_abstention=True,
                ),
            ],
        )

        report, results = await evaluator.run_evaluation(
            dataset_or_path=dataset,
            save_reports=True,
            output_prefix="test_eval",
        )

        assert report.total_queries == 2
        assert len(results) == 2
        assert report.dataset_name == "mini-test-benchmark"
        assert report.mean_mrr >= 0.0
        assert "end_to_end_ms" in report.latency_summary

        # Check generated files
        json_file = os.path.join(temp_dir, "test_eval.json")
        md_file = os.path.join(temp_dir, "test_eval.md")
        assert os.path.exists(json_file)
        assert os.path.exists(md_file)

        with open(md_file, "r", encoding="utf-8") as f:
            md_content = f.read()
            assert "DocuMind AI — RAG Evaluation & Performance Report" in md_content
            assert "Comparative Multi-Stage Retrieval Performance" in md_content

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
