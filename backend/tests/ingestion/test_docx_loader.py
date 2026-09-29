"""Unit tests for DocxDocumentLoader."""

import io
import docx
import pytest
from app.core.exceptions import (
    CorruptedFileException,
    EmptyDocumentException,
)
from app.ingestion.docx_loader import DocxDocumentLoader


def generate_valid_docx_bytes() -> bytes:
    """Generate in-memory DOCX with headings, paragraphs, and tables."""
    doc = docx.Document()
    doc.add_heading("System Architecture", level=1)
    doc.add_paragraph("DocuMind AI uses a decoupled microservices architecture.")
    doc.add_heading("Performance Benchmarks", level=2)
    doc.add_paragraph("Retrieval latency is under 50ms.")

    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Component"
    table.cell(0, 1).text = "Latency SLA"
    table.cell(1, 0).text = "Hybrid Retrieval"
    table.cell(1, 1).text = "35ms"

    stream = io.BytesIO()
    doc.save(stream)
    return stream.getvalue()


def generate_empty_docx_bytes() -> bytes:
    """Generate empty DOCX with no paragraphs or tables."""
    doc = docx.Document()
    stream = io.BytesIO()
    doc.save(stream)
    return stream.getvalue()


def test_docx_loader_success():
    """Verify text, heading, and table extraction from valid DOCX."""
    docx_bytes = generate_valid_docx_bytes()
    loader = DocxDocumentLoader()
    result = loader.load(docx_bytes, "architecture.docx")

    assert "System Architecture" in result.full_text
    assert "DocuMind AI uses a decoupled microservices architecture." in result.full_text
    assert "Performance Benchmarks" in result.full_text
    assert "Hybrid Retrieval" in result.full_text
    assert "35ms" in result.full_text
    assert result.metadata["heading_count"] == 2
    assert result.metadata["table_count"] == 1


def test_docx_loader_empty_document_raises_exception():
    """Verify empty DOCX raises EmptyDocumentException."""
    empty_bytes = generate_empty_docx_bytes()
    loader = DocxDocumentLoader()

    with pytest.raises(EmptyDocumentException):
        loader.load(empty_bytes, "blank.docx")


def test_docx_loader_corrupted_package_raises_exception():
    """Verify non-docx binary raises CorruptedFileException."""
    fake_docx = b"PK\x03\x04corrupted zip payload not a valid word file"
    loader = DocxDocumentLoader()

    with pytest.raises(CorruptedFileException):
        loader.load(fake_docx, "corrupted.docx")
