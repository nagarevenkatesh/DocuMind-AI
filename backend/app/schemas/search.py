"""Pydantic schemas for semantic vector search requests and responses."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    """Schema for incoming semantic search queries."""

    query: str = Field(
        ...,
        min_length=1,
        description="Search query or question",
        example="What are the key findings of the project?",
    )
    top_k: int = Field(
        5,
        ge=1,
        le=20,
        description="Number of most relevant chunks to retrieve",
        example=5,
    )
    document_id: Optional[str] = Field(
        None,
        description="Optional filter to restrict search to a specific document UUID",
    )


class SearchResultItem(BaseModel):
    """Schema representing an individual retrieved document chunk with similarity score."""

    chunk_id: str = Field(..., description="Unique UUID of the retrieved chunk")
    document_id: str = Field(..., description="Parent document UUID")
    original_filename: str = Field(..., description="Source filename")
    page_number: Optional[int] = Field(None, description="Source page number where available")
    chunk_index: int = Field(..., description="0-indexed position within source document")
    content: str = Field(..., description="Cleaned chunk text passage")
    score: float = Field(
        ...,
        description="Cosine similarity score (higher = more semantically similar)",
        example=0.842,
    )
    source_type: str = Field(..., description="Document source format ('pdf', 'docx', etc.)")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional preserved chunk metadata")


class SearchResponse(BaseModel):
    """Top-level semantic search result payload."""

    query: str = Field(..., description="Original user search query")
    total_results: int = Field(..., description="Number of relevant chunks retrieved")
    results: List[SearchResultItem] = Field(default_factory=list, description="Ranked list of relevant chunks")
