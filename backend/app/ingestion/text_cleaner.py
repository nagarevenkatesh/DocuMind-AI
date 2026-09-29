"""Text cleaning, unicode normalization, and whitespace formatting utilities."""

import re
import unicodedata
from typing import Optional


class TextCleaner:
    """Provides deterministic cleaning and normalization of extracted document text."""

    @classmethod
    def clean(cls, text: Optional[str]) -> str:
        """Clean and normalize extracted document text while preserving paragraph structure.

        Args:
            text: Raw extracted text string.

        Returns:
            Cleaned and normalized text string.
        """
        if not text or not text.strip():
            return ""

        # 1. Unicode normalization (Canonical Decomposition followed by Canonical Composition)
        normalized = unicodedata.normalize("NFKC", text)

        # 2. Line ending normalization (CRLF / CR -> LF)
        normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")

        # 3. Replace non-breaking and special whitespace with standard space
        normalized = normalized.replace("\xa0", " ").replace("\u200b", "")

        # 4. Repair hyphenated words broken across line breaks (e.g. "represen-\ntation" -> "representation")
        normalized = re.sub(r"(\b[a-zA-Z]+)-\n([a-zA-Z]+\b)", r"\1\2", normalized)

        # 5. Clean each line individually: collapse internal whitespace while keeping line breaks
        lines = []
        for line in normalized.split("\n"):
            # Collapse multiple spaces/tabs into a single space
            cleaned_line = re.sub(r"[ \t]+", " ", line).strip()
            lines.append(cleaned_line)

        # 6. Reconstruct document text
        cleaned_text = "\n".join(lines)

        # 7. Collapse excessive consecutive blank lines (>2 newlines -> \n\n)
        cleaned_text = re.sub(r"\n{3,}", "\n\n", cleaned_text)

        # 8. Final strip of document-level leading/trailing whitespace
        return cleaned_text.strip()
