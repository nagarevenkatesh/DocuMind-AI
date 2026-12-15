"""Worksheet-aware XLSX text extraction."""
from io import BytesIO
from typing import Any, Dict

from app.core.exceptions import CorruptedFileException, DocumentExtractionException, EmptyDocumentException
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult


class XlsxDocumentLoader(BaseDocumentLoader):
    @property
    def supported_extension(self) -> str:
        return "xlsx"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        try:
            from openpyxl import load_workbook
            workbook = load_workbook(BytesIO(file_bytes), read_only=True, data_only=False)
            cached = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
        except ImportError as exc:
            raise DocumentExtractionException("XLSX support requires the openpyxl package.") from exc
        except Exception as exc:
            raise CorruptedFileException(f"XLSX file '{filename}' is malformed or unreadable.") from exc
        pages, parts, offset = [], [], 0
        sheet_count = len(workbook.sheetnames)
        try:
            for sheet_index, sheet in enumerate(workbook.worksheets, 1):
                cached_sheet = cached[sheet.title]
                rows = (row for row in sheet.iter_rows() if any(c.value is not None for c in row))
                first_row = next(rows, None)
                if first_row is None:
                    continue
                header_values = [str(c.value).strip() if c.value is not None else f"Column {i+1}" for i, c in enumerate(first_row)]
                rendered = [f"## Sheet: {sheet.title}"]
                row_count = 0
                for row_index, row in enumerate(rows, start=2):
                    row_count += 1
                    values = []
                    for col_index, cell in enumerate(row):
                        value = cell.value
                        if value is None:
                            continue
                        if isinstance(value, str) and value.startswith("="):
                            cached_value = cached_sheet.cell(cell.row, cell.column).value
                            value = f"{value} (cached: {cached_value})" if cached_value is not None else value
                        header = header_values[col_index] if col_index < len(header_values) else f"Column {col_index+1}"
                        values.append(f"{header}: {value}")
                    if values:
                        rendered.append(f"[Row {row_index}] " + " | ".join(values))
                text = "\n".join(rendered)
                if row_count or any(c.value is not None for c in first_row):
                    pages.append(ExtractedPage(page_number=sheet_index, text=text, char_start=offset,
                        char_end=offset + len(text), metadata={"sheet_name": sheet.title, "sheet_index": sheet_index,
                        "row_count": row_count, "headers": header_values, "extraction_method": "openpyxl"}))
                    parts.append(text); offset += len(text) + 2
        finally:
            workbook.close(); cached.close()
        if not parts:
            raise EmptyDocumentException(f"XLSX file '{filename}' has no non-empty worksheet data.")
        return ExtractionResult(full_text="\n\n".join(parts), pages=pages, total_pages=len(pages),
            metadata={"sheet_count": sheet_count, "extraction_method": "openpyxl",
                "title": workbook.properties.title or None, "author": workbook.properties.creator or None,
                "created_at": workbook.properties.created.isoformat() if workbook.properties.created else None,
                "modified_at": workbook.properties.modified.isoformat() if workbook.properties.modified else None})
