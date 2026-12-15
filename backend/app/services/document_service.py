"""PostgreSQL-backed document metadata/chunks and persistent upload lifecycle."""

import hashlib
import os
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import session_scope
from app.core.exceptions import ConflictException, DocuMindException, ForbiddenException, ResourceNotFoundException
from app.core.logging import get_logger
from app.core.models import Document, DocumentChunkRecord
from app.ingestion import FileValidator, LoaderFactory, RecursiveCharacterChunker
from app.ingestion.models import DocumentChunk, IngestedDocument
from app.vectorstore.manager import vector_store_manager

logger = get_logger("document_service")


class DocumentService:
    def __init__(self) -> None:
        self.storage_dir = Path(get_settings().UPLOAD_STORAGE_DIR).resolve()

    def _safe_path(self, relative_path: str) -> Path:
        path = (self.storage_dir / relative_path).resolve()
        if not path.is_relative_to(self.storage_dir):
            raise DocuMindException("Stored document path is invalid.", code="STORAGE_PATH_INVALID", status_code=500)
        return path

    def prepare_storage(self) -> None:
        """Create and verify the configured upload volume during application startup."""
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        probe = self.storage_dir / f".write-check-{uuid4().hex}"
        try:
            with probe.open("xb") as stream:
                stream.write(b"ok")
                stream.flush()
            probe.unlink()
        except OSError:
            probe.unlink(missing_ok=True)
            raise

    def storage_health_check(self) -> str:
        try:
            return "healthy" if self.storage_dir.is_dir() and os.access(self.storage_dir, os.R_OK | os.W_OK) else "unhealthy"
        except OSError:
            return "unhealthy"

    def _as_ingested(self, row: Document, chunk_rows: list[DocumentChunkRecord]) -> IngestedDocument:
        chunks = [DocumentChunk(chunk_id=c.chunk_id, document_id=c.document_id, chunk_index=c.chunk_index,
                                content=c.content, char_start=c.char_start, char_end=c.char_end,
                                token_count=c.token_count, metadata=c.metadata_json or {}, user_id=row.owner_id)
                  for c in chunk_rows]
        return IngestedDocument(document_id=row.document_id, original_filename=row.original_filename,
                                sanitized_filename=row.stored_filename, file_type=row.file_type,
                                source_type=row.file_type, file_size_bytes=row.file_size_bytes,
                                upload_timestamp=row.uploaded_at, extracted_text=row.extracted_text,
                                chunk_count=len(chunks), chunks=chunks, metadata=row.metadata_json or {},
                                user_id=row.owner_id, status=row.status, failure_reason=row.failure_reason,
                                version_number=row.version_number, file_sha256=row.file_sha256)

    async def ingest_document(self, filename: str, file_bytes: bytes, user_id: str,
                              chunk_size: Optional[int] = None, chunk_overlap: Optional[int] = None) -> IngestedDocument:
        if not user_id or not user_id.strip():
            raise ForbiddenException("An authenticated document owner is required.")
        safe_name, file_type = FileValidator.validate(filename=filename, file_bytes=file_bytes)
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        async with session_scope() as session:
            duplicate = await session.scalar(select(Document.document_id).where(
                Document.owner_id == user_id, Document.file_sha256 == file_hash))
            if duplicate:
                raise ConflictException(f"This exact file is already uploaded as document {duplicate}.")
            previous = await session.scalar(select(Document).where(
                Document.owner_id == user_id,
                func.lower(Document.original_filename) == filename.strip().lower()
            ).order_by(Document.version_number.desc()).limit(1))
            version_number = previous.version_number + 1 if previous else 1
            replaces_document_id = previous.document_id if previous else None
        extraction = LoaderFactory.get_loader(file_type).load(file_bytes=file_bytes, filename=safe_name)
        document_id = str(uuid4())
        chunker = RecursiveCharacterChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        base_meta = dict(extraction.metadata)
        base_meta["user_id"] = user_id
        chunks = chunker.chunk_document(text=extraction.full_text, document_id=document_id,
                                        original_filename=filename, source_type=file_type,
                                        pages=extraction.pages, base_metadata=base_meta)
        for chunk in chunks:
            chunk.user_id = user_id
        relative_path = f"{hashlib.sha256(user_id.encode()).hexdigest()[:24]}/{document_id}.{file_type}"
        target = self._safe_path(relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".tmp")
        try:
            with temporary.open("xb") as stored:
                stored.write(file_bytes)
                stored.flush()
                os.fsync(stored.fileno())
            os.replace(temporary, target)
            async with session_scope() as session:
                row = Document(document_id=document_id, owner_id=user_id, original_filename=filename[:512],
                               stored_filename=f"{document_id}.{file_type}", file_type=file_type,
                               file_size_bytes=len(file_bytes), storage_path=relative_path,
                               status="PROCESSING", extracted_text=extraction.full_text,
                               file_sha256=file_hash, version_number=version_number,
                               replaces_document_id=replaces_document_id,
                               metadata_json={**extraction.metadata, "sanitized_filename": safe_name,
                                              "processing_method": extraction.metadata.get("extraction_method", file_type),
                                              "quality_warnings": self._quality_warnings(extraction.full_text, extraction.pages),
                                              "chunk_size": chunker.chunk_size, "chunk_overlap": chunker.chunk_overlap})
                session.add(row)
                for chunk in chunks:
                    session.add(DocumentChunkRecord(chunk_id=chunk.chunk_id, document_id=document_id,
                                owner_id=user_id, chunk_index=chunk.chunk_index, content=chunk.content,
                                page_number=chunk.metadata.get("page_number"), char_start=chunk.char_start,
                                char_end=chunk.char_end, token_count=chunk.token_count,
                                metadata_json=chunk.metadata))
            # Indexes are derived. Keep a single-worker mutation lock in VectorStoreManager.
            ingested = IngestedDocument(document_id=document_id, original_filename=filename,
                sanitized_filename=safe_name, file_type=file_type, source_type=file_type,
                file_size_bytes=len(file_bytes), extracted_text=extraction.full_text,
                chunk_count=len(chunks), chunks=chunks,
                metadata={**extraction.metadata, "sanitized_filename": safe_name,
                          "chunk_size": chunker.chunk_size, "chunk_overlap": chunker.chunk_overlap,
                          "user_id": user_id, "file_sha256": file_hash}, user_id=user_id,
                status="PROCESSED", version_number=version_number, file_sha256=file_hash)
            vector_store_manager.index_document(ingested)
            from app.retrieval.hybrid_retriever import hybrid_retriever
            hybrid_retriever.sync_keyword_index()
            async with session_scope() as session:
                row = await session.get(Document, document_id)
                row.status = "PROCESSED"
                row.failure_reason = None
                ingested.status = row.status
                ingested.version_number = row.version_number
                ingested.file_sha256 = row.file_sha256
            return ingested
        except Exception as exc:
            try:
                temporary.unlink(missing_ok=True)
                async with session_scope() as session:
                    row = await session.get(Document, document_id)
                    if row is not None:
                        row.status = "FAILED"
                        row.failure_reason = type(exc).__name__[:120]
                    else:
                        target.unlink(missing_ok=True)
                if row is not None:
                    await self.rebuild_index()
            except Exception as cleanup_exc:
                logger.error("Failed to persist document processing failure state (category=%s).",
                             type(cleanup_exc).__name__)
            if isinstance(exc, DocuMindException):
                raise
            if isinstance(exc, IntegrityError):
                raise ConflictException("This file is already registered for this account.") from exc
            if get_settings().is_development:
                logger.exception("Document ingestion failed.")
            else:
                logger.error("Document ingestion failed (category=%s).", type(exc).__name__)
            raise DocuMindException("Document processing failed; the document was not marked ready.",
                                    code="DOCUMENT_PROCESSING_FAILED", status_code=503) from exc

    @staticmethod
    def _quality_warnings(text: str, pages: list) -> list[str]:
        warnings = []
        if len(text.strip()) < 40:
            warnings.append("Very little text was extracted; verify the source document manually.")
        if not pages:
            warnings.append("No page, sheet, or slide provenance was returned by the parser.")
        ocr_pages = [page for page in pages if page.metadata.get("ocr")]
        if ocr_pages and any(page.metadata.get("ocr_confidence") is not None and page.metadata["ocr_confidence"] < 40 for page in ocr_pages):
            warnings.append("One or more OCR sections have low engine confidence; verify extracted text.")
        return warnings

    async def _owned_document(self, document_id: str, user_id: str) -> tuple[IngestedDocument, list[DocumentChunkRecord]]:
        async with session_scope() as session:
            row = await session.get(Document, document_id)
            if row is None:
                raise ResourceNotFoundException(resource_type="Document", resource_id=document_id)
            if not user_id or row.owner_id != user_id:
                raise ForbiddenException("You do not have permission to access this document.")
            chunks = list((await session.scalars(select(DocumentChunkRecord).where(
                DocumentChunkRecord.document_id == document_id,
                DocumentChunkRecord.owner_id == user_id).order_by(DocumentChunkRecord.chunk_index))).all())
            return self._as_ingested(row, chunks), chunks

    async def get_document(self, document_id: str, user_id: str) -> IngestedDocument:
        doc, _ = await self._owned_document(document_id, user_id)
        return doc

    async def get_original_file(self, document_id: str, user_id: str) -> tuple[Path, str, str]:
        async with session_scope() as session:
            row = await session.get(Document, document_id)
            if row is None:
                raise ResourceNotFoundException(resource_type="Document", resource_id=document_id)
            if not user_id or row.owner_id != user_id:
                raise ForbiddenException("You do not have permission to access this document.")
            path = self._safe_path(row.storage_path)
            if not path.is_file():
                raise ResourceNotFoundException("Original uploaded file is unavailable.")
            return path, row.original_filename, row.file_type

    async def retry_processing(self, document_id: str, user_id: str) -> IngestedDocument:
        """Re-extract an owned failed document from its preserved original file."""
        async with session_scope() as session:
            row = await session.get(Document, document_id)
            if row is None:
                raise ResourceNotFoundException(resource_type="Document", resource_id=document_id)
            if row.owner_id != user_id:
                raise ForbiddenException("You do not have permission to access this document.")
            if row.status != "FAILED":
                raise ConflictException("Only failed documents can be retried.")
            file_path = self._safe_path(row.storage_path)
            owner_id, filename, file_type = row.owner_id, row.original_filename, row.file_type
            metadata = dict(row.metadata_json or {})
        if not file_path.is_file():
            raise DocuMindException("The preserved upload is missing; this document cannot be retried.", code="SOURCE_FILE_MISSING", status_code=409)
        file_bytes = file_path.read_bytes()
        extraction = LoaderFactory.get_loader(file_type).load(file_bytes=file_bytes, filename=filename)
        document = await self._persist_reprocessed(document_id, owner_id, filename, file_type, file_bytes, extraction, metadata)
        return document

    async def _persist_reprocessed(self, document_id, owner_id, filename, file_type, file_bytes, extraction, metadata):
        chunker = RecursiveCharacterChunker(chunk_size=metadata.get("chunk_size"), chunk_overlap=metadata.get("chunk_overlap"))
        chunks = chunker.chunk_document(extraction.full_text, document_id, filename, file_type, extraction.pages,
            {**extraction.metadata, "user_id": owner_id})
        for chunk in chunks:
            chunk.user_id = owner_id
        async with session_scope() as session:
            row = await session.get(Document, document_id)
            if row is None or row.owner_id != owner_id or row.status != "FAILED":
                raise ConflictException("Document state changed before retry could be committed.")
            await session.execute(delete(DocumentChunkRecord).where(DocumentChunkRecord.document_id == document_id))
            row.status = "PROCESSING"
            row.failure_reason = None
            row.extracted_text = extraction.full_text
            row.metadata_json = {**metadata, **extraction.metadata, "quality_warnings": self._quality_warnings(extraction.full_text, extraction.pages)}
            for chunk in chunks:
                session.add(DocumentChunkRecord(chunk_id=chunk.chunk_id, document_id=document_id, owner_id=owner_id,
                    chunk_index=chunk.chunk_index, content=chunk.content, page_number=chunk.metadata.get("page_number"),
                    char_start=chunk.char_start, char_end=chunk.char_end, token_count=chunk.token_count, metadata_json=chunk.metadata))
        await self.rebuild_index()
        ingested = IngestedDocument(document_id=document_id, original_filename=filename,
            sanitized_filename=metadata.get("sanitized_filename", filename), file_type=file_type, source_type=file_type,
            file_size_bytes=len(file_bytes), extracted_text=extraction.full_text, chunk_count=len(chunks), chunks=chunks,
            metadata={**metadata, **extraction.metadata, "user_id": owner_id}, user_id=owner_id)
        try:
            vector_store_manager.index_document(ingested)
            from app.retrieval.hybrid_retriever import hybrid_retriever
            hybrid_retriever.sync_keyword_index()
            async with session_scope() as session:
                row = await session.get(Document, document_id)
                row.status = "PROCESSED"
                row.failure_reason = None
                ingested.status = row.status
                ingested.version_number = row.version_number
                ingested.file_sha256 = row.file_sha256
            return ingested
        except Exception as exc:
            async with session_scope() as session:
                row = await session.get(Document, document_id)
                if row:
                    row.status = "FAILED"
                    row.failure_reason = type(exc).__name__[:120]
            await self.rebuild_index()
            raise DocuMindException("Document retry failed; it remains unavailable to retrieval.", code="DOCUMENT_PROCESSING_FAILED", status_code=503) from exc

    async def list_documents(self, user_id: str) -> List[IngestedDocument]:
        if not user_id or not user_id.strip():
            raise ForbiddenException("An authenticated document owner is required.")
        async with session_scope() as session:
            rows = list((await session.scalars(select(Document).options(selectinload(Document.chunks)).where(Document.owner_id == user_id)
                          .order_by(Document.uploaded_at.desc()))).all())
            return [self._as_ingested(row, sorted((chunk for chunk in row.chunks if chunk.owner_id == user_id), key=lambda chunk: chunk.chunk_index))
                    for row in rows]

    async def list_document_summaries(self, user_id: str) -> list[tuple[Document, int]]:
        """Fetch listing metadata and chunk counts without loading chunk text."""
        if not user_id or not user_id.strip():
            raise ForbiddenException("An authenticated document owner is required.")
        chunk_count = select(func.count(DocumentChunkRecord.chunk_id)).where(
            DocumentChunkRecord.document_id == Document.document_id,
            DocumentChunkRecord.owner_id == Document.owner_id).scalar_subquery()
        async with session_scope() as session:
            rows = (await session.execute(select(Document, chunk_count).where(
                Document.owner_id == user_id).order_by(Document.uploaded_at.desc()))).all()
            return [(document, count) for document, count in rows]

    async def list_document_versions(self, document_id: str, user_id: str) -> list[Document]:
        async with session_scope() as session:
            target = await session.get(Document, document_id)
            if target is None:
                raise ResourceNotFoundException(resource_type="Document", resource_id=document_id)
            if target.owner_id != user_id:
                raise ForbiddenException("You do not have permission to access this document.")
            rows = await session.scalars(select(Document).options(selectinload(Document.chunks)).where(
                Document.owner_id == user_id,
                func.lower(Document.original_filename) == target.original_filename.lower()
            ).order_by(Document.version_number.asc()))
            return list(rows)

    async def get_accessible_document_ids(self, user_id: str) -> set[str]:
        """Ask PostgreSQL for the canonical ready corpus for this request owner."""
        if not user_id or not user_id.strip():
            raise ForbiddenException("An authenticated document owner is required.")
        async with session_scope() as session:
            return set((await session.scalars(select(Document.document_id).where(
                Document.owner_id == user_id, Document.status == "PROCESSED"))).all())

    async def delete_document(self, document_id: str, user_id: str) -> bool:
        doc, _ = await self._owned_document(document_id, user_id)
        async with session_scope() as session:
            row = await session.get(Document, document_id)
            row.status = "DELETING"
        # Rebuild derived search state without the tombstoned document, then remove DB and file.
        await self.rebuild_index()
        async with session_scope() as session:
            row = await session.get(Document, document_id)
            if row is not None and row.owner_id == user_id:
                path = self._safe_path(row.storage_path)
            else:
                raise ResourceNotFoundException(resource_type="Document", resource_id=document_id)
        path.unlink(missing_ok=True)
        async with session_scope() as session:
            row = await session.get(Document, document_id)
            if row is not None and row.owner_id == user_id:
                await session.delete(row)
        return True

    async def rebuild_index(self) -> int:
        async with session_scope() as session:
            rows = list((await session.scalars(select(Document).options(selectinload(Document.chunks)).where(
                Document.status == "PROCESSED").order_by(Document.uploaded_at))).all())
            docs = [self._as_ingested(row, sorted((chunk for chunk in row.chunks if chunk.owner_id == row.owner_id), key=lambda chunk: chunk.chunk_index))
                    for row in rows]
        count = vector_store_manager.rebuild_from_documents(docs)
        from app.retrieval.hybrid_retriever import hybrid_retriever
        hybrid_retriever.sync_keyword_index()
        return count

    async def recover(self) -> None:
        """On startup keep incomplete work out of retrieval and rebuild indexes from PostgreSQL."""
        async with session_scope() as session:
            processing = list((await session.scalars(select(Document).where(Document.status == "PROCESSING"))).all())
            for row in processing:
                row.status = "FAILED"
                row.failure_reason = "Interrupted during processing; safe to retry by re-uploading."
            deleting = list((await session.scalars(select(Document).where(Document.status == "DELETING"))).all())
        await self.rebuild_index()
        async with session_scope() as session:
            retry_rows = list((await session.scalars(select(Document).where(Document.status == "FAILED"))).all())
            retry_docs = []
            for row in retry_rows:
                chunks = list((await session.scalars(select(DocumentChunkRecord).where(
                    DocumentChunkRecord.document_id == row.document_id,
                    DocumentChunkRecord.owner_id == row.owner_id).order_by(DocumentChunkRecord.chunk_index))).all())
                if chunks:
                    retry_docs.append((row.document_id, self._as_ingested(row, chunks)))
        for document_id, doc in retry_docs:
            try:
                async with session_scope() as session:
                    stored = await session.get(Document, document_id)
                    file_exists = bool(stored and self._safe_path(stored.storage_path).is_file())
                if not file_exists:
                    continue
                vector_store_manager.index_document(doc)
                async with session_scope() as session:
                    row = await session.get(Document, document_id)
                    if row:
                        row.status = "PROCESSED"
                        row.failure_reason = None
            except Exception as exc:
                logger.warning("Document index recovery attempt failed (%s).", type(exc).__name__)
        from app.retrieval.hybrid_retriever import hybrid_retriever
        hybrid_retriever.sync_keyword_index()
        for row in deleting:
            path = self._safe_path(row.storage_path)
            path.unlink(missing_ok=True)
            async with session_scope() as session:
                current = await session.get(Document, row.document_id)
                if current is not None:
                    await session.delete(current)

    def clear(self) -> None:
        """Removed: application data is never cleared by a process-local service."""
        raise RuntimeError("DocumentService.clear is not supported; use isolated PostgreSQL test data.")


document_service = DocumentService()
