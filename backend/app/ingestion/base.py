"""Abstract base class and contract for document loaders."""

from abc import ABC, abstractmethod
from typing import Any, Dict
from app.ingestion.models import ExtractionResult


class BaseDocumentLoader(ABC):
    """Abstract interface that all format-specific document loaders must implement."""

    @property
    @abstractmethod
    def supported_extension(self) -> str:
        """File extension handled by this loader (e.g. 'pdf', 'docx')."""
        pass

    @abstractmethod
    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        """Extract structured text and page information from raw file bytes.

        Args:
            file_bytes: Raw binary content of the uploaded document.
            filename: Original sanitized filename.
            extra_params: Optional format-specific loader parameters.

        Returns:
            ExtractionResult containing full text and page-level text blocks.

        Raises:
            DocumentExtractionException: If parsing fails.
            EmptyDocumentException: If no extractable text is present.
        """
        pass
