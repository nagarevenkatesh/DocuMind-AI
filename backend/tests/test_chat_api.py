"""Integration tests for Chat & RAG query API endpoint (/api/v1/chat/query)."""

import pytest
from httpx import AsyncClient

from app.rag.llm_service import MockLLMService
from app.rag.rag_service import rag_service
from app.services.document_service import document_service
from app.vectorstore.manager import vector_store_manager


@pytest.fixture(autouse=True)
def clean_stores():
    """Ensure stores are clean before each test."""
    document_service.clear()
    vector_store_manager.clear()
    yield
    document_service.clear()
    vector_store_manager.clear()


@pytest.mark.asyncio
async def test_chat_query_empty_store_returns_no_context(async_client: AsyncClient):
    """Querying an empty store returns 200 with fallback answer and empty sources."""
    response = await async_client.post(
        "/api/v1/chat/query",
        json={"query": "What are the compliance rules?"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    data = payload["data"]
    assert "could not find relevant information" in data["answer"].lower()
    assert data["sources"] == []
    assert data["context_chunks_count"] == 0


@pytest.mark.asyncio
async def test_chat_query_validation_error(async_client: AsyncClient):
    """Sending empty or whitespace query triggers 422 Unprocessable Entity."""
    response = await async_client.post(
        "/api/v1/chat/query",
        json={"query": "   "},
    )
    assert response.status_code == 422
    payload = response.json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_chat_query_with_uploaded_document(async_client: AsyncClient, monkeypatch):
    """Upload document then successfully answer query using RAG pipeline."""
    # 1. Upload a plain text document
    txt_content = (
        "DocuMind AI Leave Policy:\n"
        "Employees are entitled to 20 days of paid annual leave per calendar year.\n"
        "Unused leave up to 5 days can be carried forward to the next year."
    )
    upload_res = await async_client.post(
        "/api/v1/documents/upload",
        files={"file": ("leave_policy.txt", txt_content.encode("utf-8"), "text/plain")},
    )
    assert upload_res.status_code == 201
    doc_id = upload_res.json()["data"]["document_id"]

    # 2. Configure Mock LLM for RAG service
    mock_llm = MockLLMService(default_response="Employees receive 20 days of paid annual leave per year.")
    monkeypatch.setattr(rag_service, "llm_service", mock_llm)

    # 3. Query RAG endpoint
    chat_res = await async_client.post(
        "/api/v1/chat/query",
        json={"query": "How many days of paid annual leave do employees get?", "top_k": 3},
    )
    assert chat_res.status_code == 200
    data = chat_res.json()["data"]
    assert data["query"] == "How many days of paid annual leave do employees get?"
    assert "20 days of paid annual leave" in data["answer"]
    assert len(data["sources"]) >= 1
    assert data["sources"][0]["document_id"] == doc_id
    assert data["sources"][0]["filename"] == "leave_policy.txt"
    assert data["sources"][0]["score"] > 0.0


@pytest.mark.asyncio
async def test_chat_query_document_id_filter(async_client: AsyncClient, monkeypatch):
    """Querying with document_id restricts retrieval to the target document."""
    # Upload doc A
    doc_a_res = await async_client.post(
        "/api/v1/documents/upload",
        files={"file": ("doc_a.txt", b"Document A discusses Machine Learning algorithms.", "text/plain")},
    )
    doc_a_id = doc_a_res.json()["data"]["document_id"]

    # Upload doc B
    doc_b_res = await async_client.post(
        "/api/v1/documents/upload",
        files={"file": ("doc_b.txt", b"Document B discusses Quantum Computing principles.", "text/plain")},
    )
    doc_b_id = doc_b_res.json()["data"]["document_id"]

    # Query targeting doc A
    mock_llm = MockLLMService(default_response="Machine Learning algorithms.")
    monkeypatch.setattr(rag_service, "llm_service", mock_llm)

    chat_res = await async_client.post(
        "/api/v1/chat/query",
        json={"query": "What topic is discussed?", "document_id": doc_a_id},
    )
    assert chat_res.status_code == 200
    sources = chat_res.json()["data"]["sources"]
    for source in sources:
        assert source["document_id"] == doc_a_id
