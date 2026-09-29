"""Plain text (.txt) document loader and encoding handler."""

from typing import Any, Dict
from app.core.exceptions import (
    CorruptedFileException,
    DocumentExtractionException,
    EmptyDocumentException,
)
from app.core.logging import get_logger
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult
from app.ingestion.text_cleaner import TextCleaner

logger = get_logger("text_loader")

FALLBACK_ENCODINGS = ["utf-8", "utf-8-sig", "latin-1", "cp1252", "utf-16"]


class TextDocumentLoader(BaseDocumentLoader):
    """Loads plain text (.txt) files with multi-encoding fallback support."""

    @property
    def supported_extension(self) -> str:
        return "txt"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        """Decode and clean plain text content from raw bytes.

        Args:
            file_bytes: Raw text file bytes.
            filename: Original filename.
            extra_params: Optional parser parameters.

        Returns:
            ExtractionResult containing cleaned document text.

        Raises:
            EmptyDocumentException: If text file contains only whitespace.
            CorruptedFileException: If decoding fails across all attempted encodings.
        """
        logger.info(f"Loading plain text document: '{filename}' ({len(file_bytes)} bytes)")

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
            logger.error(f"Failed to decode text file '{filename}' with any standard encoding.")
            raise CorruptedFileException(
                f"Unable to decode text file '{filename}'. Please ensure the file is encoded in standard UTF-8."
            )

        cleaned_text = TextCleaner.clean(decoded_text)

        if not cleaned_text:
            logger.warning(f"Text file '{filename}' contains no printable characters.")
            raise EmptyDocumentException(f"The text file '{filename}' is empty or contains only whitespace.")

        logger.info(f"Text file loaded successfully: '{filename}' (encoding: {used_encoding}, {len(cleaned_text)} chars)")

        pages = [
            ExtractedPage(
                page_number=1,
                text=cleaned_text,
                char_start=0,
                char_end=len(cleaned_text),
                metadata={"encoding": used_encoding},
            )
        ]

        return ExtractionResult(
            full_text=cleaned_text,
            pages=pages,
            total_pages=1,
            metadata={"encoding": used_encoding, "character_count": len(cleaned_text)},
        )
