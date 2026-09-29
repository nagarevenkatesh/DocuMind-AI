"""Context builder component for RAG prompt construction."""

from typing import List, Optional, Tuple

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.search import SearchResultItem

logger = get_logger("context_builder")


class ContextBuilder:
    """Builds clean, structured context from retrieved document chunks with provenance boundaries."""

    def __init__(self, max_context_chars: Optional[int] = None) -> None:
        self.settings = get_settings()
        self.max_context_chars = (
            max_context_chars
            if max_context_chars is not None
            else self.settings.MAX_CONTEXT_CHARS
        )

    def format_chunk(self, chunk: SearchResultItem) -> str:
        """
        Format an individual chunk with clear provenance headers.

        Example:
            [Source: company_policy.pdf | Page: 4]
            The reimbursement policy states...
        """
        filename = getattr(chunk, "original_filename", getattr(chunk, "filename", "document"))
        content = getattr(chunk, "content", getattr(chunk, "text", ""))

        if chunk.page_number is not None:
            header = f"[Source: {filename} | Page: {chunk.page_number}]"
        else:
            header = f"[Source: {filename}]"

        return f"{header}\n{content.strip()}"

    def build_context(
        self, chunks: List[SearchResultItem]
    ) -> Tuple[str, List[SearchResultItem]]:
        """
        Construct a combined context string from ranked chunks within the character budget.

        Preserves full chunks in ranked order and discards chunks that would exceed
        MAX_CONTEXT_CHARS to prevent truncated or malformed sentences.

        Args:
            chunks: Ranked list of retrieved SearchResultItem objects.

        Returns:
            Tuple of:
                - Formatted context string for injection into the prompt.
                - List of SearchResultItem chunks actually retained within budget.
        """
        if not chunks:
            return "", []

        retained_chunks: List[SearchResultItem] = []
        formatted_blocks: List[str] = []
        current_chars = 0

        for chunk in chunks:
            block = self.format_chunk(chunk)
            # Estimate block length including separator
            block_len = len(block) + (2 if formatted_blocks else 0)

            if current_chars + block_len <= self.max_context_chars:
                formatted_blocks.append(block)
                retained_chunks.append(chunk)
                current_chars += block_len
            else:
                logger.debug(
                    f"Context budget reached ({current_chars}/{self.max_context_chars} chars). "
                    f"Omitting remaining {len(chunks) - len(retained_chunks)} chunks."
                )
                break

        full_context = "\n\n".join(formatted_blocks)
        logger.info(
            f"Built context with {len(retained_chunks)}/{len(chunks)} chunks "
            f"({len(full_context)} chars, budget={self.max_context_chars})"
        )
        return full_context, retained_chunks
