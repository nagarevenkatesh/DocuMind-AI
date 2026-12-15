"""Unit tests for FileValidator (sanitization, size, extensions, magic signatures)."""

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from app.core.exceptions import (
    CorruptedFileException,
    EmptyDocumentException,
    FileTooLargeException,
    PathTraversalException,
    UnsupportedFileTypeException,
)
from app.ingestion.file_validator import FileValidator


def test_sanitize_filename_normal():
    """Verify standard filename sanitization."""
    assert FileValidator.sanitize_filename("report.pdf") == "report.pdf"
    assert FileValidator.sanitize_filename("My Financial Report 2026.docx") == "My_Financial_Report_2026.docx"


def test_sanitize_filename_path_traversal_protection():
    """Verify dangerous path traversal patterns are safely stripped or rejected."""
    # Base name extraction removes ../
    clean = FileValidator.sanitize_filename("../../../etc/passwd.txt")
    assert clean == "passwd.txt"

    clean_win = FileValidator.sanitize_filename("..\\..\\secret.pdf")
    assert clean_win == "secret.pdf"


def test_validate_empty_file_raises_exception():
    """Verify 0-byte files raise EmptyDocumentException."""
    with pytest.raises(EmptyDocumentException):
        FileValidator.validate("empty.txt", b"")


def test_validate_oversized_file_raises_exception(monkeypatch):
    """Verify files exceeding size limits raise FileTooLargeException."""
    # Dummy bytes: 100 bytes
    sample_bytes = b"A" * 100
    # Simulate a 50-byte max limit
    from app.core.config import Settings
    monkeypatch.setattr("app.core.config.Settings.max_upload_size_bytes", 50)
    monkeypatch.setattr("app.ingestion.file_validator.get_settings", lambda: Settings(MAX_UPLOAD_SIZE_MB=1))

    with pytest.raises(FileTooLargeException):
        FileValidator.validate("large.txt", sample_bytes)


def test_validate_unsupported_extension_raises_exception():
    """Verify disallowed extensions raise UnsupportedFileTypeException."""
    with pytest.raises(UnsupportedFileTypeException):
        FileValidator.validate("script.py", b"print('hello')")

    with pytest.raises(UnsupportedFileTypeException):
        FileValidator.validate("malware.exe", b"MZ\x90\x00")


def test_validate_spoofed_pdf_magic_bytes_raises_exception():
    """Verify non-PDF bytes disguised as .pdf raise CorruptedFileException."""
    fake_pdf = b"This is plain text pretending to be PDF"
    with pytest.raises(CorruptedFileException):
        FileValidator.validate("fake.pdf", fake_pdf)


def test_validate_valid_pdf_magic_bytes():
    """Verify valid PDF magic signature passes."""
    valid_pdf_bytes = b"%PDF-1.4\n%real pdf content"
    filename, ext = FileValidator.validate("document.pdf", valid_pdf_bytes)
    assert ext == "pdf"
    assert filename == "document.pdf"


def test_validate_valid_text_formats():
    """Verify valid TXT, MD, and CSV payloads pass."""
    txt_bytes = b"Hello, world!\nThis is a test document."
    fn, ext = FileValidator.validate("notes.txt", txt_bytes)
    assert ext == "txt"

    md_bytes = b"# Heading 1\n\nSome markdown text."
    fn, ext = FileValidator.validate("readme.md", md_bytes)
    assert ext == "md"

    csv_bytes = b"name,age,dept\nAlice,30,Engineering"
    fn, ext = FileValidator.validate("data.csv", csv_bytes)
    assert ext == "csv"


def test_validate_binary_in_text_file_raises_exception():
    """Verify binary null bytes in a .txt file are rejected."""
    binary_as_txt = b"Hello\x00\x00\x01BinaryContent"
    with pytest.raises(CorruptedFileException):
        FileValidator.validate("binary_hidden.txt", binary_as_txt)


def test_docx_high_compression_ratio_is_rejected():
    """Reject DOCX ZIP bombs before the parser expands their contents."""
    archive_bytes = BytesIO()
    with ZipFile(archive_bytes, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "A" * (2 * 1024 * 1024))

    with pytest.raises(CorruptedFileException, match="compression ratio"):
        FileValidator.validate("compressed.docx", archive_bytes.getvalue())
