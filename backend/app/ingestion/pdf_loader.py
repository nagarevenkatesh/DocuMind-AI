"""PDF document loader and page-by-page text extractor."""

import io
from typing import Any, Dict
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.exceptions import (
    CorruptedFileException,
    DocumentExtractionException,
    EmptyDocumentException,
)
from app.core.logging import get_logger
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult
from app.ingestion.text_cleaner import TextCleaner

logger = get_logger("pdf_loader")


class PdfDocumentLoader(BaseDocumentLoader):
    """Extracts text page-by-page from PDF documents, preserving page numbers."""

    @property
    def supported_extension(self) -> str:
        return "pdf"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        """Parse PDF byte stream and extract cleaned text per page.

        Args:
            file_bytes: Raw binary content of the PDF.
            filename: Original filename for logging.
            extra_params: Optional parser parameters.

        Returns:
            ExtractionResult containing structured pages and aggregated text.

        Raises:
            CorruptedFileException: If PDF is encrypted, corrupted, or unreadable.
            EmptyDocumentException: If no extractable text is found (e.g. scanned image-only PDF).
            DocumentExtractionException: On general parsing failure.
        """
        logger.info(f"Extracting text from PDF: '{filename}' ({len(file_bytes)} bytes)")

        try:
            stream = io.BytesIO(file_bytes)
            reader = PdfReader(stream)
            num_pages = len(reader.pages)

            if num_pages == 0:
                raise EmptyDocumentException(f"PDF document '{filename}' contains 0 pages.")

            extracted_pages = []
            full_text_parts = []
            current_char_offset = 0

            for page_idx, page in enumerate(reader.pages, start=1):
                try:
                    raw_page_text = page.extract_text() or ""
                except Exception as page_err:
                    logger.warning(
                        f"Failed to extract text from page {page_idx} of '{filename}': {page_err}. Skipping page."
                    )
                    raw_page_text = ""

                cleaned_page_text = TextCleaner.clean(raw_page_text)

                if cleaned_page_text:
                    char_start = current_char_offset
                    char_end = char_start + len(cleaned_page_text)
                    current_char_offset = char_end + 2  # account for "\n\n" joiner

                    extracted_pages.append(
                        ExtractedPage(
                            page_number=page_idx,
                            text=cleaned_page_text,
                            char_start=char_start,
                            char_end=char_end,
                            metadata={"page": page_idx},
                        )
                    )
                    full_text_parts.append(cleaned_page_text)
                else:
                    logger.debug(f"Page {page_idx} of '{filename}' is empty or contains non-extractable text.")

            aggregated_text = "\n\n".join(full_text_parts).strip()

            if not aggregated_text:
                logger.warning(
                    f"PDF '{filename}' yielded 0 extractable text characters across {num_pages} pages. "
                    "File may be an image-only/scanned PDF (OCR is not supported in this phase)."
                )
                raise EmptyDocumentException(
                    f"PDF '{filename}' contains no extractable text. Scanned or image-only PDFs "
                    "without embedded text are not supported in this phase (OCR is not currently enabled)."
                )

            logger.info(
                f"PDF extraction successful: '{filename}' ({len(extracted_pages)} non-empty pages, "
                f"{len(aggregated_text)} characters)"
            )

            return ExtractionResult(
                full_text=aggregated_text,
                pages=extracted_pages,
                total_pages=num_pages,
                metadata={
                    "total_pages": num_pages,
                    "extracted_pages": len(extracted_pages),
                    "is_encrypted": reader.is_encrypted,
                },
            )

        except (EmptyDocumentException, CorruptedFileException):
            raise
        except PdfReadError as pdf_err:
            logger.error(f"Corrupted or invalid PDF format in '{filename}': {pdf_err}")
            raise CorruptedFileException(f"The PDF file '{filename}' is corrupted or improperly formatted.")
        except Exception as e:
            logger.exception(f"Unexpected error extracting PDF '{filename}': {e}")
            raise DocumentExtractionException(f"Failed to extract text from PDF '{filename}': {str(e)}")
