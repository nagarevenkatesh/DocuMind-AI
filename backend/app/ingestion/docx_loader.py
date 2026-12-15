import io
import zipfile
from typing import Any, Dict, List
import docx
from docx.opc.exceptions import PackageNotFoundError

from app.core.exceptions import (
    CorruptedFileException,
    DocumentExtractionException,
    EmptyDocumentException,
)
from app.core.logging import get_logger
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult
from app.ingestion.text_cleaner import TextCleaner

logger = get_logger("docx_loader")


class DocxDocumentLoader(BaseDocumentLoader):
    """Extracts structured text, headings, and table content from Microsoft Word (.docx) files."""

    @property
    def supported_extension(self) -> str:
        return "docx"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        """Parse DOCX byte stream, extracting paragraphs and formatted tables in logical order.

        Args:
            file_bytes: Raw binary content of the DOCX file.
            filename: Original filename for logging.
            extra_params: Optional parser parameters.

        Returns:
            ExtractionResult containing structured text blocks.

        Raises:
            CorruptedFileException: If DOCX package is invalid or corrupted.
            EmptyDocumentException: If document contains no extractable text.
            DocumentExtractionException: On parsing error.
        """
        logger.info(f"Extracting text from DOCX ({len(file_bytes)} bytes).")

        try:
            stream = io.BytesIO(file_bytes)
            doc = docx.Document(stream)

            extracted_blocks: List[str] = []
            heading_count = 0
            table_count = len(doc.tables)

            # 1. Extract paragraphs and headings
            for p in doc.paragraphs:
                text = p.text.strip()
                if not text:
                    continue

                # Detect if this paragraph is styled as a heading
                style_name = p.style.name if p.style else ""
                if "heading" in style_name.lower():
                    heading_count += 1
                    extracted_blocks.append(f"\n## {text}\n")
                else:
                    extracted_blocks.append(text)

            # 2. Extract tables in readable key-value format
            for table_idx, table in enumerate(doc.tables, start=1):
                table_lines: List[str] = []
                headers: List[str] = []

                for row_idx, row in enumerate(table.rows):
                    cells = [TextCleaner.clean(cell.text) for cell in row.cells]
                    # Avoid duplicate adjacent cells resulting from merged cells in docx
                    deduped_cells = []
                    for c in cells:
                        if not deduped_cells or c != deduped_cells[-1]:
                            deduped_cells.append(c)

                    if row_idx == 0:
                        headers = deduped_cells
                        table_lines.append(" | ".join(deduped_cells))
                    else:
                        if headers and len(headers) == len(deduped_cells):
                            row_str = " | ".join(f"{h}: {v}" for h, v in zip(headers, deduped_cells) if v)
                        else:
                            row_str = " | ".join(c for c in deduped_cells if c)
                        if row_str.strip():
                            table_lines.append(row_str)

                if table_lines:
                    extracted_blocks.append(f"\n[Table {table_idx}]\n" + "\n".join(table_lines) + "\n")

            raw_combined = "\n\n".join(extracted_blocks)
            cleaned_text = TextCleaner.clean(raw_combined)

            if not cleaned_text:
                logger.warning("DOCX yielded 0 extractable text characters.")
                raise EmptyDocumentException(f"The DOCX document '{filename}' contains no extractable text.")

            # DOCX files do not have explicit physical page breaks without rendering,
            # so treat the entire document as a single continuous section
            extracted_pages = [
                ExtractedPage(
                    page_number=1,
                    text=cleaned_text,
                    char_start=0,
                    char_end=len(cleaned_text),
                    metadata={"headings": heading_count, "tables": table_count},
                )
            ]

            logger.info(
                f"DOCX extraction successful ({heading_count} headings, "
                f"{table_count} tables, {len(cleaned_text)} characters)"
            )

            return ExtractionResult(
                full_text=cleaned_text,
                pages=extracted_pages,
                total_pages=1,
                metadata={
                    "heading_count": heading_count,
                    "table_count": table_count,
                    "paragraph_count": len(doc.paragraphs),
                    "title": doc.core_properties.title or None,
                    "author": doc.core_properties.author or None,
                    "created_at": doc.core_properties.created.isoformat() if doc.core_properties.created else None,
                    "modified_at": doc.core_properties.modified.isoformat() if doc.core_properties.modified else None,
                    "extraction_method": "python-docx",
                },
            )

        except (EmptyDocumentException, CorruptedFileException):
            raise
        except (PackageNotFoundError, zipfile.BadZipFile, KeyError, ValueError) as pkg_err:
            logger.error("Invalid or corrupted DOCX package.")
            raise CorruptedFileException(f"The DOCX file '{filename}' is corrupted or not a valid Word document.")
        except Exception as e:
            logger.error("Unexpected error extracting DOCX.", exc_info=False)
            raise DocumentExtractionException(f"Failed to extract text from DOCX '{filename}': {str(e)}")
