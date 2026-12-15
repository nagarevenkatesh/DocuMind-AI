"""Data models and schemas for hybrid retrieval, fusion, and reranking."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RetrievalCandidate(BaseModel):
    """
    Standardized internal candidate representation for all retrieval methods
    (Dense Semantic, BM25 Keyword, Fused, and Reranked).
    """

    chunk_id: str = Field(..., description="Unique chunk UUID")
    document_id: str = Field(..., description="Parent document UUID")
    user_id: str = Field(..., description="Owning user UUID used for authorization filtering")
    filename: str = Field(..., description="Source filename")
    page_number: Optional[int] = Field(None, description="Page number where available")
    chunk_index: int = Field(..., description="0-indexed position within source document")
    content: str = Field(..., description="Passage text content")
    source_type: str = Field("txt", description="Document source format ('pdf', 'docx', etc.)")
    score: float = Field(..., description="Current primary ranking score")

    # Explainability and debug breakdown scores
    semantic_score: Optional[float] = Field(None, description="Raw dense cosine similarity score")
    bm25_score: Optional[float] = Field(None, description="Raw BM25 lexical score")
    normalized_semantic_score: Optional[float] = Field(
        None, description="Min-max normalized dense score [0.0, 1.0]"
    )
    normalized_bm25_score: Optional[float] = Field(
        None, description="Min-max normalized BM25 score [0.0, 1.0]"
    )
    fusion_score: Optional[float] = Field(
        None, description="Combined fusion score (weighted or RRF)"
    )
    reranker_score: Optional[float] = Field(
        None, description="Cross-encoder relevance logit or probability"
    )

    retrieval_methods: List[str] = Field(
        default_factory=list,
        description="Methods that retrieved this chunk ('semantic', 'bm25', 'hybrid')",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Preserved provenance metadata"
    )

    @property
    def original_filename(self) -> str:
        """Alias for filename compatibility."""
        return self.filename

    @property
    def text(self) -> str:
        """Alias for content compatibility."""
        return self.content
