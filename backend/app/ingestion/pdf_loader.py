"""PDF document loader and page-by-page text extractor."""

import io
from typing import Any, Dict
from PIL import Image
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
from app.ingestion.ocr import ocr_image
from app.core.config import get_settings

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
        logger.info(f"Extracting text from PDF ({len(file_bytes)} bytes).")

        pdfplumber_doc = None
        fitz_doc = None
        try:
            stream = io.BytesIO(file_bytes)
            reader = PdfReader(stream)
            num_pages = len(reader.pages)
            settings = get_settings()
            try:
                import pdfplumber
                pdfplumber_doc = pdfplumber.open(io.BytesIO(file_bytes))
            except ImportError:
                logger.info("pdfplumber is unavailable; PDF table extraction is disabled.")
            except Exception:
                logger.warning("PDF layout/table extractor could not open the document.")
            if settings.OCR_ENABLED:
                try:
                    import fitz
                    fitz_doc = fitz.open(stream=file_bytes, filetype="pdf")
                except ImportError:
                    logger.warning("PyMuPDF is unavailable; scanned PDF OCR is disabled.")
                except Exception:
                    logger.warning("PDF page renderer could not open the document.")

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
                        f"Failed to extract text from page {page_idx}. Skipping page."
                    )
                    raw_page_text = ""

                cleaned_page_text = TextCleaner.clean(raw_page_text)
                extraction_method = "pypdf"
                ocr_confidence = None
                if len(cleaned_page_text) < 30 and fitz_doc is not None:
                    try:
                        pix = fitz_doc[page_idx - 1].get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
                        image = Image.open(io.BytesIO(pix.tobytes("png")))
                        recognized, ocr_confidence = ocr_image(image)
                        if recognized.strip():
                            cleaned_page_text = TextCleaner.clean(recognized)
                            extraction_method = "tesseract"
                    except Exception as ocr_error:
                        logger.warning("OCR failed for PDF page %s (%s).", page_idx, type(ocr_error).__name__)
                table_text = ""
                rendered_tables = []
                if pdfplumber_doc is not None:
                    try:
                        tables = pdfplumber_doc.pages[page_idx - 1].extract_tables() or []
                        rendered_tables = []
                        for table_idx, table in enumerate(tables, 1):
                            rows = [" | ".join(str(cell or "").strip() for cell in row) for row in table]
                            rows = [row for row in rows if row.replace("|", "").strip()]
                            if rows:
                                rendered_tables.append(f"[Table {table_idx}]\n" + "\n".join(rows))
                        table_text = "\n\n".join(rendered_tables)
                    except Exception:
                        logger.warning("Table extraction failed for PDF page %s.", page_idx)
                if table_text and table_text not in cleaned_page_text:
                    cleaned_page_text = "\n\n".join(filter(None, [cleaned_page_text, table_text]))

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
                            metadata={"page": page_idx, "extraction_method": extraction_method,
                                      "ocr": extraction_method == "tesseract", "ocr_confidence": ocr_confidence,
                                      "table_count": len(rendered_tables) if pdfplumber_doc is not None else 0},
                        )
                    )
                    full_text_parts.append(cleaned_page_text)
                else:
                    logger.debug(f"Page {page_idx} is empty or contains non-extractable text.")

            aggregated_text = "\n\n".join(full_text_parts).strip()

            if not aggregated_text:
                logger.warning(
                    f"PDF yielded 0 extractable text characters across {num_pages} pages. "
                    "File may be an image-only/scanned PDF or OCR did not return readable text."
                )
                if not settings.OCR_ENABLED:
                    ocr_note = "OCR is not enabled; configure OCR_ENABLED and Tesseract for scanned pages."
                elif fitz_doc is None:
                    ocr_note = "OCR is enabled but the PDF renderer is unavailable; install PyMuPDF and Tesseract."
                else:
                    ocr_note = "OCR was attempted but no readable text was recognized."
                raise EmptyDocumentException(
                    f"PDF '{filename}' contains no extractable text. Scanned or image-only PDFs "
                    f"without extractable embedded or OCR text cannot be indexed. {ocr_note}"
                )

            logger.info(
                f"PDF extraction successful ({len(extracted_pages)} non-empty pages, "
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
                    "title": getattr(reader.metadata, "title", None) if reader.metadata else None,
                    "author": getattr(reader.metadata, "author", None) if reader.metadata else None,
                    "creation_date": str(getattr(reader.metadata, "creation_date", "")) or None if reader.metadata else None,
                    "extraction_method": "pypdf+pdfplumber" if pdfplumber_doc is not None else "pypdf",
                    "ocr_required": any(page.metadata.get("ocr") for page in extracted_pages),
                    "ocr_succeeded": all(page.metadata.get("ocr_confidence") is not None for page in extracted_pages if page.metadata.get("ocr")) if any(page.metadata.get("ocr") for page in extracted_pages) else None,
                    "table_count": sum(int(page.metadata.get("table_count", 0)) for page in extracted_pages),
                },
            )

        except (EmptyDocumentException, CorruptedFileException):
            raise
        except PdfReadError as pdf_err:
            logger.error("Corrupted or invalid PDF format.")
            raise CorruptedFileException(f"The PDF file '{filename}' is corrupted or improperly formatted.")
        except Exception as e:
            logger.error("Unexpected error extracting PDF.", exc_info=False)
            raise DocumentExtractionException(f"Failed to extract text from PDF '{filename}': {str(e)}")
        finally:
            if pdfplumber_doc is not None:
                pdfplumber_doc.close()
            if fitz_doc is not None:
                fitz_doc.close()
