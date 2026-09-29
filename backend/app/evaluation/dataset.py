"""Dataset loading, validation, and schema definitions for RAG evaluation."""

import json
import os
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ValidationError

from app.core.logging import get_logger
from app.evaluation.models import EvaluationQuery, QueryCategory

logger = get_logger("evaluation.dataset")


class ReferenceDocument(BaseModel):
    """Reference document schema bundled with evaluation dataset."""

    document_id: str
    filename: str
    content: str
    source_type: str = "txt"
    chunks: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="Optional explicit pre-defined chunks with chunk_id"
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EvaluationDataset(BaseModel):
    """Full structured evaluation dataset schema."""

    dataset_name: str = Field("documind-eval-benchmark", description="Name of evaluation dataset")
    version: str = Field("1.0.0", description="Dataset semantic version")
    description: str = Field("", description="Detailed benchmark description")
    documents: List[ReferenceDocument] = Field(
        default_factory=list, description="Ground truth benchmark documents"
    )
    queries: List[EvaluationQuery] = Field(
        default_factory=list, description="Evaluation benchmark queries"
    )


class EvaluationDatasetLoader:
    """Loads and validates evaluation datasets from JSON files or dictionaries."""

    @staticmethod
    def load_from_file(file_path: str) -> EvaluationDataset:
        """Load and validate an evaluation dataset from a JSON file path."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Evaluation dataset file not found at: '{file_path}'")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as err:
            raise ValueError(f"Malformed JSON in evaluation dataset '{file_path}': {err}")

        return EvaluationDatasetLoader.load_from_dict(data)

    @staticmethod
    def load_from_dict(data: Dict[str, Any]) -> EvaluationDataset:
        """Validate and parse dataset dictionary into EvaluationDataset model."""
        try:
            dataset = EvaluationDataset.model_validate(data)
        except ValidationError as err:
            raise ValueError(f"Evaluation dataset schema validation failed: {err}")

        validation_errors = EvaluationDatasetLoader.validate(dataset)
        if validation_errors:
            error_msg = "; ".join(validation_errors)
            logger.warning(f"Evaluation dataset warnings: {error_msg}")

        return dataset

    @staticmethod
    def validate(dataset: EvaluationDataset) -> List[str]:
        """Check for semantic consistency, duplicate IDs, and missing ground truths."""
        errors: List[str] = []
        seen_query_ids = set()

        if not dataset.queries:
            errors.append("Dataset contains 0 evaluation queries.")

        for q in dataset.queries:
            if not q.query_id or not q.query_id.strip():
                errors.append("Query item has empty query_id.")
            elif q.query_id in seen_query_ids:
                errors.append(f"Duplicate query_id found: '{q.query_id}'.")
            seen_query_ids.add(q.query_id)

            if not q.question or not q.question.strip():
                errors.append(f"Query '{q.query_id}' has empty question string.")

            # If not expected to abstain, verify ground truth is specified
            if not q.expected_abstention and not q.relevant_chunk_ids and not q.expected_answer_points:
                errors.append(
                    f"Answerable query '{q.query_id}' is missing both relevant_chunk_ids and expected_answer_points."
                )

        return errors

    @staticmethod
    def get_category_distribution(dataset: EvaluationDataset) -> Dict[str, int]:
        """Compute the count of queries across categories."""
        dist: Dict[str, int] = {}
        for q in dataset.queries:
            cat_key = q.category.value if isinstance(q.category, QueryCategory) else str(q.category)
            dist[cat_key] = dist.get(cat_key, 0) + 1
        return dist
