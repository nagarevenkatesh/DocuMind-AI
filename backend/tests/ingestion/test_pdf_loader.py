"""Unit tests for PdfDocumentLoader."""

import io
import pytest
from pypdf import PdfWriter
from app.core.exceptions import (
    CorruptedFileException,
    EmptyDocumentException,
)
from app.ingestion.pdf_loader import PdfDocumentLoader


def generate_valid_pdf_bytes(text: str = "DocuMind AI Test PDF Document") -> bytes:
    """Generate a valid in-memory PDF containing readable text."""
    pdf_template = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length " + str(len(text) + 36).encode() + b" >>\nstream\n"
        b"BT /F1 12 Tf 72 712 Td (" + text.encode("latin1") + b") Tj ET\n"
        b"endstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        b"xref\n0 6\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"0000000262 00000 n \n"
        b"0000000356 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\n"
        b"startxref\n435\n%%EOF"
    )
    return pdf_template


def generate_empty_blank_pdf_bytes() -> bytes:
    """Generate a PDF containing a blank page with no text content."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    stream = io.BytesIO()
    writer.write(stream)
    return stream.getvalue()


def test_pdf_loader_single_page_success():
    """Verify text extraction from a valid single-page PDF."""
    pdf_bytes = generate_valid_pdf_bytes("DocuMind AI Technical Specification")
    loader = PdfDocumentLoader()
    result = loader.load(pdf_bytes, "tech_spec.pdf")

    assert "DocuMind AI Technical Specification" in result.full_text
    assert result.total_pages == 1
    assert len(result.pages) == 1
    assert result.pages[0].page_number == 1
    assert result.pages[0].char_start == 0


def test_pdf_loader_blank_scanned_raises_empty_document_exception():
    """Verify that an image-only/blank PDF with no text raises EmptyDocumentException."""
    blank_pdf = generate_empty_blank_pdf_bytes()
    loader = PdfDocumentLoader()

    with pytest.raises(EmptyDocumentException) as exc_info:
        loader.load(blank_pdf, "scanned_image.pdf")

    assert "no extractable text" in str(exc_info.value).lower()
    assert "ocr is not" in str(exc_info.value).lower()


def test_pdf_loader_corrupted_bytes_raises_exception():
    """Verify corrupted PDF bytes raise CorruptedFileException."""
    corrupted_bytes = b"%PDF-1.4\nCorrupted content without valid objects or xref table"
    loader = PdfDocumentLoader()

    with pytest.raises(CorruptedFileException):
        loader.load(corrupted_bytes, "corrupted.pdf")
