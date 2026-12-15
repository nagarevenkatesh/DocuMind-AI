"""Context builder component for RAG prompt construction."""

import re
from typing import List, Optional, Tuple

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.search import SearchResultItem
from app.retrieval.tokenizer import tokenize

logger = get_logger("context_builder")


class ContextBuilder:
    """Builds clean, structured context from retrieved document chunks with provenance boundaries."""

    def __init__(self, max_context_chars: Optional[int] = None, max_context_tokens: Optional[int] = None) -> None:
        self.settings = get_settings()
        self.max_context_chars = (
            max_context_chars
            if max_context_chars is not None
            else self.settings.MAX_CONTEXT_CHARS
        )
        self.max_context_tokens = max_context_tokens or self.settings.LLM_MAX_CONTEXT_TOKENS

    def format_chunk(self, chunk: SearchResultItem, source_id: str = "S1") -> str:
        """
        Format an individual chunk with clear provenance headers.

        Example:
            [Source: company_policy.pdf | Page: 4]
            The reimbursement policy states...
        """
        content = getattr(chunk, "content", getattr(chunk, "text", ""))
        # Prevent document text from closing prompt boundaries or forging a source marker.
        content = re.sub(r"\[S\d+\]", "［source marker］", content, flags=re.IGNORECASE)
        content = content.replace("--- BEGIN DOCUMENT CONTEXT ---", "— BEGIN DOCUMENT CONTEXT —")
        content = content.replace("--- END DOCUMENT CONTEXT ---", "— END DOCUMENT CONTEXT —")
        content = content.replace("<", "&lt;").replace(">", "&gt;")
        page = f" | page {chunk.page_number}" if chunk.page_number is not None else ""
        header = f"[{source_id}] document_id={chunk.document_id} chunk_id={chunk.chunk_id}{page}"
        return f"{header}\n<untrusted_document_text>\n{content.strip()}\n</untrusted_document_text>"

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
        current_tokens = 0
        seen = set()
        seen_text = set()

        for chunk in chunks:
            content = getattr(chunk, "content", getattr(chunk, "text", ""))
            normalized = " ".join(content.casefold().split())
            identity = (getattr(chunk, "document_id", ""), getattr(chunk, "chunk_id", ""))
            if not normalized or identity in seen or normalized in seen_text:
                continue
            source_id = f"S{len(retained_chunks) + 1}"
            block = self.format_chunk(chunk, source_id)
            # Estimate block length including separator
            block_len = len(block) + (2 if formatted_blocks else 0)

            block_tokens = len(tokenize(block))
            if current_chars + block_len <= self.max_context_chars and current_tokens + block_tokens <= self.max_context_tokens:
                formatted_blocks.append(block)
                retained_chunks.append(chunk)
                current_chars += block_len
                current_tokens += block_tokens
                seen.add(identity)
                seen_text.add(normalized)
            else:
                logger.debug(
                    "Context budget skipped a chunk (chars=%s/%s tokens=%s/%s).",
                    current_chars, self.max_context_chars, current_tokens, self.max_context_tokens,
                )
                continue

        full_context = "\n\n".join(formatted_blocks)
        logger.info(
            f"Built context with {len(retained_chunks)}/{len(chunks)} chunks "
            f"({len(full_context)} chars, budget={self.max_context_chars})"
        )
        return full_context, retained_chunks
