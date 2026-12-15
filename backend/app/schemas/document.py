"""Pydantic schemas for document ingestion API requests and responses."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ChunkResponse(BaseModel):
    """Schema representing an individual document chunk."""

    chunk_id: str = Field(..., description="Unique UUID of the chunk")
    document_id: str = Field(..., description="Parent document UUID")
    chunk_index: int = Field(..., description="0-indexed position within document")
    content: str = Field(..., description="Cleaned chunk text content")
    char_start: int = Field(..., description="Starting character offset in full text")
    char_end: int = Field(..., description="Ending character offset in full text")
    token_count: int = Field(..., description="Approximate token count")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Preserved chunk provenance metadata")


class DocumentUploadResponse(BaseModel):
    """Schema returned after a document has been successfully ingested and processed."""

    document_id: str = Field(..., description="Unique UUID assigned to the document")
    original_filename: str = Field(..., description="Original filename uploaded by the user")
    file_type: str = Field(..., description="Normalized file format ('pdf', 'docx', etc.)")
    file_size_bytes: int = Field(..., description="Size of the uploaded file in bytes")
    status: str = Field("PROCESSED", description="Ingestion processing status")
    chunk_count: int = Field(..., description="Total number of chunks produced")
    chunks_preview: List[ChunkResponse] = Field(
        default_factory=list,
        description="First few generated chunks for immediate UI/API inspection",
    )
    message: str = Field(
        "Document validated, extracted, and chunked successfully.",
        description="User-friendly status message",
    )
    version_number: int = 1
    duplicate_of_document_id: Optional[str] = None


class DocumentDetailResponse(BaseModel):
    """Schema returned when requesting full details of a specific ingested document."""

    document_id: str = Field(..., description="Document UUID")
    original_filename: str = Field(..., description="Original filename")
    file_type: str = Field(..., description="File format extension")
    file_size_bytes: int = Field(..., description="Raw file size in bytes")
    upload_timestamp: datetime = Field(..., description="UTC upload timestamp")
    extracted_text_preview: str = Field(..., description="First 500 characters of extracted text")
    chunk_count: int = Field(..., description="Total chunks in document")
    chunks: List[ChunkResponse] = Field(default_factory=list, description="All chunks in the document")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Document metadata")
    status: str = "PROCESSED"
    failure_reason: Optional[str] = None
    version_number: int = 1
    file_sha256: Optional[str] = None


class DocumentSummaryItem(BaseModel):
    """Concise metadata schema for document listing."""

    document_id: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    chunk_count: int
    upload_timestamp: datetime
    status: str = "PROCESSED"
    version_number: int = 1
    quality_warnings: List[str] = Field(default_factory=list)


class DocumentListResponse(BaseModel):
    """Schema returned when querying list of ingested documents."""

    total: int = Field(..., description="Total count of ingested documents")
    items: List[DocumentSummaryItem] = Field(default_factory=list, description="Document summary items")
