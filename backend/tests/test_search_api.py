"""Integration tests for Semantic Vector Search API (/api/v1/search)."""

import pytest
from httpx import AsyncClient

from app.services.document_service import document_service
from app.vectorstore.manager import vector_store_manager


@pytest.fixture(autouse=True)
def clean_all_stores():
    """Ensure in-memory document store and vector store are clean before each test."""
    document_service.clear()
    vector_store_manager.clear()
    yield
    document_service.clear()
    vector_store_manager.clear()


@pytest.mark.asyncio
async def test_search_empty_store_returns_empty_results(async_client: AsyncClient):
    """Verify search on empty vector store returns 200 OK with 0 results."""
    response = await async_client.post(
        "/api/v1/search",
        json={"query": "What is the project objective?", "top_k": 5},
    )
    assert response.status_code == 200

    payload = response.json()
    assert payload["success"] is True
    data = payload["data"]
    assert data["query"] == "What is the project objective?"
    assert data["total_results"] == 0
    assert data["results"] == []


@pytest.mark.asyncio
async def test_upload_then_semantic_search_success(async_client: AsyncClient):
    """Verify uploading a document indexes it and enables semantic search retrieval."""
    # 1. Upload a document
    doc_content = (
        b"DocuMind AI Architecture Overview\n\n"
        b"The system uses FastAPI for asynchronous REST endpoints.\n\n"
        b"FAISS is utilized for sub-millisecond dense vector similarity retrieval.\n\n"
        b"PostgreSQL stores relational metadata and conversation histories."
    )
    files = {"file": ("architecture.txt", doc_content, "text/plain")}
    upload_res = await async_client.post("/api/v1/documents/upload", files=files)
    assert upload_res.status_code == 201
    doc_id = upload_res.json()["data"]["document_id"]

    # 2. Search for FAISS vector retrieval
    search_res = await async_client.post(
        "/api/v1/search",
        json={"query": "How is dense vector similarity search performed?", "top_k": 3},
    )
    assert search_res.status_code == 200

    data = search_res.json()["data"]
    assert data["total_results"] >= 1
    top_hit = data["results"][0]
    assert "FAISS" in top_hit["content"]
    assert top_hit["document_id"] == doc_id
    assert top_hit["score"] > 0.3  # Positive semantic similarity


@pytest.mark.asyncio
async def test_search_document_filter(async_client: AsyncClient):
    """Verify document_id filter in search request restricts results."""
    # Upload doc 1
    f1 = {"file": ("doc1.txt", b"Quantum computing and quantum superposition.", "text/plain")}
    r1 = await async_client.post("/api/v1/documents/upload", files=f1)
    doc1_id = r1.json()["data"]["document_id"]

    # Upload doc 2
    f2 = {"file": ("doc2.txt", b"Classical computing and boolean logic gates.", "text/plain")}
    r2 = await async_client.post("/api/v1/documents/upload", files=f2)
    doc2_id = r2.json()["data"]["document_id"]

    # Search filtered to doc 1
    search_res = await async_client.post(
        "/api/v1/search",
        json={"query": "computing", "top_k": 5, "document_id": doc1_id},
    )
    assert search_res.status_code == 200
    results = search_res.json()["data"]["results"]
    assert len(results) >= 1
    for hit in results:
        assert hit["document_id"] == doc1_id


@pytest.mark.asyncio
async def test_search_validation_errors(async_client: AsyncClient):
    """Verify 422 errors for invalid search payload (empty query or out-of-range top_k)."""
    # Empty query
    r_empty = await async_client.post("/api/v1/search", json={"query": "", "top_k": 5})
    assert r_empty.status_code == 422

    # top_k = 0 (violates ge=1)
    r_zero = await async_client.post("/api/v1/search", json={"query": "test", "top_k": 0})
    assert r_zero.status_code == 422

    # top_k = 100 (violates le=20)
    r_large = await async_client.post("/api/v1/search", json={"query": "test", "top_k": 100})
    assert r_large.status_code == 422
