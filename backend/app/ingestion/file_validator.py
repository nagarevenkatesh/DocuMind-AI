"""File validation, MIME signature verification, and filename sanitization."""

import re
from pathlib import Path
from typing import Tuple
from app.core.config import get_settings
from app.core.exceptions import (
    CorruptedFileException,
    EmptyDocumentException,
    FileTooLargeException,
    PathTraversalException,
    UnsupportedFileTypeException,
)
from app.core.logging import get_logger

logger = get_logger("file_validator")

# Known Magic Byte signatures for strict binary format detection
MAGIC_SIGNATURES = {
    "pdf": [b"%PDF-"],
    "docx": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
}


class FileValidator:
    """Validates uploaded file size, extensions, magic signatures, and sanitizes filenames."""

    @classmethod
    def sanitize_filename(cls, filename: str) -> str:
        """Sanitize user-provided filename to prevent path traversal and shell injection.

        Args:
            filename: Raw original filename.

        Returns:
            Safe sanitized filename string.

        Raises:
            PathTraversalException: If malicious directory traversal patterns are detected.
        """
        if not filename or not filename.strip():
            return "unnamed_document.txt"

        # Check for path traversal attempts
        if ".." in filename or "/" in filename or "\\" in filename:
            logger.warning(f"Path traversal attempt detected in filename: '{filename}'")
            # Extract just the basename component
            base_name = Path(filename).name
            if not base_name or ".." in base_name:
                raise PathTraversalException(f"Suspicious filename detected: '{filename}'")
            filename = base_name

        # Strip dangerous characters, keeping alphanumeric, underscores, hyphens, and dots
        clean_name = re.sub(r"[^a-zA-Z0-9_.-]", "_", filename).strip("._")
        if not clean_name:
            clean_name = "sanitized_document"

        return clean_name

    @classmethod
    def validate(cls, filename: str, file_bytes: bytes) -> Tuple[str, str]:
        """Perform comprehensive validation on an uploaded file.

        Args:
            filename: User-provided filename.
            file_bytes: Raw binary content.

        Returns:
            Tuple of (sanitized_filename, validated_file_type).

        Raises:
            EmptyDocumentException: If file is empty.
            FileTooLargeException: If file exceeds size limit.
            UnsupportedFileTypeException: If extension is not allowed.
            CorruptedFileException: If binary magic signature does not match extension.
        """
        settings = get_settings()

        # 1. Check if empty
        if not file_bytes or len(file_bytes) == 0:
            logger.warning(f"Upload rejected: file '{filename}' is empty (0 bytes).")
            raise EmptyDocumentException(f"The file '{filename}' is empty (0 bytes).")

        # 2. Check file size
        file_size = len(file_bytes)
        if file_size > settings.max_upload_size_bytes:
            size_mb = file_size / (1024 * 1024)
            logger.warning(
                f"Upload rejected: file '{filename}' size ({size_mb:.2f}MB) exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit."
            )
            raise FileTooLargeException(
                f"File size ({size_mb:.2f}MB) exceeds the maximum allowed limit of {settings.MAX_UPLOAD_SIZE_MB}MB."
            )

        # 3. Sanitize filename
        safe_filename = cls.sanitize_filename(filename)

        # 4. Check extension
        ext = Path(safe_filename).suffix.lstrip(".").lower()
        if not ext or ext not in settings.ALLOWED_FILE_EXTENSIONS:
            logger.warning(f"Upload rejected: unsupported extension '.{ext}' for file '{filename}'.")
            raise UnsupportedFileTypeException(
                f"File type '.{ext}' is not supported. Allowed formats: {', '.join(settings.ALLOWED_FILE_EXTENSIONS)}."
            )

        # 5. Magic Byte / MIME signature verification
        cls._verify_magic_bytes(ext, file_bytes, safe_filename)

        logger.info(f"File validated successfully: '{safe_filename}' ({file_size} bytes, type: '{ext}')")
        return safe_filename, ext

    @classmethod
    def _verify_magic_bytes(cls, ext: str, file_bytes: bytes, filename: str) -> None:
        """Verify binary header signatures to prevent file extension spoofing."""
        # For PDF and DOCX, check exact binary header signatures
        if ext in MAGIC_SIGNATURES:
            signatures = MAGIC_SIGNATURES[ext]
            header = file_bytes[:1024]
            matches = any(sig in header for sig in signatures)
            if not matches:
                logger.warning(f"Security alert: file '{filename}' header does not match expected signature for '{ext}'.")
                raise CorruptedFileException(
                    f"File '{filename}' does not contain a valid binary header for '.{ext}' format."
                )

        # For text-based formats (TXT, MD, CSV), verify that file is not a raw binary executable
        elif ext in {"txt", "md", "csv"}:
            sample = file_bytes[:4096]
            # Binary executables/DLLs typically contain null bytes \x00 in headers
            if b"\x00" in sample:
                logger.warning(f"Security alert: text file '{filename}' contains binary null bytes.")
                raise CorruptedFileException(
                    f"File '{filename}' contains binary data and cannot be parsed as plain text/CSV."
                )
