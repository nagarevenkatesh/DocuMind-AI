"""Markdown (.md) document loader preserving semantic headers and structure."""

import re
from typing import Any, Dict
from app.core.exceptions import (
    CorruptedFileException,
    EmptyDocumentException,
)
from app.core.logging import get_logger
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult
from app.ingestion.text_cleaner import TextCleaner
from app.ingestion.text_loader import FALLBACK_ENCODINGS

logger = get_logger("markdown_loader")


class MarkdownDocumentLoader(BaseDocumentLoader):
    """Extracts Markdown content while preserving semantic heading hierarchies."""

    @property
    def supported_extension(self) -> str:
        return "md"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        """Parse Markdown file, preserving headings and structural elements.

        Args:
            file_bytes: Raw bytes of the markdown document.
            filename: Original filename.
            extra_params: Optional parser parameters.

        Returns:
            ExtractionResult containing cleaned structured Markdown.

        Raises:
            EmptyDocumentException: If file is empty.
            CorruptedFileException: If decoding fails.
        """
        logger.info(f"Loading Markdown document: '{filename}' ({len(file_bytes)} bytes)")

        decoded_text = None
        used_encoding = None

        for enc in FALLBACK_ENCODINGS:
            try:
                decoded_text = file_bytes.decode(enc)
                used_encoding = enc
                break
            except (UnicodeDecodeError, LookupError):
                continue

        if decoded_text is None:
            raise CorruptedFileException(f"Unable to decode Markdown file '{filename}'.")

        # Clean whitespace while respecting markdown header formatting
        cleaned_text = TextCleaner.clean(decoded_text)

        if not cleaned_text:
            raise EmptyDocumentException(f"The Markdown file '{filename}' contains no extractable content.")

        # Count markdown headings for metadata
        headers = re.findall(r"^#{1,6}\s+(.+)$", cleaned_text, re.MULTILINE)

        logger.info(
            f"Markdown loaded successfully: '{filename}' ({len(headers)} headings, {len(cleaned_text)} chars)"
        )

        pages = [
            ExtractedPage(
                page_number=1,
                text=cleaned_text,
                char_start=0,
                char_end=len(cleaned_text),
                metadata={"headings": headers, "heading_count": len(headers)},
            )
        ]

        return ExtractionResult(
            full_text=cleaned_text,
            pages=pages,
            total_pages=1,
            metadata={"headings": headers, "heading_count": len(headers), "encoding": used_encoding},
        )
