"""Unit tests for TextCleaner module."""

from app.ingestion.text_cleaner import TextCleaner


def test_clean_empty_and_none():
    """Verify empty or None text returns empty string."""
    assert TextCleaner.clean(None) == ""
    assert TextCleaner.clean("") == ""
    assert TextCleaner.clean("   \n\n  \t  ") == ""


def test_clean_line_endings_and_whitespace():
    """Verify CRLF normalization and excessive blank line compaction."""
    raw = "Paragraph 1\r\n\r\n\r\n\r\nParagraph 2\r\n\r\nParagraph 3"
    cleaned = TextCleaner.clean(raw)
    assert cleaned == "Paragraph 1\n\nParagraph 2\n\nParagraph 3"


def test_clean_horizontal_whitespace_within_lines():
    """Verify multiple spaces and tabs within lines are collapsed."""
    raw = "This   is    a   line \t with    too   many   spaces."
    cleaned = TextCleaner.clean(raw)
    assert cleaned == "This is a line with too many spaces."


def test_clean_unicode_normalization():
    """Verify full-width characters and special spaces are normalized."""
    raw = "Caf\u00e9\u00a0in\u200b Paris"  # with non-breaking and zero-width spaces
    cleaned = TextCleaner.clean(raw)
    assert "Café in Paris" in cleaned


def test_clean_hyphenation_repair():
    """Verify hyphenated line breaks in PDF extractions are re-joined."""
    raw = "This is a demon-\nstration of text processing."
    cleaned = TextCleaner.clean(raw)
    assert "demonstration of text processing." in cleaned
