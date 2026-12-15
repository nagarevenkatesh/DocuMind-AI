"""Slide-aware PowerPoint extraction, including tables."""
from io import BytesIO
from typing import Any, Dict

from app.core.exceptions import CorruptedFileException, DocumentExtractionException, EmptyDocumentException
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult


class PptxDocumentLoader(BaseDocumentLoader):
    @property
    def supported_extension(self) -> str:
        return "pptx"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        try:
            from pptx import Presentation
            presentation = Presentation(BytesIO(file_bytes))
        except ImportError as exc:
            raise DocumentExtractionException("PPTX support requires the python-pptx package.") from exc
        except Exception as exc:
            raise CorruptedFileException(f"PPTX file '{filename}' is malformed or unreadable.") from exc
        pages, parts, offset = [], [], 0
        for slide_index, slide in enumerate(presentation.slides, 1):
            blocks = []
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False):
                    text = "\n".join(p.text for p in shape.text_frame.paragraphs if p.text.strip()).strip()
                    if text:
                        blocks.append(text)
                if getattr(shape, "has_table", False):
                    rows = [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                    if rows:
                        blocks.append("[Table]\n" + "\n".join(" | ".join(row) for row in rows))
            if not blocks:
                continue
            text = f"## Slide {slide_index}\n" + "\n\n".join(blocks)
            pages.append(ExtractedPage(page_number=slide_index, text=text, char_start=offset,
                char_end=offset + len(text), metadata={"slide_number": slide_index, "extraction_method": "python-pptx"}))
            parts.append(text); offset += len(text) + 2
        if not parts:
            raise EmptyDocumentException(f"PPTX file '{filename}' contains no extractable slide text or tables.")
        return ExtractionResult(full_text="\n\n".join(parts), pages=pages, total_pages=len(pages),
            metadata={"slide_count": len(presentation.slides), "extraction_method": "python-pptx",
                "title": presentation.core_properties.title or None,
                "author": presentation.core_properties.author or None,
                "created_at": presentation.core_properties.created.isoformat() if presentation.core_properties.created else None,
                "modified_at": presentation.core_properties.modified.isoformat() if presentation.core_properties.modified else None})
