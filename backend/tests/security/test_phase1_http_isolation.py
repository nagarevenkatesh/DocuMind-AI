"""HTTP-level regression coverage for Phase 1 auth, tenant isolation, and uploads."""

from datetime import timedelta
import io
import secrets
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import create_access_token
from app.services.auth_service import AuthService


def _register_user(client: TestClient, label: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": f"{label}-{uuid4().hex}@example.com", "password": "SecureTestPassword123!"},
    )
    assert response.status_code == 201
    return response.json()["data"]["access_token"]


def _upload_text(client: TestClient, filename: str, text: str) -> str:
    response = client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, io.BytesIO(text.encode()), "text/plain")},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["document_id"]


def test_private_routes_reject_anonymous_http_requests(client: TestClient):
    """Every private router family rejects missing credentials with 401."""
    routes = [
        ("GET", "/api/v1/documents"),
        ("GET", "/api/v1/documents/nonexistent"),
        ("GET", "/api/v1/documents/nonexistent/file"),
        ("GET", "/api/v1/documents/nonexistent/versions"),
        ("POST", "/api/v1/documents/nonexistent/retry"),
        ("POST", "/api/v1/chat/query", {"query": "hello"}),
        ("POST", "/api/v1/search", {"query": "hello"}),
        ("GET", "/api/v1/conversations"),
        ("GET", "/api/v1/conversations/unknown"),
        ("GET", "/api/v1/conversations/unknown/messages"),
        ("DELETE", "/api/v1/conversations/unknown"),
    ]
    for method, path, *body in routes:
        response = client.request(
            method,
            path,
            json=body[0] if body else None,
            headers={"Authorization": ""},
        )
        assert response.status_code == 401, (method, path, response.text)


def test_invalid_and_expired_jwt_tokens_are_rejected(client: TestClient):
    invalid = client.get("/api/v1/documents", headers={"Authorization": "Bearer invalid.token.value"})
    assert invalid.status_code == 401

    expired = create_access_token(
        {"sub": "usr_expired", "email": "expired@example.com"},
        expires_delta=timedelta(seconds=-10),
    )
    response = client.get("/api/v1/documents", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401

    unknown_account = create_access_token({"sub": "usr_missing", "user_id": "usr_missing", "email": "missing@example.test"})
    response = client.get("/api/v1/documents", headers={"Authorization": f"Bearer {unknown_account}"})
    assert response.status_code == 401


def test_document_operations_and_search_are_isolated_between_users(client: TestClient):
    alice_token = client.headers["Authorization"].removeprefix("Bearer ")
    alice_document_id = _upload_text(
        client,
        "alice-confidential.txt",
        "Unique tenant secret: Project Orion has a launch budget of 47 million credits.",
    )

    bob = TestClient(client.app)
    bob_token = _register_user(bob, "bob")
    bob.headers["Authorization"] = f"Bearer {bob_token}"
    bob_document_id = _upload_text(bob, "bob.txt", "Bob's own document describes unrelated policies.")

    listing = bob.get("/api/v1/documents")
    assert listing.status_code == 200
    assert alice_document_id not in {item["document_id"] for item in listing.json()["data"]["items"]}
    assert bob.get(f"/api/v1/documents/{alice_document_id}").status_code == 403
    assert bob.get(f"/api/v1/documents/{alice_document_id}/file").status_code == 403
    assert bob.get(f"/api/v1/documents/{alice_document_id}/versions").status_code == 403
    assert bob.post(f"/api/v1/documents/{alice_document_id}/retry").status_code == 403
    assert bob.post(f"/api/v1/documents/{alice_document_id}/summarize").status_code == 403
    assert bob.post("/api/v1/documents/compare", json={"document_ids": [alice_document_id, bob_document_id]}).status_code == 403
    assert bob.delete(f"/api/v1/documents/{alice_document_id}").status_code == 403
    assert bob.post("/api/v1/search", json={"query": "Project Orion", "document_id": alice_document_id}).status_code == 403
    assert bob.post(
        "/api/v1/chat/query",
        json={"query": "What is Project Orion's launch budget?", "document_id": alice_document_id},
    ).status_code == 403

    # Unfiltered tenant search and RAG citations must not surface Alice's data.
    search = bob.post("/api/v1/search", json={"query": "Project Orion launch budget", "top_k": 10})
    assert search.status_code == 200
    assert alice_document_id not in {item["document_id"] for item in search.json()["data"]["results"]}
    answer = bob.post("/api/v1/chat/query", json={"query": "What is Project Orion's launch budget?"})
    assert answer.status_code == 200
    assert alice_document_id not in {item["document_id"] for item in answer.json()["data"]["sources"]}

    # Owner retains access; Bob's attempted deletion did not mutate the document.
    client.headers["Authorization"] = f"Bearer {alice_token}"
    assert client.get(f"/api/v1/documents/{alice_document_id}").status_code == 200


def test_document_hash_duplicate_and_filename_version_history(client: TestClient):
    original = b"Release date: 2026-04-01. Budget: 500."
    first = client.post("/api/v1/documents/upload", files={"file": ("release.txt", original, "text/plain")})
    assert first.status_code == 201, first.text
    first_id = first.json()["data"]["document_id"]
    duplicate = client.post("/api/v1/documents/upload", files={"file": ("copy.txt", original, "text/plain")})
    assert duplicate.status_code == 409

    revised = client.post("/api/v1/documents/upload", files={
        "file": ("release.txt", b"Release date: 2026-05-01. Budget: 650.", "text/plain")
    })
    assert revised.status_code == 201, revised.text
    version_id = revised.json()["data"]["document_id"]
    assert revised.json()["data"]["version_number"] == 2
    history = client.get(f"/api/v1/documents/{version_id}/versions")
    assert history.status_code == 200
    assert [item["version_number"] for item in history.json()["data"]["items"]] == [1, 2]
    assert first_id in {item["document_id"] for item in history.json()["data"]["items"]}


def test_conversation_history_chat_and_deletion_are_owner_scoped(client: TestClient):
    created = client.post("/api/v1/conversations", json={"title": "Alice private thread"})
    assert created.status_code == 201
    conversation_id = created.json()["data"]["conversation_id"]

    bob = TestClient(client.app)
    bob.headers["Authorization"] = f"Bearer {_register_user(bob, 'bob-conv')}"
    assert bob.get(f"/api/v1/conversations/{conversation_id}").status_code == 403
    assert bob.get(f"/api/v1/conversations/{conversation_id}/messages").status_code == 403
    assert bob.delete(f"/api/v1/conversations/{conversation_id}").status_code == 403
    assert bob.post(
        "/api/v1/chat/query",
        json={"query": "Continue this private discussion", "conversation_id": conversation_id},
    ).status_code == 403

    owned_list = client.get("/api/v1/conversations")
    assert conversation_id in {item["conversation_id"] for item in owned_list.json()["data"]["items"]}
    owned_thread = client.get(f"/api/v1/conversations/{conversation_id}")
    assert owned_thread.json()["data"]["message_count"] == 0


def test_oversized_upload_is_rejected_before_ingestion(client: TestClient, monkeypatch):
    import app.api.v1.documents as documents_api

    monkeypatch.setattr(documents_api, "get_settings", lambda: SimpleNamespace(max_upload_size_bytes=16))
    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("too-large.txt", io.BytesIO(b"x" * 17), "text/plain")},
    )
    assert response.status_code == 413


@pytest.mark.asyncio
async def test_demo_account_is_not_seeded_in_production():
    config = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        CORS_ORIGINS=[],
        JWT_SECRET_KEY=secrets.token_urlsafe(48),
        LLM_PROVIDER="openai",
        LLM_API_KEY="test-only-config-value",
        DEMO_ACCOUNT_ENABLED=False,
    )
    service = AuthService(settings=config)
    assert await service.get_user_by_email("demo@documind.ai") is None

