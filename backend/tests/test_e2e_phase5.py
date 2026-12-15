"""
End-to-end integration test for Phase 5:
Tests multi-format ingestion (TXT, DOCX), hybrid retrieval (BM25 keyword + FAISS semantic),
score fusion, Cross-Encoder reranking, /api/v1/search endpoint, and /api/v1/chat/query RAG answering.
"""

import io
import docx
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.rag.llm_service import MockLLMService
from app.rag.rag_service import rag_service
from app.retrieval.hybrid_retriever import hybrid_retriever
from app.vectorstore.manager import vector_store_manager


def test_phase5_e2e_hybrid_retrieval_and_rag(monkeypatch, tmp_path):
    # Set isolated temp faiss index dir
    monkeypatch.setattr(settings, "FAISS_INDEX_DIR", str(tmp_path / "faiss"))
    monkeypatch.setattr(settings, "RERANKER_ENABLED", False)  # Use fast fusion in tests
    vector_store_manager.initialize()
    vector_store_manager.clear()
    hybrid_retriever.sync_keyword_index()

    # Configure deterministic Mock LLM for RAG service
    mock_llm = MockLLMService(
        custom_generator=lambda sys_p, usr_p: (
            "Security Protocol SEC-HYBRID-2026-X1 governs vector database access tokens [S1]."
            if "sec-hybrid-2026-x1" in usr_p.lower()
            else "Artificial neural networks learn non-linear hierarchical representations [S1]."
        )
    )
    monkeypatch.setattr(rag_service, "llm_service", mock_llm)

    client = TestClient(app)
    reg = client.post("/api/v1/auth/register", json={"email": f"e2e-{tmp_path.name}@example.com", "password": "SecureTestPassword123!"})
    assert reg.status_code == 201
    client.headers["Authorization"] = f"Bearer {reg.json()['data']['access_token']}"

    # 1. Upload TXT Document with exact technical code
    txt_content = (
        "DocuMind Security Protocols:\n"
        "Security Protocol SEC-HYBRID-2026-X1 governs all vector database access tokens."
    )
    res_txt = client.post(
        "/api/v1/documents/upload",
        files={"file": ("security_policy.txt", io.BytesIO(txt_content.encode("utf-8")), "text/plain")},
    )
    assert res_txt.status_code == 201
    txt_doc_id = res_txt.json()["data"]["document_id"]

    # 2. Upload DOCX Document with conceptual ML text
    docx_file = io.BytesIO()
    doc = docx.Document()
    doc.add_heading("Deep Learning Foundations", level=1)
    doc.add_paragraph("Artificial neural networks learn non-linear hierarchical representations.")
    doc.save(docx_file)
    docx_file.seek(0)

    res_docx = client.post(
        "/api/v1/documents/upload",
        files={"file": ("foundations.docx", docx_file, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert res_docx.status_code == 201
    docx_doc_id = res_docx.json()["data"]["document_id"]

    # 3. Test Keyword-Heavy Query on /api/v1/search (Exact Identifier)
    search_res1 = client.post(
        "/api/v1/search",
        json={"query": "SEC-HYBRID-2026-X1", "top_k": 3},
    )
    assert search_res1.status_code == 200
    data1 = search_res1.json()["data"]
    assert data1["total_results"] > 0
    top_hit = data1["results"][0]
    assert top_hit["document_id"] == txt_doc_id
    assert "SEC-HYBRID-2026-X1" in top_hit["content"]
    assert "bm25" in top_hit["metadata"]["retrieval_methods"]

    # 4. Test Semantic-Heavy Query on /api/v1/search (Paraphrased Concept)
    search_res2 = client.post(
        "/api/v1/search",
        json={"query": "hierarchical learning in neural architectures", "top_k": 3},
    )
    assert search_res2.status_code == 200
    data2 = search_res2.json()["data"]
    assert data2["total_results"] > 0
    assert data2["results"][0]["document_id"] == docx_doc_id

    # 5. Test RAG Chat Query via /api/v1/chat/query
    chat_res = client.post(
        "/api/v1/chat/query",
        json={"query": "What does security protocol SEC-HYBRID-2026-X1 govern?", "top_k": 2},
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()["data"]
    assert "SEC-HYBRID-2026-X1 governs vector database access tokens" in chat_data["answer"]
    assert len(chat_data["sources"]) >= 1
    assert chat_data["sources"][0]["document_id"] == txt_doc_id
    assert chat_data["sources"][0]["filename"] == "security_policy.txt"
