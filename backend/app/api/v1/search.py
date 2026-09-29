"""Hybrid search (Dense Semantic FAISS + Sparse BM25 + Cross-Encoder Reranker) API endpoints."""

from fastapi import APIRouter, status

from app.core.logging import get_logger
from app.retrieval.hybrid_retriever import hybrid_retriever
from app.schemas.common import GenericResponse
from app.schemas.search import SearchRequest, SearchResponse, SearchResultItem

logger = get_logger("search_api")
router = APIRouter()


@router.post(
    "/search",
    response_model=GenericResponse[SearchResponse],
    status_code=status.HTTP_200_OK,
    summary="Hybrid Search (Semantic + BM25 + Reranking)",
    description=(
        "Retrieve the top-K most relevant document chunks for a query using hybrid retrieval: "
        "combining dense semantic search (FAISS), sparse lexical search (BM25), score normalization, "
        "rank fusion, and Cross-Encoder joint reranking."
    ),
    responses={
        200: {"description": "Hybrid search executed successfully."},
        422: {"description": "Validation error on search request payload."},
    },
)
async def hybrid_search_endpoint(request: SearchRequest) -> GenericResponse[SearchResponse]:
    """Execute hybrid similarity search against indexed document chunks."""
    candidates = hybrid_retriever.search(
        query=request.query,
        top_k=request.top_k,
        document_id=request.document_id,
    )

    results: list[SearchResultItem] = [
        SearchResultItem(
            chunk_id=cand.chunk_id,
            document_id=cand.document_id,
            original_filename=cand.filename,
            page_number=cand.page_number,
            chunk_index=cand.chunk_index,
            content=cand.content,
            score=round(cand.score, 4),
            source_type=cand.source_type,
            metadata={
                **cand.metadata,
                "semantic_score": cand.semantic_score,
                "bm25_score": cand.bm25_score,
                "normalized_semantic_score": cand.normalized_semantic_score,
                "normalized_bm25_score": cand.normalized_bm25_score,
                "fusion_score": cand.fusion_score,
                "reranker_score": cand.reranker_score,
                "retrieval_methods": cand.retrieval_methods,
            },
        )
        for cand in candidates
    ]

    response_data = SearchResponse(
        query=request.query,
        total_results=len(results),
        results=results,
    )

    return GenericResponse(data=response_data)
