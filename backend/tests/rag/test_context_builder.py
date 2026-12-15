"""Unit tests for ContextBuilder component."""

from app.rag.context_builder import ContextBuilder
from app.schemas.search import SearchResultItem


def test_format_chunk_with_page_number():
    builder = ContextBuilder()
    item = SearchResultItem(
        chunk_id="c1",
        document_id="d1",
        original_filename="manual.pdf",
        page_number=12,
        chunk_index=3,
        content="Safety precautions must be observed at all times.",
        score=0.91,
        source_type="pdf",
    )
    formatted = builder.format_chunk(item)
    assert "[S1]" in formatted
    assert "page 12" in formatted
    assert "<untrusted_document_text>" in formatted
    assert "Safety precautions must be observed at all times." in formatted


def test_format_chunk_without_page_number():
    builder = ContextBuilder()
    item = SearchResultItem(
        chunk_id="c2",
        document_id="d1",
        original_filename="notes.txt",
        page_number=None,
        chunk_index=0,
        content="Meeting notes and roadmap items.",
        score=0.85,
        source_type="txt",
    )
    formatted = builder.format_chunk(item)
    assert "[S1]" in formatted
    assert "page " not in formatted
    assert "Meeting notes and roadmap items." in formatted


def test_build_context_budget_limit():
    # Set small char budget (120 chars)
    builder = ContextBuilder(max_context_chars=350)
    items = [
        SearchResultItem(
            chunk_id="c1",
            document_id="d1",
            original_filename="doc1.txt",
            page_number=None,
            chunk_index=0,
            content="Short chunk 1 under limit.",
            score=0.95,
            source_type="txt",
        ),
        SearchResultItem(
            chunk_id="c2",
            document_id="d1",
            original_filename="doc2.txt",
            page_number=None,
            chunk_index=0,
            content="Another chunk that fits.",
            score=0.90,
            source_type="txt",
        ),
        SearchResultItem(
            chunk_id="c3",
            document_id="d1",
            original_filename="doc3.txt",
            page_number=None,
            chunk_index=0,
            content="This third chunk is too long to fit in the remaining budget and will be discarded.",
            score=0.80,
            source_type="txt",
        ),
    ]

    context_str, retained = builder.build_context(items)

    assert len(retained) == 2
    assert retained[0].chunk_id == "c1"
    assert retained[1].chunk_id == "c2"
    assert len(context_str) <= 350
    assert "Short chunk 1" in context_str
    assert "Another chunk that fits" in context_str
    assert "This third chunk is too long" not in context_str


def test_build_context_empty():
    builder = ContextBuilder()
    context_str, retained = builder.build_context([])
    assert context_str == ""
    assert retained == []
