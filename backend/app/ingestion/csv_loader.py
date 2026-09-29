"""CSV tabular data loader converting tabular rows into descriptive text passages."""

import csv
import io
from typing import Any, Dict, List
from app.core.exceptions import (
    CorruptedFileException,
    DocumentExtractionException,
    EmptyDocumentException,
)
from app.core.logging import get_logger
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult
from app.ingestion.text_cleaner import TextCleaner
from app.ingestion.text_loader import FALLBACK_ENCODINGS

logger = get_logger("csv_loader")


class CsvDocumentLoader(BaseDocumentLoader):
    """Parses CSV files and converts rows into semantically enriched key-value passages."""

    @property
    def supported_extension(self) -> str:
        return "csv"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        """Parse CSV byte stream into descriptive text representations per row.

        Args:
            file_bytes: Raw bytes of the CSV file.
            filename: Original filename.
            extra_params: Optional parser parameters.

        Returns:
            ExtractionResult containing aggregated descriptive text.

        Raises:
            EmptyDocumentException: If CSV is empty or has only headers.
            CorruptedFileException: If CSV parsing fails completely.
        """
        logger.info(f"Loading CSV document: '{filename}' ({len(file_bytes)} bytes)")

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
            raise CorruptedFileException(f"Unable to decode CSV file '{filename}'.")

        stream = io.StringIO(decoded_text.strip())

        # Attempt to detect delimiter (comma, semicolon, tab)
        sample = decoded_text[:2048]
        delimiter = ","
        try:
            sniffer = csv.Sniffer()
            dialect = sniffer.sniff(sample, delimiters=[",", ";", "\t", "|"])
            delimiter = dialect.delimiter
        except Exception:
            delimiter = ","

        try:
            reader = csv.reader(stream, delimiter=delimiter)
            rows = [row for row in reader if any(cell.strip() for cell in row)]

            if not rows:
                raise EmptyDocumentException(f"The CSV file '{filename}' contains no data.")

            headers = [TextCleaner.clean(h) for h in rows[0]]
            if not any(headers):
                raise EmptyDocumentException(f"The CSV file '{filename}' contains no valid column headers.")

            data_rows = rows[1:]
            if not data_rows:
                raise EmptyDocumentException(
                    f"The CSV file '{filename}' contains only headers and no data rows."
                )

            formatted_row_blocks: List[str] = []
            extracted_pages: List[ExtractedPage] = []
            current_offset = 0

            for row_idx, row in enumerate(data_rows, start=1):
                # Build key-value representation for the row
                row_parts = []
                for col_idx, cell_value in enumerate(row):
                    clean_val = TextCleaner.clean(cell_value)
                    if clean_val:
                        header_name = (
                            headers[col_idx] if col_idx < len(headers) and headers[col_idx] else f"Column_{col_idx+1}"
                        )
                        row_parts.append(f"{header_name}: {clean_val}")

                if row_parts:
                    row_text = f"[Row {row_idx}] " + " | ".join(row_parts)
                    char_start = current_offset
                    char_end = char_start + len(row_text)
                    current_offset = char_end + 2  # account for \n\n

                    formatted_row_blocks.append(row_text)
                    extracted_pages.append(
                        ExtractedPage(
                            page_number=row_idx,  # Map row index to page_number for tabular data
                            text=row_text,
                            char_start=char_start,
                            char_end=char_end,
                            metadata={"row_index": row_idx},
                        )
                    )

            aggregated_text = "\n\n".join(formatted_row_blocks).strip()

            if not aggregated_text:
                raise EmptyDocumentException(f"No extractable text found in CSV data rows for '{filename}'.")

            logger.info(
                f"CSV extraction successful: '{filename}' ({len(headers)} columns, "
                f"{len(data_rows)} data rows, delimiter: '{delimiter}')"
            )

            return ExtractionResult(
                full_text=aggregated_text,
                pages=extracted_pages,
                total_pages=len(data_rows),
                metadata={
                    "columns": headers,
                    "column_count": len(headers),
                    "row_count": len(data_rows),
                    "delimiter": delimiter,
                },
            )

        except EmptyDocumentException:
            raise
        except Exception as e:
            logger.exception(f"Error parsing CSV '{filename}': {e}")
            raise DocumentExtractionException(f"Failed to parse CSV '{filename}': {str(e)}")
