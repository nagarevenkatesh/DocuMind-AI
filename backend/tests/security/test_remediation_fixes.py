"""Test suite verifying all remediation fixes: document persistence, cache isolation, authorization, and JWT security."""

import pytest
from pydantic import ValidationError

from app.cache.cache_keys import generate_rag_cache_key
from app.conversation.models import MessageRole
from app.conversation.service import ConversationService
from app.conversation.store import InMemoryConversationStore
from app.core.config import Settings
from app.core.exceptions import ForbiddenException, ResourceNotFoundException
from app.ingestion.models import DocumentChunk, IngestedDocument
from app.services.document_service import DocumentService


class TestDocumentPersistenceHydration:
    """Verify document hydration from metadata store upon server startup."""

    def test_document_hydration_reconstructs_documents(self):
        doc_service = DocumentService()
        doc_id = "doc-test-hydration-123"

        # Simulate metadata records as persisted in metadata.json
        metadata_records = {
            0: {
                "chunk_id": "chunk-1",
                "document_id": doc_id,
                "original_filename": "security_policy.pdf",
                "source_type": "pdf",
                "page_number": 1,
                "chunk_index": 0,
                "char_start": 0,
                "char_end": 120,
                "content": "All employees must use Multi-Factor Authentication (MFA) to access internal networks.",
                "metadata": {"sanitized_filename": "security_policy.pdf", "user_id": "usr_alice"},
                "user_id": "usr_alice",
            },
            1: {
                "chunk_id": "chunk-2",
                "document_id": doc_id,
                "original_filename": "security_policy.pdf",
                "source_type": "pdf",
                "page_number": 2,
                "chunk_index": 1,
                "char_start": 121,
                "char_end": 240,
                "content": "Password rotation is enforced every 90 days. Minimum length is 12 characters.",
                "metadata": {"sanitized_filename": "security_policy.pdf", "user_id": "usr_alice"},
                "user_id": "usr_alice",
            },
        }

        # Initially store is empty (simulating cold server restart)
        assert len(doc_service.list_documents()) == 0

        # Perform hydration
        hydrated_count = doc_service.hydrate_from_metadata(metadata_records)
        assert hydrated_count == 1

        # Verify document is restored
        restored_doc = doc_service.get_document(doc_id)
        assert restored_doc.document_id == doc_id
        assert restored_doc.original_filename == "security_policy.pdf"
        assert restored_doc.file_type == "pdf"
        assert restored_doc.user_id == "usr_alice"
        assert restored_doc.chunk_count == 2
        assert len(restored_doc.chunks) == 2
        assert "Multi-Factor Authentication" in restored_doc.extracted_text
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
    async def test_document_deletion_forbidden_for_other_user(self):
        doc_service = DocumentService()
        doc = await doc_service.ingest_document(
            filename="confidential.txt",
            file_bytes=b"Confidential financial records for corporate audit.",
            user_id="usr_alice",
        )

        # Bob attempts to delete Alice's document -> must be rejected
        with pytest.raises(ForbiddenException):
            doc_service.delete_document(doc.document_id, requesting_user_id="usr_bob")

        # Alice deletes her own document -> succeeds
        assert doc_service.delete_document(doc.document_id, requesting_user_id="usr_alice") is True

    @pytest.mark.asyncio
    async def test_unowned_document_allows_demo_deletion(self):
        doc_service = DocumentService()
        doc = await doc_service.ingest_document(
            filename="demo.txt",
            file_bytes=b"Demo document content without specific user ownership.",
            user_id=None,
        )

        # Unowned/demo document allows deletion by anyone
        assert doc_service.delete_document(doc.document_id, requesting_user_id="usr_bob") is True


class TestConversationOwnershipAuthorization:
    """Verify conversation access and deletion authorization."""

    def test_conversation_access_forbidden_for_other_user(self):
        store = InMemoryConversationStore()
        conv_service = ConversationService(store=store)

        # Alice creates conversation
        conv_alice = conv_service.create_conversation(title="Alice Project Chat", user_id="usr_alice")
        conv_id = conv_alice.conversation_id

        # Bob attempts to access Alice's conversation -> Forbidden
        with pytest.raises(ForbiddenException):
            conv_service.get_conversation(conv_id, requesting_user_id="usr_bob")

        # Bob attempts to retrieve messages -> Forbidden
        with pytest.raises(ForbiddenException):
            conv_service.get_messages(conv_id, requesting_user_id="usr_bob")

        # Bob attempts to delete conversation -> Forbidden
        with pytest.raises(ForbiddenException):
            conv_service.delete_conversation(conv_id, requesting_user_id="usr_bob")

        # Alice accesses and deletes her own conversation -> Succeeded
        assert conv_service.get_conversation(conv_id, requesting_user_id="usr_alice").conversation_id == conv_id
        assert conv_service.delete_conversation(conv_id, requesting_user_id="usr_alice") is True

    def test_list_conversations_filtered_by_user(self):
        store = InMemoryConversationStore()
        conv_service = ConversationService(store=store)

        conv_service.create_conversation(title="Alice Chat 1", user_id="usr_alice")
        conv_service.create_conversation(title="Alice Chat 2", user_id="usr_alice")
        conv_service.create_conversation(title="Bob Chat 1", user_id="usr_bob")
        conv_service.create_conversation(title="Shared Demo Chat", user_id=None)

        alice_convs = conv_service.list_conversations(user_id="usr_alice")
        alice_titles = {c.title for c in alice_convs}
        assert "Alice Chat 1" in alice_titles
        assert "Alice Chat 2" in alice_titles
        assert "Shared Demo Chat" in alice_titles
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
        cfg = Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="a-very-strong-production-cryptographic-secret-key-2026",
        )
        assert cfg.is_production is True
        assert cfg.JWT_SECRET_KEY == "a-very-strong-production-cryptographic-secret-key-2026"

    def test_development_allows_default_secret(self):
        cfg = Settings(
            ENVIRONMENT="development",
        )
        assert cfg.is_development is True
