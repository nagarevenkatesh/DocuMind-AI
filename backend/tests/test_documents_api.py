"""Integration tests for Document Ingestion API endpoints (/api/v1/documents)."""

import io
import docx
import pytest
from httpx import AsyncClient

from app.services.document_service import document_service


@pytest.fixture(autouse=True)
def clean_document_store():
    """Ensure in-memory document store is clean before each test."""
    document_service.clear()
    yield
    document_service.clear()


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


def make_docx_bytes() -> bytes:
    """Generate minimal valid DOCX bytes."""
    doc = docx.Document()
    doc.add_heading("Project Report", level=1)
    doc.add_paragraph("DocuMind AI ingestion test paragraph.")
    stream = io.BytesIO()
    doc.save(stream)
    return stream.getvalue()


@pytest.mark.asyncio
async def test_upload_txt_document_success(async_client: AsyncClient):
    """Verify uploading a plain text file succeeds."""
    txt_content = b"DocuMind AI is a serious final-year placement project.\n\nIt handles multi-format ingestion."
    files = {"file": ("test_doc.txt", txt_content, "text/plain")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 201

    payload = response.json()
    assert payload["success"] is True
    data = payload["data"]
    assert data["original_filename"] == "test_doc.txt"
    assert data["file_type"] == "txt"
    assert data["status"] == "PROCESSED"
    assert data["chunk_count"] >= 1
    assert len(data["chunks_preview"]) >= 1


@pytest.mark.asyncio
async def test_upload_markdown_document_success(async_client: AsyncClient):
    """Verify uploading a Markdown file succeeds."""
    md_content = b"# System Design\n\n## Subsystems\n- Ingestion\n- Retrieval"
    files = {"file": ("design.md", md_content, "text/markdown")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 201

    data = response.json()["data"]
    assert data["file_type"] == "md"
    assert data["chunk_count"] >= 1


@pytest.mark.asyncio
async def test_upload_csv_document_success(async_client: AsyncClient):
    """Verify uploading a CSV file succeeds."""
    csv_content = b"Name,Role,Experience\nAlex,Lead,5 Years\nBeth,Engineer,3 Years"
    files = {"file": ("team.csv", csv_content, "text/csv")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 201

    data = response.json()["data"]
    assert data["file_type"] == "csv"
    assert "Alex" in data["chunks_preview"][0]["content"]


@pytest.mark.asyncio
async def test_upload_docx_document_success(async_client: AsyncClient):
    """Verify uploading a DOCX file succeeds."""
    docx_bytes = make_docx_bytes()
    files = {"file": ("report.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 201

    data = response.json()["data"]
    assert data["file_type"] == "docx"
    assert data["chunk_count"] >= 1


@pytest.mark.asyncio
async def test_upload_pdf_document_success(async_client: AsyncClient):
    """Verify uploading a PDF file succeeds."""
    pdf_bytes = make_pdf_bytes("DocuMind AI PDF Upload Test")
    files = {"file": ("paper.pdf", pdf_bytes, "application/pdf")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 201

    data = response.json()["data"]
    assert data["file_type"] == "pdf"
    assert data["chunk_count"] >= 1


@pytest.mark.asyncio
async def test_upload_unsupported_file_type_rejected(async_client: AsyncClient):
    """Verify unsupported file extensions return 400 Bad Request."""
    files = {"file": ("script.py", b"print('hello')", "text/x-python")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 400

    error_data = response.json()
    assert error_data["success"] is False
    assert error_data["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


@pytest.mark.asyncio
async def test_upload_spoofed_file_rejected(async_client: AsyncClient):
    """Verify spoofed file headers return 400 Bad Request."""
    fake_pdf = b"This is plain text pretending to be a PDF."
    files = {"file": ("fake.pdf", fake_pdf, "application/pdf")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 400

    error_data = response.json()
    assert error_data["success"] is False
    assert error_data["error"]["code"] == "CORRUPTED_FILE"


@pytest.mark.asyncio
async def test_upload_empty_file_rejected(async_client: AsyncClient):
    """Verify 0-byte upload returns 400 Bad Request."""
    files = {"file": ("empty.txt", b"", "text/plain")}

    response = await async_client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 400

    error_data = response.json()
    assert error_data["success"] is False
    assert error_data["error"]["code"] == "EMPTY_DOCUMENT"


@pytest.mark.asyncio
async def test_get_document_details_and_listing(async_client: AsyncClient):
    """Verify listing documents and retrieving specific document details by ID."""
    # 1. Upload a document
    txt_content = b"DocuMind AI document details test."
    files = {"file": ("details_test.txt", txt_content, "text/plain")}
    upload_res = await async_client.post("/api/v1/documents/upload", files=files)
    doc_id = upload_res.json()["data"]["document_id"]

    # 2. List documents
    list_res = await async_client.get("/api/v1/documents")
    assert list_res.status_code == 200
    list_data = list_res.json()["data"]
    assert list_data["total"] == 1
    assert list_data["items"][0]["document_id"] == doc_id

    # 3. Get document details
    detail_res = await async_client.get(f"/api/v1/documents/{doc_id}")
    assert detail_res.status_code == 200
    detail_data = detail_res.json()["data"]
    assert detail_data["document_id"] == doc_id
    assert len(detail_data["chunks"]) == 1
    assert "DocuMind AI document details test." in detail_data["extracted_text_preview"]

    # 4. Delete document
    del_res = await async_client.delete(f"/api/v1/documents/{doc_id}")
    assert del_res.status_code == 200

    # 5. Verify 404 after deletion
    get_after_del = await async_client.get(f"/api/v1/documents/{doc_id}")
    assert get_after_del.status_code == 404
    assert get_after_del.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


@pytest.mark.asyncio
async def test_get_non_existent_document_returns_404(async_client: AsyncClient):
    """Verify 404 when querying an invalid document ID."""
    response = await async_client.get("/api/v1/documents/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
