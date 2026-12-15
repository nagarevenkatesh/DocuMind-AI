"""End-to-end persistence tests; run only with a dedicated PostgreSQL test database."""

import io
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import create_application
from app.core.config import get_settings
from app.retrieval.hybrid_retriever import hybrid_retriever
from app.services.document_service import document_service
from app.vectorstore.manager import vector_store_manager


pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Requires dedicated PostgreSQL TEST_DATABASE_URL")


def test_alembic_upgrade_is_repeatable():
    """A migrated PostgreSQL database can be upgraded idempotently (existing-database path)."""
    result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                            cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_upload_and_conversation_survive_application_restart(monkeypatch):
    """Persist account, conversation/messages, document metadata/file/chunks, and rebuild retrieval."""
    def deterministic_embeddings(texts):
        return np.tile(np.eye(1, vector_store_manager.embedding_service.get_dimension(), 0, dtype=np.float32), (len(texts), 1))

    monkeypatch.setattr(vector_store_manager.embedding_service, "embed_texts", deterministic_embeddings)
    monkeypatch.setattr(vector_store_manager.embedding_service, "embed_text", lambda text: deterministic_embeddings([text])[0])
    monkeypatch.setattr(hybrid_retriever.reranker, "rerank", lambda query, candidates, top_k: candidates[:top_k])

    app = create_application()
    with TestClient(app) as first_run:
        registered = first_run.post("/api/v1/auth/register", json={
            "email": "restart-persistence@example.test", "password": "SecureTestPassword123!"})
        assert registered.status_code == 201, registered.text
        token = registered.json()["data"]["access_token"]
        first_run.headers["Authorization"] = f"Bearer {token}"
        conv = first_run.post("/api/v1/conversations", json={"title": "Durable thread"})
        assert conv.status_code == 201, conv.text
        conv_id = conv.json()["data"]["conversation_id"]
        user_profile = first_run.get("/api/v1/auth/me").json()["data"]

        uploaded = first_run.post("/api/v1/documents/upload", files={
            "file": ("restart.txt", io.BytesIO(b"The persisted policy sets the retention period to 27 days."), "text/plain")})
        assert uploaded.status_code == 201, uploaded.text
        doc_id = uploaded.json()["data"]["document_id"]

        answer = first_run.post("/api/v1/chat/query", json={
            "query": "What is the policy retention period?", "conversation_id": conv_id})
        assert answer.status_code == 200, answer.text
        assert len(answer.json()["data"]["sources"]) > 0
        stored = Path(get_settings().UPLOAD_STORAGE_DIR).resolve() / hashlib.sha256(user_profile["user_id"].encode()).hexdigest()[:24] / f"{doc_id}.txt"
        assert stored.is_file()
        # Verify through the owner-checked endpoint, which reads PostgreSQL rows.
        detail = first_run.get(f"/api/v1/documents/{doc_id}")
        assert detail.status_code == 200
        assert detail.json()["data"]["chunk_count"] > 0

    # A second lifespan disposes/recreates the DB engine and reconstructs FAISS/BM25 from PostgreSQL.
    with TestClient(app) as restarted:
        login = restarted.post("/api/v1/auth/login", json={
            "email": "restart-persistence@example.test", "password": "SecureTestPassword123!"})
        assert login.status_code == 200, login.text
        restarted.headers["Authorization"] = f"Bearer {login.json()['data']['access_token']}"
        history = restarted.get(f"/api/v1/conversations/{conv_id}")
        assert history.status_code == 200, history.text
        assert len(history.json()["data"]["messages"]) == 2
        listing = restarted.get("/api/v1/documents")
        assert doc_id in {row["document_id"] for row in listing.json()["data"]["items"]}
        search = restarted.post("/api/v1/search", json={"query": "retention period", "top_k": 5})
        assert search.status_code == 200, search.text
        assert doc_id in {row["document_id"] for row in search.json()["data"]["results"]}


@pytest.mark.asyncio
async def test_index_failure_recovers_and_delete_removes_search_entry(async_client, monkeypatch):
    """An index failure is durable and retryable; completed deletion removes derived hits."""
    def deterministic_embeddings(texts):
        dimension = vector_store_manager.embedding_service.get_dimension()
        return np.tile(np.eye(1, dimension, 0, dtype=np.float32), (len(texts), 1))

    monkeypatch.setattr(vector_store_manager.embedding_service, "embed_texts", deterministic_embeddings)
    monkeypatch.setattr(vector_store_manager.embedding_service, "embed_text", lambda text: deterministic_embeddings([text])[0])
    monkeypatch.setattr(hybrid_retriever.reranker, "rerank", lambda query, candidates, top_k: candidates[:top_k])

    def fail_index(_document):
        raise RuntimeError("simulated index failure")

    with monkeypatch.context() as scoped:
        scoped.setattr(vector_store_manager, "index_document", fail_index)
        failed = await async_client.post("/api/v1/documents/upload", files={
            "file": ("recover.txt", io.BytesIO(b"Recovery check codeword is 5817."), "text/plain")})
    assert failed.status_code == 503, failed.text
    rows = await document_service.list_documents((await async_client.get("/api/v1/auth/me")).json()["data"]["user_id"])
    assert len(rows) == 1
    document_id = rows[0].document_id

    await document_service.recover()
    detail = await async_client.get(f"/api/v1/documents/{document_id}")
    assert detail.status_code == 200
    result = await async_client.post("/api/v1/search", json={"query": "recovery codeword", "top_k": 5})
    assert document_id in {item["document_id"] for item in result.json()["data"]["results"]}

    deleted = await async_client.delete(f"/api/v1/documents/{document_id}")
    assert deleted.status_code == 200, deleted.text
    after_delete = await async_client.post("/api/v1/search", json={"query": "recovery codeword", "top_k": 5})
    assert document_id not in {item["document_id"] for item in after_delete.json()["data"]["results"]}

