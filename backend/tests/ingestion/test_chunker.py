"""Unit tests for RecursiveCharacterChunker."""

from app.ingestion.chunker import RecursiveCharacterChunker
from app.ingestion.models import ExtractedPage


def test_chunker_empty_input():
    """Verify empty input text yields empty chunk list."""
    chunker = RecursiveCharacterChunker(chunk_size=100, chunk_overlap=20)
    chunks = chunker.chunk_document(
        text="",
        document_id="doc-123",
        original_filename="empty.txt",
        source_type="txt",
    )
    assert chunks == []


def test_chunker_short_document():
    """Verify document shorter than chunk_size produces exactly one chunk."""
    chunker = RecursiveCharacterChunker(chunk_size=500, chunk_overlap=50)
    text = "This is a short document that easily fits in a single chunk."
    chunks = chunker.chunk_document(
        text=text,
        document_id="doc-123",
        original_filename="short.txt",
        source_type="txt",
    )
    assert len(chunks) == 1
    assert chunks[0].content == text
    assert chunks[0].chunk_index == 0
    assert chunks[0].char_start == 0
    assert chunks[0].char_end == len(text)
    assert chunks[0].metadata["document_id"] == "doc-123"


def test_chunker_long_document_creates_multiple_chunks():
    """Verify long text is broken into multiple sequential chunks with correct indexing."""
    chunker = RecursiveCharacterChunker(chunk_size=100, chunk_overlap=20)
    # Generate 5 paragraphs of 80 chars each
    paragraphs = [f"Paragraph {i}: " + ("x" * 60) for i in range(5)]
    text = "\n\n".join(paragraphs)

    chunks = chunker.chunk_document(
        text=text,
        document_id="doc-123",
        original_filename="long.txt",
        source_type="txt",
    )

    assert len(chunks) > 1
    for idx, chunk in enumerate(chunks):
        assert chunk.chunk_index == idx
        assert chunk.document_id == "doc-123"
        assert len(chunk.content) > 0
        assert chunk.char_start >= 0
        assert chunk.char_end > chunk.char_start


def test_chunker_preserves_page_numbers():
    """Verify chunks accurately map to corresponding page numbers from ExtractedPage bounds."""
    chunker = RecursiveCharacterChunker(chunk_size=120, chunk_overlap=10)

    page1_text = "Page 1 content: " + ("a" * 80)
    page2_text = "Page 2 content: " + ("b" * 80)
    full_text = f"{page1_text}\n\n{page2_text}"

    pages = [
        ExtractedPage(page_number=1, text=page1_text, char_start=0, char_end=len(page1_text)),
        ExtractedPage(page_number=2, text=page2_text, char_start=len(page1_text) + 2, char_end=len(full_text)),
    ]

    chunks = chunker.chunk_document(
        text=full_text,
        document_id="doc-pdf",
        original_filename="multi_page.pdf",
        source_type="pdf",
        pages=pages,
    )

    assert len(chunks) >= 2
    # First chunk should map to page 1
    assert chunks[0].metadata["page_number"] == 1
    # Last chunk should map to page 2
    assert chunks[-1].metadata["page_number"] == 2


def test_chunker_overlap_safety():
    """Verify overlap cannot equal or exceed chunk_size."""
    chunker = RecursiveCharacterChunker(chunk_size=100, chunk_overlap=150)
    assert chunker.chunk_overlap < chunker.chunk_size


def test_structured_blocks_preserve_sheet_metadata_and_do_not_cross_sheets():
    chunker = RecursiveCharacterChunker(chunk_size=80, chunk_overlap=10)
    first = "## Sheet A\n" + "Alpha value " * 10
    second = "## Sheet B\n" + "Beta value " * 10
    text = first + "\n\n" + second
    pages = [
        ExtractedPage(page_number=1, text=first, char_start=0, char_end=len(first), metadata={"sheet_name": "A"}),
        ExtractedPage(page_number=2, text=second, char_start=len(first) + 2, char_end=len(text), metadata={"sheet_name": "B"}),
    ]
    chunks = chunker.chunk_document(text, "doc", "book.xlsx", "xlsx", pages=pages)
    assert chunks
    assert all(chunk.metadata["sheet_name"] in {"A", "B"} for chunk in chunks)
    assert all(not ("Alpha value" in chunk.content and "Beta value" in chunk.content) for chunk in chunks)
