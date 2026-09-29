"""Explainable lexical tokenizer for BM25 keyword retrieval."""

import re
from typing import List

# Regular expression matching alphanumeric words, numbers, and technical compound identifiers (e.g. 'HR-2026-17', 'v1.5', 'doc_123')
TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9]+(?:[-_.][a-zA-Z0-9]+)*")


def tokenize(text: str) -> List[str]:
    """
    Tokenize raw text into a list of lowercase lexical tokens, preserving technical
    identifiers, alphanumeric numbers, and hyphenated terms.

    Args:
        text: Input string to tokenize.

    Returns:
        List of lowercase string tokens.

    Example:
        >>> tokenize("What is policy ID HR-2026-17 in Section 4.2?")
        ['what', 'is', 'policy', 'id', 'hr-2026-17', 'in', 'section', '4.2']
    """
    if not text or not isinstance(text, str):
        return []

    # Find all regex matches in lowercased text
    matches = TOKEN_PATTERN.findall(text.lower())
    return [token for token in matches if token]


class Tokenizer:
    """Class wrapper around lexical tokenization."""

    @staticmethod
    def tokenize(text: str) -> List[str]:
        return tokenize(text)
