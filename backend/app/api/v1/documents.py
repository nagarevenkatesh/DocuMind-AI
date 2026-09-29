"""Document ingestion, retrieval, and management API endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from app.core.exceptions import ResourceNotFoundException
from app.core.logging import get_logger
from app.core.security import TokenData, get_optional_user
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

logger = get_logger("documents_api")
router = APIRouter()


@router.post(
    "/documents/upload",
    response_model=GenericResponse[DocumentUploadResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Upload & Ingest Document",
    description=(
        "Upload a supported document (`.pdf`, `.docx`, `.txt`, `.md`, `.csv`) to validate, "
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
    file: UploadFile = File(..., description="Document file to upload (.pdf, .docx, .txt, .md, .csv)"),
    chunk_size: Optional[int] = Query(None, description="Optional chunk character size (default: 1000)", ge=100, le=5000),
    chunk_overlap: Optional[int] = Query(None, description="Optional chunk overlap (default: 150)", ge=0, le=1000),
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[DocumentUploadResponse]:
    """Upload, validate, extract, and chunk a document."""
    try:
        file_bytes = await file.read()
        filename = file.filename or "uploaded_file"
        user_id = current_user.user_id if current_user else None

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
            chunk_count=ingested_doc.chunk_count,
            chunks_preview=preview_chunks,
            message=f"Successfully processed {ingested_doc.chunk_count} chunks from '{ingested_doc.original_filename}'.",
        )

        # Invalidate cached RAG queries as the document corpus has changed
        try:
            await cache_service.invalidate_all_rag_cache()
        except Exception as err:
            logger.warning(f"Failed to invalidate RAG cache after upload: {err}")

        return GenericResponse(data=response_data)

    finally:
        await file.close()


@router.get(
    "/documents",
    response_model=GenericResponse[DocumentListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Ingested Documents",
    description="Retrieve all currently ingested documents from the in-memory document store.",
)
async def list_documents(
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[DocumentListResponse]:
    """List all ingested documents in memory."""
    user_id = current_user.user_id if current_user else None
    docs = document_service.list_documents(user_id=user_id)
    items = [
        DocumentSummaryItem(
            document_id=d.document_id,
            original_filename=d.original_filename,
            file_type=d.file_type,
            file_size_bytes=d.file_size_bytes,
            chunk_count=d.chunk_count,
            upload_timestamp=d.upload_timestamp,
        )
        for d in docs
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
async def get_document(document_id: str) -> GenericResponse[DocumentDetailResponse]:
    """Get full details and all generated chunks for an ingested document."""
    doc = document_service.get_document(document_id)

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
    )

    return GenericResponse(data=response_data)


@router.delete(
    "/documents/{document_id}",
    response_model=GenericResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Delete Ingested Document",
    description="Remove a document and its chunks from the in-memory store.",
    responses={
        200: {"description": "Document removed successfully."},
        403: {"description": "Forbidden: Requesting user is not the owner of this document."},
        404: {"description": "Document not found."},
    },
)
async def delete_document(
    document_id: str,
    current_user: Optional[TokenData] = Depends(get_optional_user),
) -> GenericResponse[dict]:
    """Delete an ingested document from memory and invalidate RAG cache with ownership authorization."""
    requesting_user_id = current_user.user_id if current_user else None
    deleted = document_service.delete_document(document_id, requesting_user_id=requesting_user_id)
    if not deleted:
        raise ResourceNotFoundException(f"Document with ID '{document_id}' not found.")

    # Invalidate cached RAG queries as the document corpus has changed
    try:
        await cache_service.invalidate_all_rag_cache()
    except Exception as err:
        logger.warning(f"Failed to invalidate RAG cache after document deletion: {err}")

    return GenericResponse(data={"message": f"Document '{document_id}' successfully removed.", "document_id": document_id})


@router.post(
    "/documents/{document_id}/summarize",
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
async def summarize_document(document_id: str) -> GenericResponse[DocumentSummaryResponse]:
    """Generate structured summary and citations for an ingested document."""
    summary_data = await intelligence_service.summarize_document(document_id)
    return GenericResponse(
        data=summary_data,
        message=f"Successfully generated summary for '{summary_data.filename}'.",
    )


@router.post(
    "/documents/compare",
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
) -> GenericResponse[DocumentComparisonResponse]:
    """Perform grounded cross-document comparative analysis."""
    comparison_data = await intelligence_service.compare_documents(req.document_ids)
    return GenericResponse(
        data=comparison_data,
        message="Cross-document comparison successfully generated.",
    )

