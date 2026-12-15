"""Recursive structure-aware character text chunker."""

from typing import Any, Dict, List, Optional
from uuid import uuid4
from app.core.config import get_settings
from app.core.logging import get_logger
from app.ingestion.models import DocumentChunk, ExtractedPage

logger = get_logger("chunker")


class RecursiveCharacterChunker:
    """Splits text documents into semantically coherent overlapping chunks."""

    DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", "! ", "? ", "; ", " ", ""]

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        separators: Optional[List[str]] = None,
    ):
        """Initialize chunker with size and overlap limits.

        Args:
            chunk_size: Maximum character length of each chunk.
            chunk_overlap: Number of characters to overlap between consecutive chunks.
            separators: Priority list of string separators for recursive splitting.
        """
        settings = get_settings()
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap if chunk_overlap is not None else settings.CHUNK_OVERLAP

        # Safety check: overlap must be strictly smaller than chunk size
        if self.chunk_overlap >= self.chunk_size:
            logger.warning(
                f"chunk_overlap ({self.chunk_overlap}) >= chunk_size ({self.chunk_size}). "
                f"Capping overlap to {self.chunk_size // 5} chars."
            )
            self.chunk_overlap = self.chunk_size // 5

        self.separators = separators or self.DEFAULT_SEPARATORS

    def chunk_document(
        self,
        text: str,
        document_id: str,
        original_filename: str,
        source_type: str,
        pages: Optional[List[ExtractedPage]] = None,
        base_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[DocumentChunk]:
        """Split document text into a list of structured DocumentChunk objects.

        Args:
            text: Full cleaned text of the document.
            document_id: Unique UUID string of the parent document.
            original_filename: Human-readable original filename.
            source_type: File extension/source category ('pdf', 'docx', etc.).
            pages: Optional list of ExtractedPage objects with character bounds for page mapping.
            base_metadata: Optional additional metadata to include with each chunk.

        Returns:
            List of DocumentChunk instances.
        """
        if not text or not text.strip():
            return []

        segments = pages if pages else [ExtractedPage(text=text, char_start=0, char_end=len(text), metadata={})]
        chunks: List[DocumentChunk] = []
        seen = set()
        for segment in segments:
            raw_chunks = self._split_text(segment.text, self.separators)
            cursor = 0
            for chunk_content in raw_chunks:
                if not chunk_content.strip():
                    continue
                local_start = segment.text.find(chunk_content, cursor)
                if local_start < 0:
                    local_start = cursor
                local_end = local_start + len(chunk_content)
                cursor = max(local_start + 1, local_end - self.chunk_overlap)
                char_start = max(0, segment.char_start + local_start)
                char_end = min(len(text), segment.char_start + local_end)
                key = (char_start, char_end, chunk_content)
                if key in seen:
                    continue
                seen.add(key)
                idx = len(chunks)
                chunk_metadata = {"document_id": document_id, "original_filename": original_filename,
                    "source_type": source_type, "chunk_index": idx, "char_start": char_start,
                    "char_end": char_end, "extraction_method": segment.metadata.get("extraction_method", "text")}
                if segment.page_number is not None:
                    chunk_metadata["page_number"] = segment.page_number
                chunk_metadata.update(segment.metadata)
                if base_metadata:
                    chunk_metadata.update(base_metadata)
                chunks.append(DocumentChunk(chunk_id=str(uuid4()), document_id=document_id, chunk_index=idx,
                    content=chunk_content, char_start=char_start, char_end=char_end,
                    token_count=max(1, len(chunk_content) // 4), metadata=chunk_metadata))

        logger.info(
            f"Chunking complete for document: "
            f"{len(chunks)} chunks created (size={self.chunk_size}, overlap={self.chunk_overlap})"
        )
        return chunks

    def _split_text(self, text: str, separators: List[str]) -> List[str]:
        """Recursively split text using the hierarchy of separators."""
        final_chunks: List[str] = []

        # Base case: text fits in one chunk
        if len(text) <= self.chunk_size:
            return [text.strip()] if text.strip() else []

        # Find best separator present in text
        separator = separators[-1]
        new_separators = []
        for i, sep in enumerate(separators):
            if sep == "":
                separator = ""
                break
            if sep in text:
                separator = sep
                new_separators = separators[i + 1 :]
                break

        # Split text by chosen separator
        splits = text.split(separator) if separator != "" else list(text)

        # Merge splits into chunks adhering to chunk_size and chunk_overlap
        good_splits: List[str] = []
        for s in splits:
            if s:
                good_splits.append(s)

        current_doc: List[str] = []
        total_len = 0

        for piece in good_splits:
            piece_len = len(piece) + (len(separator) if current_doc else 0)

            # If piece alone exceeds chunk_size, recursively split it with next separator
            if len(piece) > self.chunk_size and new_separators:
                if current_doc:
                    merged = separator.join(current_doc).strip()
                    if merged:
                        final_chunks.append(merged)
                    current_doc = []
                    total_len = 0
                sub_chunks = self._split_text(piece, new_separators)
                final_chunks.extend(sub_chunks)
                continue

            if total_len + piece_len > self.chunk_size:
                if current_doc:
                    merged = separator.join(current_doc).strip()
                    if merged:
                        final_chunks.append(merged)

                    # Build overlap from tail of current_doc
                    overlap_doc: List[str] = []
                    overlap_len = 0
                    for prev_piece in reversed(current_doc):
                        if overlap_len + len(prev_piece) <= self.chunk_overlap:
                            overlap_doc.insert(0, prev_piece)
                            overlap_len += len(prev_piece)
                        else:
                            break
                    current_doc = overlap_doc
                    total_len = overlap_len

            current_doc.append(piece)
            total_len += len(piece)

        if current_doc:
            merged = separator.join(current_doc).strip()
            if merged:
                final_chunks.append(merged)

        return [c for c in final_chunks if c.strip()]

    def _resolve_page_number(
        self,
        char_start: int,
        char_end: int,
        pages: Optional[List[ExtractedPage]],
    ) -> Optional[int]:
        """Find the page number corresponding to a given character range."""
        if not pages:
            return None

        for page in pages:
            if page.page_number is not None:
                # Check if chunk starts within this page or overlaps significantly
                if page.char_start <= char_start < page.char_end or (
                    char_start <= page.char_start and char_end >= page.char_end
                ):
                    return page.page_number

        return pages[0].page_number if pages and pages[0].page_number is not None else None
