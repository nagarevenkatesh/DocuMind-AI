"""Document ingestion, retrieval, and management API endpoints."""

import asyncio
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.core.exceptions import FileTooLargeException
from app.core.logging import get_logger
from app.core.security import TokenData, get_current_user
from app.schemas.common import GenericResponse
from app.schemas.document import (
    ChunkResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentSummaryItem,
    DocumentUploadResponse,
)
from app.schemas.intelligence import (
    DocumentComparisonRequest,
    DocumentComparisonResponse,
    DocumentSummaryResponse,
)
from app.cache.cache_service import cache_service
from app.services.document_service import document_service
from app.services.intelligence_service import intelligence_service
from app.ingestion.file_validator import FileValidator
from app.core.rate_limit import user_rate_limit

logger = get_logger("documents_api")
router = APIRouter()
_upload_slots = get_settings().MAX_CONCURRENT_UPLOADS
_active_uploads = 0
_upload_lock = asyncio.Lock()
_UPLOAD_READ_CHUNK_SIZE = 64 * 1024


async def _read_upload_bounded(file: UploadFile, max_bytes: int) -> bytes:
    """Read a spooled upload incrementally and stop as soon as the cap is crossed."""
    if file.size is not None and file.size > max_bytes:
        raise FileTooLargeException(f"Upload exceeds the {max_bytes // (1024 * 1024)}MB limit.")

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(min(_UPLOAD_READ_CHUNK_SIZE, max_bytes - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise FileTooLargeException(f"Upload exceeds the {max_bytes // (1024 * 1024)}MB limit.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/documents/upload",
    dependencies=[Depends(user_rate_limit("upload", 8))],
    response_model=GenericResponse[DocumentUploadResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Upload & Ingest Document",
    description=(
        "Upload PDF, DOCX, TXT, Markdown, CSV, XLSX, PPTX, PNG, JPEG, or TIFF to validate, "
        "extract, clean, and chunk its contents for downstream vector retrieval."
    ),
    responses={
        201: {"description": "Document successfully ingested and chunked."},
        400: {"description": "Validation error, unsupported file type, or empty file."},
        413: {"description": "File exceeds maximum upload size (20MB default)."},
        422: {"description": "Extraction or parsing failure."},
    },
)
async def upload_document(
    file: UploadFile = File(..., description="Document file to upload (PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PNG, JPEG, TIFF)"),
    chunk_size: Optional[int] = Query(None, description="Optional chunk character size (default: 1000)", ge=100, le=5000),
    chunk_overlap: Optional[int] = Query(None, description="Optional chunk overlap (default: 150)", ge=0, le=1000),
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[DocumentUploadResponse]:
    """Upload, validate, extract, and chunk a document."""
    global _active_uploads
    slot_reserved = False
    try:
        async with _upload_lock:
            if _active_uploads >= _upload_slots:
                raise HTTPException(status_code=429, detail="Document processing capacity is busy. Retry shortly.")
            _active_uploads += 1
            slot_reserved = True
        file_bytes = await _read_upload_bounded(file, get_settings().max_upload_size_bytes)
        filename = file.filename or "uploaded_file"
        user_id = current_user.user_id

        ingested_doc = await document_service.ingest_document(
            filename=filename,
            file_bytes=file_bytes,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            user_id=user_id,
        )

        # Build chunks preview (first 3 chunks)
        preview_chunks = [
            ChunkResponse(
                chunk_id=c.chunk_id,
                document_id=c.document_id,
                chunk_index=c.chunk_index,
                content=c.content,
                char_start=c.char_start,
                char_end=c.char_end,
                token_count=c.token_count,
                metadata=c.metadata,
            )
            for c in ingested_doc.chunks[:3]
        ]

        response_data = DocumentUploadResponse(
            document_id=ingested_doc.document_id,
            original_filename=ingested_doc.original_filename,
            file_type=ingested_doc.file_type,
            file_size_bytes=ingested_doc.file_size_bytes,
            status="PROCESSED",
            version_number=ingested_doc.version_number,
            chunk_count=ingested_doc.chunk_count,
            chunks_preview=preview_chunks,
            message=f"Successfully processed {ingested_doc.chunk_count} chunks from '{ingested_doc.original_filename}'.",
        )

        # Invalidate cached RAG queries as the document corpus has changed
        try:
            await cache_service.invalidate_all_rag_cache()
        except Exception as err:
            logger.warning("RAG cache invalidation after upload failed (%s).", type(err).__name__)

        return GenericResponse(data=response_data)

    finally:
        if slot_reserved:
            async with _upload_lock:
                _active_uploads -= 1
        await file.close()


@router.get(
    "/documents",
    response_model=GenericResponse[DocumentListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Ingested Documents",
    description="Retrieve document metadata owned by the authenticated user from PostgreSQL.",
)
async def list_documents(
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[DocumentListResponse]:
    """List documents persisted for the authenticated owner."""
    docs = await document_service.list_document_summaries(user_id=current_user.user_id)
    items = [
        DocumentSummaryItem(
            document_id=d.document_id,
            original_filename=d.original_filename,
            file_type=d.file_type,
            file_size_bytes=d.file_size_bytes,
            chunk_count=chunk_count,
            upload_timestamp=d.uploaded_at,
            status=d.status,
            version_number=d.version_number,
            quality_warnings=(d.metadata_json or {}).get("quality_warnings", []),
        )
        for d, chunk_count in docs
    ]
    return GenericResponse(data=DocumentListResponse(total=len(items), items=items))


@router.get(
    "/documents/{document_id}",
    response_model=GenericResponse[DocumentDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Document Details & Chunks",
    description="Retrieve metadata, extracted text preview, and all chunks for a specific document.",
    responses={
        200: {"description": "Document details retrieved successfully."},
        404: {"description": "Document not found."},
    },
)
async def get_document(
    document_id: str,
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[DocumentDetailResponse]:
    """Get full details and all generated chunks for an ingested document."""
    doc = await document_service.get_document(document_id, user_id=current_user.user_id)

    all_chunks = [
        ChunkResponse(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            chunk_index=c.chunk_index,
            content=c.content,
            char_start=c.char_start,
            char_end=c.char_end,
            token_count=c.token_count,
            metadata=c.metadata,
        )
        for c in doc.chunks
    ]

    response_data = DocumentDetailResponse(
        document_id=doc.document_id,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        upload_timestamp=doc.upload_timestamp,
        extracted_text_preview=doc.extracted_text[:500] + ("..." if len(doc.extracted_text) > 500 else ""),
        chunk_count=doc.chunk_count,
        chunks=all_chunks,
        metadata=doc.metadata,
        status=doc.status,
        failure_reason=doc.failure_reason,
        version_number=doc.version_number,
        file_sha256=doc.file_sha256,
    )

    return GenericResponse(data=response_data)


@router.get("/documents/{document_id}/versions", response_model=GenericResponse[DocumentListResponse],
            summary="List versions of an owned document")
async def list_document_versions(document_id: str, current_user: TokenData = Depends(get_current_user)) -> GenericResponse[DocumentListResponse]:
    rows = await document_service.list_document_versions(document_id, current_user.user_id)
    items = [DocumentSummaryItem(document_id=row.document_id, original_filename=row.original_filename,
        file_type=row.file_type, file_size_bytes=row.file_size_bytes, chunk_count=len(row.chunks),
        upload_timestamp=row.uploaded_at, status=row.status, version_number=row.version_number,
        quality_warnings=(row.metadata_json or {}).get("quality_warnings", [])) for row in rows]
    return GenericResponse(data=DocumentListResponse(total=len(items), items=items))


@router.delete(
    "/documents/{document_id}",
    response_model=GenericResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Delete Ingested Document",
    description="Remove a document, its persistent chunks, stored file, and derived index entries.",
    responses={
        200: {"description": "Document removed successfully."},
        403: {"description": "Forbidden: Requesting user is not the owner of this document."},
        404: {"description": "Document not found."},
    },
)
async def delete_document(
    document_id: str,
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[dict]:
    """Delete an owned document through the staged database/file/index workflow."""
    await document_service.delete_document(document_id, user_id=current_user.user_id)

    # Invalidate cached RAG queries as the document corpus has changed
    try:
        await cache_service.invalidate_all_rag_cache()
    except Exception as err:
        logger.warning("RAG cache invalidation after document deletion failed (%s).", type(err).__name__)

    return GenericResponse(data={"message": f"Document '{document_id}' successfully removed.", "document_id": document_id})


@router.get("/documents/{document_id}/file", include_in_schema=True, summary="Download original document")
async def download_document(document_id: str, current_user: TokenData = Depends(get_current_user)) -> FileResponse:
    """Stream the preserved original only after the authenticated owner check."""
    path, filename, _ = await document_service.get_original_file(document_id, current_user.user_id)
    return FileResponse(path, filename=FileValidator.sanitize_filename(filename), content_disposition_type="inline")


@router.post("/documents/{document_id}/retry", response_model=GenericResponse[DocumentUploadResponse],
             status_code=status.HTTP_200_OK, summary="Retry failed document processing",
             dependencies=[Depends(user_rate_limit("document_retry", 5))])
async def retry_document(document_id: str, current_user: TokenData = Depends(get_current_user)) -> GenericResponse[DocumentUploadResponse]:
    doc = await document_service.retry_processing(document_id, current_user.user_id)
    try:
        await cache_service.invalidate_all_rag_cache()
    except Exception as err:
        logger.warning("Failed to invalidate RAG cache after document retry (%s).", type(err).__name__)
    return GenericResponse(data=DocumentUploadResponse(document_id=doc.document_id, original_filename=doc.original_filename,
        file_type=doc.file_type, file_size_bytes=doc.file_size_bytes, status=doc.status,
        chunk_count=doc.chunk_count, version_number=doc.version_number,
        message="Document was re-extracted and indexed successfully."))


@router.post(
    "/documents/{document_id}/summarize",
    dependencies=[Depends(user_rate_limit("summarize", 10))],
    response_model=GenericResponse[DocumentSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="Generate Structured Document Summary",
    description="Generate a grounded, structured executive summary with findings, risks, and citations.",
    responses={
        200: {"description": "Document summary successfully generated."},
        404: {"description": "Document not found."},
        422: {"description": "Document has no content to summarize."},
    },
)
async def summarize_document(
    document_id: str,
    section: Optional[str] = Query(None, min_length=2, max_length=160, description="Optional section phrase used to select matching passages"),
    detail: str = Query("detailed", pattern="^(concise|detailed)$"),
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[DocumentSummaryResponse]:
    """Generate structured summary and citations for an ingested document."""
    summary_data = await intelligence_service.summarize_document(
        document_id, user_id=current_user.user_id, section=section, detail=detail
    )
    return GenericResponse(
        data=summary_data,
        message=f"Successfully generated summary for '{summary_data.filename}'.",
    )


@router.post(
    "/documents/compare",
    dependencies=[Depends(user_rate_limit("compare", 5))],
    response_model=GenericResponse[DocumentComparisonResponse],
    status_code=status.HTTP_200_OK,
    summary="Cross-Document Comparison",
    description="Compare two or more ingested documents to identify similarities, differences, and factual conflicts.",
    responses={
        200: {"description": "Cross-document comparison successfully generated."},
        400: {"description": "Requires at least 2 distinct document IDs."},
        404: {"description": "One or more target documents not found."},
    },
)
async def compare_documents(
    req: DocumentComparisonRequest,
    current_user: TokenData = Depends(get_current_user),
) -> GenericResponse[DocumentComparisonResponse]:
    """Perform grounded cross-document comparative analysis."""
    comparison_data = await intelligence_service.compare_documents(req.document_ids, user_id=current_user.user_id)
    return GenericResponse(
        data=comparison_data,
        message="Cross-document comparison successfully generated.",
    )

