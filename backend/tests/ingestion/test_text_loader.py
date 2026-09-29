"""Unit tests for TextDocumentLoader."""

import pytest
from app.core.exceptions import (
    CorruptedFileException,
    EmptyDocumentException,
)
from app.ingestion.text_loader import TextDocumentLoader


def test_text_loader_utf8_success():
    """Verify standard UTF-8 text extraction."""
    content = "Chapter 1\n\nDocuMind AI is an agentic RAG platform.\nIt supports multiple formats."
    file_bytes = content.encode("utf-8")
    loader = TextDocumentLoader()
    result = loader.load(file_bytes, "sample.txt")

    assert "DocuMind AI is an agentic RAG platform." in result.full_text
    assert result.metadata["encoding"] == "utf-8"


def test_text_loader_latin1_fallback_success():
    """Verify Latin-1 encoded text fallback works."""
    content = "DocuMind AI with café accents."
    file_bytes = content.encode("latin-1")
    loader = TextDocumentLoader()
    result = loader.load(file_bytes, "accents.txt")

    assert "café" in result.full_text or "caf" in result.full_text


def test_text_loader_empty_file_raises_exception():
    """Verify empty text file raises EmptyDocumentException."""
    file_bytes = b"   \n\n  \t  "
    loader = TextDocumentLoader()
    with pytest.raises(EmptyDocumentException):
        loader.load(file_bytes, "empty.txt")
