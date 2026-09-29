"""Standalone CLI runner for DocuMind AI RAG Evaluation Framework."""

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Add backend directory to sys.path so app imports resolve cleanly
current_dir = Path(__file__).resolve().parent
backend_dir = current_dir.parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Ensure robust stdout encoding on Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.evaluation.evaluator import RAGEvaluator
from app.evaluation.report import EvaluationReportGenerator

logger = get_logger("evaluation.cli")


async def main() -> None:
    """Execute evaluation benchmark and export reports."""
    parser = argparse.ArgumentParser(
        description="DocuMind AI -- RAG Evaluation & Performance Measurement CLI Runner"
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="Path to evaluation benchmark dataset JSON file (default: from configuration)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Directory to save evaluation reports (default: from configuration)",
    )
    parser.add_argument(
        "--output-prefix",
        type=str,
        default="latest_evaluation",
        help="Base prefix for generated JSON and Markdown reports (default: 'latest_evaluation')",
    )

    args = parser.parse_args()
    setup_logging()

    settings = get_settings()
    dataset_path = args.dataset or settings.EVALUATION_DATASET_PATH
    output_dir = args.output_dir or settings.EVALUATION_REPORTS_DIR

    # Resolve relative paths relative to workspace root if needed
    if not os.path.isabs(dataset_path):
        resolved_dataset_path = str((current_dir.parent / dataset_path).resolve())
        if os.path.exists(resolved_dataset_path):
            dataset_path = resolved_dataset_path

    if not os.path.isabs(output_dir):
        output_dir = str((current_dir.parent / output_dir).resolve())

    print("=" * 70)
    print("DocuMind AI -- RAG Evaluation & Performance Measurement")
    print("=" * 70)
    print(f"Benchmark Dataset: {dataset_path}")
    print(f"Report Directory:  {output_dir}")
    print(f"Output Prefix:     {args.output_prefix}")
    print("-" * 70)

    report_gen = EvaluationReportGenerator(output_dir=output_dir)
    evaluator = RAGEvaluator(report_generator=report_gen)

    report, results = await evaluator.run_evaluation(
        dataset_or_path=dataset_path,
        save_reports=True,
        output_prefix=args.output_prefix,
    )

    print("-" * 70)
    print("EVALUATION RESULTS SUMMARY")
    print("-" * 70)
    print(f"Total Queries Evaluated:    {report.total_queries}")
    print(f"Retrieval Mean MRR:          {report.mean_mrr:.4f}")
    print(f"Retrieval Recall@3:          {report.mean_recall_at_3:.4f}")
    print(f"Retrieval Precision@3:       {report.mean_precision_at_3:.4f}")
    print(f"Retrieval Hit Rate@3:        {report.hit_rate_at_3 * 100:.1f}%")
    print(f"Context Relevance:           {report.mean_context_relevance * 100:.1f}%")
    print(f"Answer Point Coverage:       {report.mean_answer_relevance * 100:.1f}%")
    print(f"Factual Groundedness:        {report.mean_faithfulness * 100:.1f}%")
    print(f"Citation Validity Rate:      {report.citation_validity_rate * 100:.1f}%")
    print(f"Abstention Accuracy:         {report.abstention_accuracy * 100:.1f}%")
    print(f"P95 End-to-End Latency:      {report.latency_summary.get('end_to_end_ms', {}).get('p95', 0.0):.2f} ms")
    print("-" * 70)
    print("MULTI-STAGE RETRIEVAL COMPARISON")
    print("-" * 70)
    print(f"{'Method':<25} | {'P@1':<7} | {'P@3':<7} | {'R@3':<7} | {'MRR':<7} | {'Hit@3':<7}")
    print("-" * 70)
    for m_name, m_data in report.method_comparison.items():
        print(
            f"{m_name:<25} | "
            f"{m_data.get('precision_at_1', 0.0):<7.4f} | "
            f"{m_data.get('precision_at_3', 0.0):<7.4f} | "
            f"{m_data.get('recall_at_3', 0.0):<7.4f} | "
            f"{m_data.get('mrr', 0.0):<7.4f} | "
            f"{m_data.get('hit_rate_at_3', 0.0) * 100:<6.1f}%"
        )
    print("-" * 70)
    print(f"[OK] Full JSON report:     {os.path.join(output_dir, f'{args.output_prefix}.json')}")
    print(f"[OK] Full Markdown report: {os.path.join(output_dir, f'{args.output_prefix}.md')}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
