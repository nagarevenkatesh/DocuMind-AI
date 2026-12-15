"""Pydantic schemas for Document Summarization and Cross-Document Comparison intelligence."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.rag import RAGSource


class DocumentSummaryContent(BaseModel):
    """Structured breakdown of document content."""

    executive_summary: str = Field(..., description="High-level narrative summary of document")
    key_points: List[str] = Field(default_factory=list, description="Extracted bullet key points")
    main_topics: List[str] = Field(default_factory=list, description="Primary thematic topics")
    important_findings: List[str] = Field(default_factory=list, description="Key data points or findings")
    conclusions: List[str] = Field(default_factory=list, description="Explicit conclusions reached")
    limitations_or_risks: List[str] = Field(default_factory=list, description="Identified risks, caveats, or limitations")
    action_items: List[str] = Field(default_factory=list, description="Action items or recommendations")
    key_entities: List[str] = Field(default_factory=list, description="Important entities named in the source")
    important_dates: List[str] = Field(default_factory=list, description="Dates explicitly stated in the source")
    important_figures: List[str] = Field(default_factory=list, description="Quantities and figures explicitly stated in the source")


class DocumentSummaryResponse(BaseModel):
    """API response schema for document summarization."""

    document_id: str = Field(..., description="Target document ID")
    filename: str = Field(..., description="Original filename")
    summary: DocumentSummaryContent = Field(..., description="Structured summary content")
    sources: List[RAGSource] = Field(default_factory=list, description="Chunk citations grounding the summary")
    total_chunks_processed: int = Field(..., description="Number of chunks analyzed")
    generation_mode: str = Field("llm", description="llm or clearly labelled extractive fallback")
    section: Optional[str] = Field(None, description="Requested section filter, when provided")


class ConflictItem(BaseModel):
    """Represents a factual or numerical conflict between two compared documents."""

    topic: Optional[str] = Field(None, description="Topic or parameter name")
    description: Optional[str] = Field(None, description="Explanation of the discrepancy")
    document_a_statement: Optional[str] = Field(None, description="Statement in Document A")
    document_b_statement: Optional[str] = Field(None, description="Statement in Document B")


class DocumentComparisonRequest(BaseModel):
    """Request payload for comparing two or more documents."""

    document_ids: List[str] = Field(
        ...,
        min_length=2,
        description="List of document IDs to compare (minimum 2 distinct IDs)",
        example=["doc_12345", "doc_67890"],
    )


class DocumentComparisonResponse(BaseModel):
    """API response schema for cross-document comparison."""

    document_ids: List[str] = Field(..., description="Analyzed document IDs")
    document_names: List[str] = Field(..., description="Analyzed document filenames")
    overall_summary: str = Field(..., description="Overview narrative comparing the documents")
    similarities: List[str] = Field(default_factory=list, description="Shared facts, policies, or topics")
    differences: List[str] = Field(default_factory=list, description="Key differences between the documents")
    common_topics: List[str] = Field(default_factory=list, description="Intersecting topics analyzed")
    document_a_unique_points: List[str] = Field(default_factory=list, description="Points unique to first document")
    document_b_unique_points: List[str] = Field(default_factory=list, description="Points unique to second document")
    conflicts_or_inconsistencies: List[ConflictItem] = Field(default_factory=list, description="Direct factual conflicts detected")
    important_changes: List[str] = Field(default_factory=list, description="Key changes or version updates")
    sources: List[RAGSource] = Field(default_factory=list, description="Citations grounding comparison findings")
    document_findings: Dict[str, List[str]] = Field(default_factory=dict, description="Per-document findings keyed by document ID")
    generation_mode: str = Field("llm", description="llm or explicitly labelled fallback")
