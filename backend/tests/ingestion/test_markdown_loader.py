"""Unit tests for MarkdownDocumentLoader."""

import pytest
from app.core.exceptions import EmptyDocumentException
from app.ingestion.markdown_loader import MarkdownDocumentLoader


def test_markdown_loader_preserves_headings_and_structure():
    """Verify Markdown heading preservation and counting."""
    content = (
        "# DocuMind AI Architecture\n\n"
        "## Ingestion Layer\n"
        "Supports multi-format loaders.\n\n"
        "### PDF Loader\n"
        "Preserves page numbers.\n\n"
        "- Bullet point 1\n"
        "- Bullet point 2\n"
    )
    file_bytes = content.encode("utf-8")
    loader = MarkdownDocumentLoader()
    result = loader.load(file_bytes, "architecture.md")

    assert "# DocuMind AI Architecture" in result.full_text
    assert "## Ingestion Layer" in result.full_text
    assert "### PDF Loader" in result.full_text
    assert result.metadata["heading_count"] == 3
    assert "DocuMind AI Architecture" in result.metadata["headings"]


def test_markdown_loader_empty_raises_exception():
    """Verify empty markdown file raises EmptyDocumentException."""
    file_bytes = b"  \n\n  "
    loader = MarkdownDocumentLoader()
    with pytest.raises(EmptyDocumentException):
        loader.load(file_bytes, "blank.md")
