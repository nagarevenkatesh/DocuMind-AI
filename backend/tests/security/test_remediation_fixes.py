"""Test suite verifying all remediation fixes: document persistence, cache isolation, authorization, and JWT security."""

import pytest
import secrets
from pydantic import ValidationError
from httpx import AsyncClient

from app.cache.cache_keys import generate_rag_cache_key
from app.conversation.service import ConversationService
from app.conversation.store import conversation_store
from app.core.config import Settings
from app.core.exceptions import ForbiddenException, ResourceNotFoundException
from app.services.document_service import DocumentService


class TestDocumentPersistenceHydration:
    """Verify document hydration from metadata store upon server startup."""

    @pytest.mark.asyncio
    async def test_postgres_document_rows_rebuild_document_and_index(self, async_client: AsyncClient):
        doc_service = DocumentService()
        upload = await async_client.post("/api/v1/documents/upload", files={"file": ("security_policy.txt", b"All employees must use MFA. Password rotation is every 90 days.", "text/plain")})
        assert upload.status_code == 201, upload.text
        doc_id = upload.json()["data"]["document_id"]
        await doc_service.rebuild_index()
        restored_doc = await doc_service.get_document(doc_id, user_id=(await async_client.get("/api/v1/auth/me")).json()["data"]["user_id"])
        assert restored_doc.document_id == doc_id
        assert restored_doc.original_filename == "security_policy.txt"
        assert restored_doc.file_type == "txt"
        assert restored_doc.chunk_count == len(restored_doc.chunks) >= 1
        assert "MFA" in restored_doc.extracted_text
        assert "Password rotation" in restored_doc.extracted_text


class TestCacheUserIsolation:
    """Verify that Redis cache keys are isolated by user identity."""

    def test_cache_keys_are_distinct_for_different_users(self):
        query = "What is the security policy?"
        doc_id = "doc-123"
        top_k = 5

        key_alice = generate_rag_cache_key(query=query, document_id=doc_id, top_k=top_k, user_id="usr_alice")
        key_bob = generate_rag_cache_key(query=query, document_id=doc_id, top_k=top_k, user_id="usr_bob")
        key_anon = generate_rag_cache_key(query=query, document_id=doc_id, top_k=top_k, user_id="anonymous")

        # Keys must start with specific user scopes
        assert key_alice.startswith("rag:usr_alice:")
        assert key_bob.startswith("rag:usr_bob:")
        assert key_anon.startswith("rag:anonymous:")

        # Keys must be mutually distinct
        assert key_alice != key_bob
        assert key_alice != key_anon
        assert key_bob != key_anon


class TestDocumentOwnershipAuthorization:
    """Verify document deletion ownership checks."""

    @pytest.mark.asyncio
    async def test_document_deletion_forbidden_for_other_user(self, async_client: AsyncClient):
        doc_service = DocumentService()
        doc_resp = await async_client.post("/api/v1/documents/upload", files={"file": ("confidential.txt", b"Confidential financial records for corporate audit.", "text/plain")})
        assert doc_resp.status_code == 201, doc_resp.text
        doc_id = doc_resp.json()["data"]["document_id"]
        alice_id = (await async_client.get("/api/v1/auth/me")).json()["data"]["user_id"]
        bob_resp = await async_client.post("/api/v1/auth/register", json={"email": "bob-owner-test@example.com", "password": "SecureTestPassword123!"})
        bob_id = bob_resp.json()["data"]["user"]["user_id"]

        # Bob attempts to delete Alice's document -> must be rejected
        with pytest.raises(ForbiddenException):
            await doc_service.delete_document(doc_id, user_id=bob_id)

        # Alice deletes her own document -> succeeds
        assert await doc_service.delete_document(doc_id, user_id=alice_id) is True

    @pytest.mark.asyncio
    async def test_unowned_document_cannot_be_created_or_deleted(self):
        doc_service = DocumentService()
        with pytest.raises(ForbiddenException):
            await doc_service.ingest_document(
                filename="demo.txt",
                file_bytes=b"Document content without a verified owner.",
                user_id="",
            )


class TestConversationOwnershipAuthorization:
    """Verify conversation access and deletion authorization."""

    @pytest.mark.asyncio
    async def test_conversation_access_forbidden_for_other_user(self, async_client: AsyncClient):
        conv_service = ConversationService()
        alice_id = (await async_client.get("/api/v1/auth/me")).json()["data"]["user_id"]
        bob_resp = await async_client.post("/api/v1/auth/register", json={"email": "bob-conversation-test@example.com", "password": "SecureTestPassword123!"})
        bob_id = bob_resp.json()["data"]["user"]["user_id"]
        conv_alice = await conv_service.create_conversation(title="Alice Project Chat", user_id=alice_id)
        conv_id = conv_alice.conversation_id

        # Bob attempts to access Alice's conversation -> Forbidden
        with pytest.raises(ForbiddenException):
            await conv_service.get_conversation(conv_id, user_id=bob_id)

        # Bob attempts to retrieve messages -> Forbidden
        with pytest.raises(ForbiddenException):
            await conv_service.get_messages(conv_id, user_id=bob_id)

        # Bob attempts to delete conversation -> Forbidden
        with pytest.raises(ForbiddenException):
            await conv_service.delete_conversation(conv_id, user_id=bob_id)

        # Alice accesses and deletes her own conversation -> Succeeded
        assert (await conv_service.get_conversation(conv_id, user_id=alice_id)).conversation_id == conv_id
        assert await conv_service.delete_conversation(conv_id, user_id=alice_id) is True

    @pytest.mark.asyncio
    async def test_list_conversations_filtered_by_user(self, async_client: AsyncClient):
        conv_service = ConversationService()
        alice_id = (await async_client.get("/api/v1/auth/me")).json()["data"]["user_id"]
        bob_resp = await async_client.post("/api/v1/auth/register", json={"email": "bob-list-test@example.com", "password": "SecureTestPassword123!"})
        bob_id = bob_resp.json()["data"]["user"]["user_id"]

        await conv_service.create_conversation(title="Alice Chat 1", user_id=alice_id)
        await conv_service.create_conversation(title="Alice Chat 2", user_id=alice_id)
        await conv_service.create_conversation(title="Bob Chat 1", user_id=bob_id)

        alice_convs = await conv_service.list_conversations(user_id=alice_id)
        alice_titles = {c.title for c in alice_convs}
        assert "Alice Chat 1" in alice_titles
        assert "Alice Chat 2" in alice_titles
        assert "Bob Chat 1" not in alice_titles


class TestProductionJWTValidation:
    """Verify production JWT secret enforcement."""

    def test_production_rejects_insecure_default_secret(self):
        with pytest.raises(ValidationError):
            Settings(
                ENVIRONMENT="production",
                JWT_SECRET_KEY="documind-jwt-secret-key-change-in-production-2026",
            )

    def test_production_rejects_short_secret(self):
        with pytest.raises(ValidationError):
            Settings(
                ENVIRONMENT="production",
                JWT_SECRET_KEY="short-secret-key",
            )

    def test_production_accepts_strong_secret(self):
        strong_secret = secrets.token_urlsafe(48)
        cfg = Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            CORS_ORIGINS=[],
            JWT_SECRET_KEY=strong_secret,
            LLM_PROVIDER="openai",
            LLM_API_KEY="test-only-config-value",
        )
        assert cfg.is_production is True
        assert cfg.JWT_SECRET_KEY == strong_secret

    def test_production_rejects_predictable_long_secret(self):
        with pytest.raises(ValidationError):
            Settings(
                ENVIRONMENT="production",
                JWT_SECRET_KEY="this-is-a-predictable-production-secret-with-enough-length-1234",
            )

    def test_development_allows_default_secret(self):
        cfg = Settings(
            ENVIRONMENT="development",
        )
        assert cfg.is_development is True
