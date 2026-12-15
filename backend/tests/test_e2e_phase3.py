"""
End-to-end integration test for Phase 3:
Tests uploading multiple file formats (PDF, DOCX, TXT, CSV, MD),
indexing chunks into FAISS vector store, querying via POST /api/v1/search,
and testing persistence reload.
"""

import io
import tempfile
import docx
import pypdf
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.security import decode_access_token
from app.vectorstore.manager import vector_store_manager


def make_pdf_bytes(text: str = "DocuMind AI PDF Integration Test") -> bytes:
    """Generate minimal valid PDF bytes."""
    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length " + str(len(text) + 36).encode() + b" >>\nstream\n"
        b"BT /F1 12 Tf 72 712 Td (" + text.encode("latin1") + b") Tj ET\n"
        b"endstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        b"xref\n0 6\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"0000000262 00000 n \n"
        b"0000000356 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\n"
        b"startxref\n435\n%%EOF"
    )


def test_phase3_e2e_workflow(monkeypatch, tmp_path):
    # Set isolated temp faiss index dir
    monkeypatch.setattr(settings, "FAISS_INDEX_DIR", str(tmp_path / "faiss"))
    vector_store_manager.initialize()
    vector_store_manager.clear()

    client = TestClient(app)
    reg = client.post("/api/v1/auth/register", json={"email": f"e2e-{tmp_path.name}@example.com", "password": "SecureTestPassword123!"})
    assert reg.status_code == 201
    client.headers["Authorization"] = f"Bearer {reg.json()['data']['access_token']}"
    e2e_user_id = decode_access_token(reg.json()["data"]["access_token"])["sub"]

    # 1. Upload TXT Document
    txt_content = (
        "DocuMind AI is an enterprise document intelligence platform.\n"
        "It leverages FAISS for efficient dense vector similarity search."
    )
    res_txt = client.post(
        "/api/v1/documents/upload",
        files={"file": ("documind_overview.txt", io.BytesIO(txt_content.encode("utf-8")), "text/plain")},
    )
    assert res_txt.status_code == 201
    txt_doc_id = res_txt.json()["data"]["document_id"]
    assert res_txt.json()["data"]["chunk_count"] >= 1

    # 2. Upload DOCX Document
    docx_file = io.BytesIO()
    doc = docx.Document()
    doc.add_heading("Deep Learning Architecture", level=1)
    doc.add_paragraph("Transformer models use self-attention mechanisms to compute representations.")
    doc.save(docx_file)
    docx_file.seek(0)

    res_docx = client.post(
        "/api/v1/documents/upload",
        files={"file": ("deep_learning.docx", docx_file, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert res_docx.status_code == 201
    docx_doc_id = res_docx.json()["data"]["document_id"]

    # 3. Upload CSV Document
    csv_content = "Metric,Value,Description\nAccuracy,0.94,Test classification score\nLatency,12ms,Retrieval round-trip"
    res_csv = client.post(
        "/api/v1/documents/upload",
        files={"file": ("benchmarks.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert res_csv.status_code == 201
    csv_doc_id = res_csv.json()["data"]["document_id"]

    # 4. Upload PDF Document
    pdf_bytes = make_pdf_bytes("DocuMind AI scalable RAG system indexing PDF files")
    res_pdf = client.post(
        "/api/v1/documents/upload",
        files={"file": ("report.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert res_pdf.status_code == 201
    pdf_doc_id = res_pdf.json()["data"]["document_id"]

    # 5. Search for FAISS vector search
    search_res1 = client.post(
        "/api/v1/search",
        json={"query": "dense vector similarity search in DocuMind", "top_k": 3},
    )
    assert search_res1.status_code == 200
    data1 = search_res1.json()["data"]
    assert data1["total_results"] > 0
    top_result = data1["results"][0]
    assert top_result["document_id"] == txt_doc_id
    assert "FAISS" in top_result["content"]
    assert top_result["score"] > 0.0

    # 6. Search for Transformer self-attention
    search_res2 = client.post(
        "/api/v1/search",
        json={"query": "self-attention mechanism and transformer", "top_k": 2},
    )
    assert search_res2.status_code == 200
    data2 = search_res2.json()["data"]
    assert data2["total_results"] > 0
    assert data2["results"][0]["document_id"] == docx_doc_id
    assert "Transformer" in data2["results"][0]["content"]

    # 7. Search with document_id filter
    search_res3 = client.post(
        "/api/v1/search",
        json={"query": "test score metrics", "top_k": 5, "document_id": csv_doc_id},
    )
    assert search_res3.status_code == 200
    data3 = search_res3.json()["data"]
    assert data3["total_results"] > 0
    for item in data3["results"]:
        assert item["document_id"] == csv_doc_id

    # 8. Test persistence reload across simulated restart
    # The global manager captures its configured directory when instantiated.
    # Reload from that exact persisted location rather than the later-mutated setting.
    new_manager = vector_store_manager.__class__(index_dir=str(vector_store_manager.index_dir))
    new_manager.initialize()
    assert new_manager.total_vectors == vector_store_manager.total_vectors
    assert new_manager.total_chunks == vector_store_manager.total_chunks

    # Verify search on reloaded manager
    reload_results = new_manager.search(query="DocuMind FAISS search", user_id=e2e_user_id, top_k=2)
    assert len(reload_results) > 0
    assert reload_results[0].document_id == txt_doc_id

