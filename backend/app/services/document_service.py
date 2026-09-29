"""Document ingestion service orchestrating validation, extraction, cleaning, and chunking."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.core.exceptions import ForbiddenException, ResourceNotFoundException
from app.core.logging import get_logger
from app.ingestion import FileValidator, LoaderFactory, RecursiveCharacterChunker
from app.ingestion.models import DocumentChunk, IngestedDocument
from app.vectorstore.manager import vector_store_manager

logger = get_logger("document_service")


class DocumentService:
    """Service orchestrating the complete document ingestion, processing, and temporary storage pipeline."""

    def __init__(self):
        # In-memory document storage hydrated from persistent vector metadata on startup.
        self._document_store: Dict[str, IngestedDocument] = {}

    def hydrate_from_metadata(self, metadata_records: Dict[int, Dict[str, Any]]) -> int:
        """Hydrate in-memory document store from persisted metadata store records upon startup."""
        if not metadata_records:
            return 0

        # Group records by document_id
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for rec in metadata_records.values():
            doc_id = rec.get("document_id")
            if doc_id:
                grouped.setdefault(doc_id, []).append(rec)

        hydrated_count = 0
        for doc_id, chunk_records in grouped.items():
            # If document already present in memory, preserve existing instance
            if doc_id in self._document_store:
                continue

            # Sort chunks by chunk_index
            chunk_records.sort(key=lambda x: x.get("chunk_index", 0))

            chunks: List[DocumentChunk] = []
            full_text_pieces: List[str] = []
            first_rec = chunk_records[0]
            original_filename = first_rec.get("original_filename", "document.txt")
            file_type = first_rec.get("source_type", "txt")
            doc_metadata = dict(first_rec.get("metadata", {}))
            user_id = doc_metadata.get("user_id") or first_rec.get("user_id")
            sanitized_name = doc_metadata.get("sanitized_filename", original_filename)

            for rec in chunk_records:
                c_content = rec.get("content", "")
                full_text_pieces.append(c_content)
                c_meta = dict(rec.get("metadata", {}))
                if rec.get("page_number") is not None:
                    c_meta["page_number"] = rec["page_number"]
                if user_id:
                    c_meta["user_id"] = user_id

                chunk = DocumentChunk(
                    chunk_id=rec.get("chunk_id", str(uuid4())),
                    document_id=doc_id,
                    chunk_index=rec.get("chunk_index", 0),
                    content=c_content,
                    char_start=rec.get("char_start", 0),
                    char_end=rec.get("char_end", len(c_content)),
                    token_count=max(1, len(c_content) // 4),
                    metadata=c_meta,
                    user_id=user_id,
                )
                chunks.append(chunk)

            full_text = "\n\n".join(full_text_pieces)
            file_size_bytes = len(full_text.encode("utf-8"))

            ingested_doc = IngestedDocument(
                document_id=doc_id,
                original_filename=original_filename,
                sanitized_filename=sanitized_name,
                file_type=file_type,
                file_size_bytes=file_size_bytes,
                source_type=file_type,
                upload_timestamp=datetime.now(timezone.utc),
                extracted_text=full_text,
                chunk_count=len(chunks),
                chunks=chunks,
                metadata=doc_metadata,
                user_id=user_id,
            )

            self._document_store[doc_id] = ingested_doc
            hydrated_count += 1

        logger.info(f"Hydrated {hydrated_count} documents into DocumentService from metadata store.")
        return hydrated_count

    async def ingest_document(
        self,
        filename: str,
        file_bytes: bytes,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        user_id: Optional[str] = None,
    ) -> IngestedDocument:
        """Execute the end-to-end document processing pipeline."""
        logger.info(f"Initiating document ingestion for: '{filename}' ({len(file_bytes)} bytes) [user={user_id}]")

        # Stage 1: Validation & Sanitization
        sanitized_name, file_type = FileValidator.validate(filename=filename, file_bytes=file_bytes)

        # Stage 2: Select Loader
        loader = LoaderFactory.get_loader(file_type)

        # Stage 3: Extract & Clean Text
        extraction_result = loader.load(file_bytes=file_bytes, filename=sanitized_name)

        # Stage 4: Structure-Aware Chunking
        document_id = str(uuid4())
        chunker = RecursiveCharacterChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        base_meta = dict(extraction_result.metadata)
        if user_id:
            base_meta["user_id"] = user_id

        chunks = chunker.chunk_document(
            text=extraction_result.full_text,
            document_id=document_id,
            original_filename=filename,
            source_type=file_type,
            pages=extraction_result.pages,
            base_metadata=base_meta,
        )

        for c in chunks:
            if user_id:
                c.user_id = user_id

        # Stage 5: IngestedDocument Assembly
        ingested_doc = IngestedDocument(
            document_id=document_id,
            original_filename=filename,
            sanitized_filename=sanitized_name,
            file_type=file_type,
            file_size_bytes=len(file_bytes),
            source_type=file_type,
            upload_timestamp=datetime.now(timezone.utc),
            extracted_text=extraction_result.full_text,
            chunk_count=len(chunks),
            chunks=chunks,
            metadata={
                **extraction_result.metadata,
                "sanitized_filename": sanitized_name,
                "chunk_size": chunker.chunk_size,
                "chunk_overlap": chunker.chunk_overlap,
                **({"user_id": user_id} if user_id else {}),
            },
            user_id=user_id,
        )

        # Save to in-memory store
        self._document_store[document_id] = ingested_doc

        # Stage 6: Automatically Index Chunks into FAISS Vector Store & BM25
        try:
            indexed_count = vector_store_manager.index_document(ingested_doc)
            logger.info(f"Indexed {indexed_count} vectors into FAISS for document '{document_id}'.")
            from app.retrieval.hybrid_retriever import hybrid_retriever
            hybrid_retriever.sync_keyword_index()
        except Exception as vec_err:
            logger.error(f"Vector/Keyword indexing failed for document '{document_id}': {vec_err}")

        logger.info(
            f"Ingestion successful for '{filename}' [Doc ID: {document_id}]: "
            f"{len(chunks)} chunks created."
        )
        return ingested_doc

    def get_document(self, document_id: str) -> IngestedDocument:
        """Retrieve an ingested document by UUID."""
        doc = self._document_store.get(document_id)
        if not doc:
            logger.warning(f"Document with ID '{document_id}' not found in in-memory store.")
            raise ResourceNotFoundException(f"Document with ID '{document_id}' was not found.")
        return doc

    def list_documents(self, user_id: Optional[str] = None) -> List[IngestedDocument]:
        """List ingested documents in memory. If user_id provided, filter to user's documents + public/demo ones."""
        all_docs = list(self._document_store.values())
        if not user_id:
            return all_docs
        return [d for d in all_docs if d.user_id == user_id or d.user_id is None]

    def delete_document(self, document_id: str, requesting_user_id: Optional[str] = None) -> bool:
        """Remove a document from memory by UUID and purge from FAISS vector store & BM25 with ownership check."""
        doc = self._document_store.get(document_id)
        if not doc:
            logger.warning(f"Attempted to delete non-existent document '{document_id}'.")
            raise ResourceNotFoundException(f"Document with ID '{document_id}' was not found.")

        # Ownership authorization check
        if doc.user_id and requesting_user_id and doc.user_id != requesting_user_id:
            logger.warning(
                f"Unauthorized deletion attempt for document '{document_id}' by user '{requesting_user_id}' "
                f"(owned by '{doc.user_id}')."
            )
            raise ForbiddenException("You do not have permission to delete this document.")

        del self._document_store[document_id]

        # Purge from vector store & sync BM25
        try:
            vector_store_manager.delete_document(document_id)
            from app.retrieval.hybrid_retriever import hybrid_retriever
            hybrid_retriever.sync_keyword_index()
        except Exception as e:
            logger.error(f"Error purging document '{document_id}' from vector store: {e}")

        logger.info(f"Deleted document '{document_id}' from in-memory store.")
        return True

    def clear(self) -> None:
        """Clear all stored documents from in-memory repository."""
        self._document_store.clear()
        try:
            from app.retrieval.hybrid_retriever import hybrid_retriever
            hybrid_retriever.sync_keyword_index()
        except Exception:
            pass
        logger.info("Cleared in-memory document store.")
        try:
            vector_store_manager.clear()
        except Exception as e:
            logger.error(f"Error clearing vector store: {e}")


# Global service singleton instance
document_service = DocumentService()
