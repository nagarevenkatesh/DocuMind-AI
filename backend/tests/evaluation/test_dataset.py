"""Unit tests for dataset loading, validation, and schema consistency."""

import pytest
from app.evaluation.dataset import EvaluationDataset, EvaluationDatasetLoader, ReferenceDocument
from app.evaluation.models import EvaluationQuery, QueryCategory


def test_dataset_loader_valid():
    """Verify loading and parsing valid dataset dictionary."""
    data = {
        "dataset_name": "test-dataset",
        "version": "1.0.0",
        "description": "Test dataset",
        "documents": [
            {
                "document_id": "doc-1",
                "filename": "doc1.txt",
                "content": "This is sample document content.",
                "source_type": "txt",
            }
        ],
        "queries": [
            {
                "query_id": "q1",
                "question": "What is in doc 1?",
                "category": "factual",
                "difficulty": "easy",
                "document_ids": ["doc-1"],
                "relevant_chunk_ids": ["c1"],
                "expected_answer_points": ["sample document"],
                "expected_abstention": False,
            }
        ],
    }

    dataset = EvaluationDatasetLoader.load_from_dict(data)
    assert dataset.dataset_name == "test-dataset"
    assert len(dataset.documents) == 1
    assert len(dataset.queries) == 1
    assert dataset.queries[0].category == QueryCategory.FACTUAL


def test_dataset_loader_validation_errors():
    """Verify validation warnings on missing ground truths and duplicates."""
    dataset = EvaluationDataset(
        dataset_name="flawed-dataset",
        version="1.0.0",
        documents=[],
        queries=[
            EvaluationQuery(
                query_id="q1",
                question="",  # Empty question
                category=QueryCategory.FACTUAL,
                relevant_chunk_ids=[],
                expected_answer_points=[],  # Missing ground truths on non-abstention
            ),
            EvaluationQuery(
                query_id="q1",  # Duplicate ID
                question="Valid question",
                category=QueryCategory.SEMANTIC,
                relevant_chunk_ids=["c1"],
                expected_answer_points=["point"],
            ),
        ],
    )

    errors = EvaluationDatasetLoader.validate(dataset)
    assert any("empty question" in e for e in errors)
    assert any("Duplicate query_id" in e for e in errors)
    assert any("missing both relevant_chunk_ids" in e for e in errors)


def test_category_distribution():
    """Verify query category counting utility."""
    dataset = EvaluationDataset(
        dataset_name="cat-dataset",
        version="1.0.0",
        documents=[],
        queries=[
            EvaluationQuery(
                query_id="q1",
                question="Query 1",
                category=QueryCategory.FACTUAL,
                relevant_chunk_ids=["c1"],
            ),
            EvaluationQuery(
                query_id="q2",
                question="Query 2",
                category=QueryCategory.FACTUAL,
                relevant_chunk_ids=["c2"],
            ),
            EvaluationQuery(
                query_id="q3",
                question="Query 3",
                category=QueryCategory.UNANSWERABLE,
                expected_abstention=True,
            ),
        ],
    )

    dist = EvaluationDatasetLoader.get_category_distribution(dataset)
    assert dist["factual"] == 2
    assert dist["unanswerable"] == 1
