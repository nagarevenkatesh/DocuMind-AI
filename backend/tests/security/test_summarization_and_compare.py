"""Test suite for Document Summarization and Cross-Document Comparison API endpoints."""

import io
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.rag.llm_service import MockLLMService
from app.services.intelligence_service import intelligence_service


@pytest.fixture(autouse=True)
def clear_documents():
    yield


def test_summarize_document_success(client: TestClient):
    """Test POST /api/v1/documents/{document_id}/summarize on an ingested document."""
    # 1. Ingest a test document
    content = (
        "DocuMind AI Architecture Report.\n\n"
        "Executive Summary: This document details the hybrid retrieval architecture combining FAISS and BM25.\n\n"
        "Key Findings: Hybrid retrieval achieves a 40% improvement in mean reciprocal rank over keyword search.\n\n"
        "Limitations and Risks: Memory usage scales linearly with chunk count if unpruned.\n\n"
        "Action Items: Implement Redis caching for repeated semantic queries."
    )
    upload_res = client.post(
        "/api/v1/documents/upload",
        files={"file": ("architecture_report.txt", io.BytesIO(content.encode("utf-8")), "text/plain")},
    )
    assert upload_res.status_code == 201
    doc_id = upload_res.json()["data"]["document_id"]

    # 2. Call Summarize endpoint
    sum_res = client.post(f"/api/v1/documents/{doc_id}/summarize")
    assert sum_res.status_code == 200
    data = sum_res.json()["data"]

    assert data["document_id"] == doc_id
    assert data["filename"] == "architecture_report.txt"
    assert "summary" in data
    assert "executive_summary" in data["summary"]
    assert len(data["summary"]["key_points"]) > 0
    assert len(data["sources"]) > 0
    assert data["total_chunks_processed"] >= 1


def test_summarize_non_existent_document_returns_404(client: TestClient):
    """Test summarize returns 404 for invalid document ID."""
    response = client.post("/api/v1/documents/doc_nonexistent_999/summarize")
    assert response.status_code == 404
    assert response.json()["success"] is False


def test_compare_documents_success(client: TestClient, monkeypatch):
    """Test POST /api/v1/documents/compare comparing two distinct documents."""
    def compare_fixture(system, user):
        if "Compare all named documents" in system:
            return json.dumps({
                "overall_summary": "Both policies specify annual leave and remote work [S1] [S2].",
                "similarities": ["Both policies specify annual leave [S1] [S2]."],
                "differences": ["Annual leave changes from 20 days [S1] to 28 days [S2]."],
            })
        return user

    monkeypatch.setattr(intelligence_service, "llm_service", MockLLMService(custom_generator=compare_fixture))
    # 1. Ingest Document A (v1 Policy)
    doc_a_text = (
        "Policy Version 1.0 (2024).\n"
        "Annual leave allowance is set to 20 days per employee.\n"
        "Remote work is permitted up to 2 days per week."
    )
    res_a = client.post(
        "/api/v1/documents/upload",
        files={"file": ("policy_v1.txt", io.BytesIO(doc_a_text.encode("utf-8")), "text/plain")},
    )
    doc_a_id = res_a.json()["data"]["document_id"]

    # 2. Ingest Document B (v2 Policy)
    doc_b_text = (
        "Policy Version 2.0 (2026).\n"
        "Annual leave allowance is expanded to 28 days per employee.\n"
        "Remote work is permitted up to 4 days per week with manager consent."
    )
    res_b = client.post(
        "/api/v1/documents/upload",
        files={"file": ("policy_v2.txt", io.BytesIO(doc_b_text.encode("utf-8")), "text/plain")},
    )
    doc_b_id = res_b.json()["data"]["document_id"]

    # 3. Call Compare API
    comp_res = client.post(
        "/api/v1/documents/compare",
        json={"document_ids": [doc_a_id, doc_b_id]},
    )
    assert comp_res.status_code == 200
    comp_data = comp_res.json()["data"]

    assert len(comp_data["document_names"]) == 2
    assert "policy_v1.txt" in comp_data["document_names"]
    assert "policy_v2.txt" in comp_data["document_names"]
    assert "overall_summary" in comp_data
    assert len(comp_data["similarities"]) > 0
    assert len(comp_data["differences"]) > 0
    assert len(comp_data["sources"]) >= 2


def test_compare_documents_validation_errors(client: TestClient):
    """Test validation errors: less than 2 document IDs, or non-existent IDs."""
    # Less than 2 documents in payload
    res_single = client.post(
        "/api/v1/documents/compare",
        json={"document_ids": ["doc_single"]},
    )
    assert res_single.status_code == 422

    # Non-existent IDs
    res_missing = client.post(
        "/api/v1/documents/compare",
        json={"document_ids": ["doc_missing_1", "doc_missing_2"]},
    )
    assert res_missing.status_code == 404
