"""Document Ingestion Package & Loader Registry."""

from typing import Dict, Type
from app.core.exceptions import UnsupportedFileTypeException
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.chunker import RecursiveCharacterChunker
from app.ingestion.csv_loader import CsvDocumentLoader
from app.ingestion.docx_loader import DocxDocumentLoader
from app.ingestion.file_validator import FileValidator
from app.ingestion.markdown_loader import MarkdownDocumentLoader
from app.ingestion.models import (
    DocumentChunk,
    ExtractedPage,
    ExtractionResult,
    IngestedDocument,
    SupportedFileType,
)
from app.ingestion.pdf_loader import PdfDocumentLoader
from app.ingestion.text_cleaner import TextCleaner
from app.ingestion.text_loader import TextDocumentLoader
from app.ingestion.xlsx_loader import XlsxDocumentLoader
from app.ingestion.pptx_loader import PptxDocumentLoader
from app.ingestion.image_loader import ImageDocumentLoader


class LoaderFactory:
    """Factory registry mapping file extensions to specialized BaseDocumentLoader instances."""

    _loaders: Dict[str, BaseDocumentLoader] = {
        "pdf": PdfDocumentLoader(),
        "docx": DocxDocumentLoader(),
        "txt": TextDocumentLoader(),
        "md": MarkdownDocumentLoader(),
        "csv": CsvDocumentLoader(),
        "xlsx": XlsxDocumentLoader(),
        "pptx": PptxDocumentLoader(),
        "png": ImageDocumentLoader(), "jpg": ImageDocumentLoader(), "jpeg": ImageDocumentLoader(),
        "tif": ImageDocumentLoader(), "tiff": ImageDocumentLoader(),
    }

    @classmethod
    def get_loader(cls, file_type: str) -> BaseDocumentLoader:
        """Retrieve the loader instance registered for the given file extension.

        Args:
            file_type: Extension string (e.g. 'pdf', 'docx').

        Returns:
            Instance of BaseDocumentLoader.

        Raises:
            UnsupportedFileTypeException: If no loader is registered for the extension.
        """
        normalized_ext = file_type.lstrip(".").lower()
        loader = cls._loaders.get(normalized_ext)
        if not loader:
            raise UnsupportedFileTypeException(
                f"No loader registered for file extension '.{normalized_ext}'."
            )
        return loader


__all__ = [
    "BaseDocumentLoader",
    "CsvDocumentLoader",
    "DocxDocumentLoader",
    "DocumentChunk",
    "ExtractedPage",
    "ExtractionResult",
    "FileValidator",
    "IngestedDocument",
    "ImageDocumentLoader",
    "LoaderFactory",
    "MarkdownDocumentLoader",
    "PdfDocumentLoader",
    "RecursiveCharacterChunker",
    "SupportedFileType",
    "TextCleaner",
    "TextDocumentLoader",
    "XlsxDocumentLoader",
    "PptxDocumentLoader",
]
