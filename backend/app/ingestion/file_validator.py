"""File validation, MIME signature verification, and filename sanitization."""

import re
import ntpath
from io import BytesIO
from pathlib import Path
from typing import Tuple
from zipfile import BadZipFile, ZipFile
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
    "xlsx": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    "pptx": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    "png": [b"\x89PNG\r\n\x1a\n"],
    "jpg": [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "tif": [b"II*\x00", b"MM\x00*"],
    "tiff": [b"II*\x00", b"MM\x00*"],
}
MAX_DOCX_ENTRIES = 2_000
MAX_DOCX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_DOCX_COMPRESSION_RATIO = 100
MAX_IMAGE_PIXELS = 40_000_000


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
            logger.warning("Path traversal pattern detected in an uploaded filename.")
            # Extract just the basename component
            # Uploaded names may contain Windows separators on a Linux server.
            base_name = ntpath.basename(filename)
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
            logger.warning("Upload rejected because the file is empty.")
            raise EmptyDocumentException(f"The file '{filename}' is empty (0 bytes).")

        # 2. Check file size
        file_size = len(file_bytes)
        if file_size > settings.max_upload_size_bytes:
            size_mb = file_size / (1024 * 1024)
            logger.warning(
                f"Upload rejected: size ({size_mb:.2f}MB) exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit."
            )
            raise FileTooLargeException(
                f"File size ({size_mb:.2f}MB) exceeds the maximum allowed limit of {settings.MAX_UPLOAD_SIZE_MB}MB."
            )

        # 3. Sanitize filename
        safe_filename = cls.sanitize_filename(filename)

        # 4. Check extension
        ext = Path(safe_filename).suffix.lstrip(".").lower()
        if not ext or ext not in settings.ALLOWED_FILE_EXTENSIONS:
            logger.warning(f"Upload rejected for unsupported extension '.{ext}'.")
            raise UnsupportedFileTypeException(
                f"File type '.{ext}' is not supported. Allowed formats: {', '.join(settings.ALLOWED_FILE_EXTENSIONS)}."
            )

        # 5. Magic Byte / MIME signature verification
        cls._verify_magic_bytes(ext, file_bytes, safe_filename)

        logger.info(f"File validated successfully ({file_size} bytes, type: '{ext}').")
        return safe_filename, ext

    @classmethod
    def _verify_magic_bytes(cls, ext: str, file_bytes: bytes, filename: str) -> None:
        """Verify binary header signatures to prevent file extension spoofing."""
        # Validate binary containers and image signatures before parser dispatch.
        if ext in MAGIC_SIGNATURES:
            signatures = MAGIC_SIGNATURES[ext]
            header = file_bytes[:1024]
            matches = any(sig in header for sig in signatures)
            if not matches:
                logger.warning(f"Upload signature did not match extension '.{ext}'.")
                raise CorruptedFileException(
                    f"File '{filename}' does not contain a valid binary header for '.{ext}' format."
                )
            if ext in {"docx", "xlsx", "pptx"}:
                cls._validate_office_archive(file_bytes, filename, ext)
            elif ext in {"png", "jpg", "jpeg", "tif", "tiff"}:
                cls._validate_image(file_bytes, filename)

        # For text-based formats (TXT, MD, CSV), verify that file is not a raw binary executable
        elif ext in {"txt", "md", "csv"}:
            sample = file_bytes[:4096]
            # Binary executables/DLLs typically contain null bytes \x00 in headers
            if b"\x00" in sample:
                logger.warning("Text upload contained binary null bytes.")
                raise CorruptedFileException(
                    f"File '{filename}' contains binary data and cannot be parsed as plain text/CSV."
                )

    @classmethod
    def _validate_office_archive(cls, file_bytes: bytes, filename: str, ext: str) -> None:
        """Reject malformed or highly expanding Office ZIP archives before XML parsing."""
        try:
            with ZipFile(BytesIO(file_bytes)) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_DOCX_ENTRIES:
                    raise CorruptedFileException("DOCX archive contains too many entries.")
                total_uncompressed = sum(info.file_size for info in infos)
                total_compressed = sum(info.compress_size for info in infos)
                if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise CorruptedFileException("DOCX archive expands beyond the allowed processing limit.")
                if total_uncompressed and (
                    total_compressed == 0
                    or total_uncompressed / total_compressed > MAX_DOCX_COMPRESSION_RATIO
                ):
                    raise CorruptedFileException("DOCX archive compression ratio exceeds the allowed limit.")
                names = {info.filename for info in infos}
                required_part = {"docx": "word/document.xml", "xlsx": "xl/workbook.xml", "pptx": "ppt/presentation.xml"}[ext]
                if "[Content_Types].xml" not in names or required_part not in names:
                    raise CorruptedFileException(f"File '{filename}' is not a valid {ext.upper()} package.")
        except BadZipFile as exc:
            raise CorruptedFileException(f"File '{filename}' is not a valid {ext.upper()} archive.") from exc

    @staticmethod
    def _validate_image(file_bytes: bytes, filename: str) -> None:
        """Ask Pillow to validate image structure without decoding all pixels."""
        try:
            from PIL import Image, UnidentifiedImageError
            with Image.open(BytesIO(file_bytes)) as image:
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise CorruptedFileException("Image dimensions exceed the 40 megapixel processing limit.")
                image.verify()
        except CorruptedFileException:
            raise
        except ImportError as exc:
            raise CorruptedFileException("Image validation is unavailable because Pillow is not installed.") from exc
        except Exception as exc:
            raise CorruptedFileException(f"Image file '{filename}' is invalid or corrupted.") from exc
