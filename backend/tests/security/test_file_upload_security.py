"""Test suite for file ingestion security: path traversal, type spoofing, size limits."""

import io
import pytest
from fastapi.testclient import TestClient

from app.services.document_service import document_service


@pytest.fixture(autouse=True)
def reset_store():
    document_service.clear()
    yield
    document_service.clear()


def test_file_upload_path_traversal_sanitization(client: TestClient):
    """Test that path traversal attempts in filename are safely stripped/sanitized."""
    traversal_filename = "../../../../etc/passwd.txt"
    content = "Legitimate document content about system architecture."

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": (traversal_filename, io.BytesIO(content.encode("utf-8")), "text/plain")},
    )

    assert response.status_code == 201
    doc_data = response.json()["data"]
    # Path traversal characters should not escape the storage model
    assert "/" not in doc_data["document_id"]
    assert "\\" not in doc_data["document_id"]


def test_unsupported_file_extension_rejected(client: TestClient):
    """Test uploading unsupported executable or script files is rejected."""
    bad_files = [
        ("malicious.exe", b"MZ\x90\x00\x03\x00\x00\x00", "application/x-msdownload"),
        ("script.sh", b"#!/bin/bash\nrm -rf /", "text/x-shellscript"),
        ("payload.py", b"import os; os.system('echo hacked')", "text/x-python"),
    ]

    for filename, content, ctype in bad_files:
        response = client.post(
            "/api/v1/documents/upload",
            files={"file": (filename, io.BytesIO(content), ctype)},
        )
        assert response.status_code == 400
        assert response.json()["success"] is False


def test_empty_file_upload_rejected(client: TestClient):
    """Test that zero-byte empty files fail safely."""
    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("empty.txt", io.BytesIO(b""), "text/plain")},
    )
    assert response.status_code == 400
    assert response.json()["success"] is False
