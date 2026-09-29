"""Unit tests for cache key generation and hashing security."""

import pytest
from app.cache.cache_keys import (
    generate_rag_cache_key,
    get_rag_global_pattern,
    get_rag_user_pattern,
)


def test_cache_key_deterministic():
    """Verify that identical queries produce identical cache keys."""
    key1 = generate_rag_cache_key("What is the security policy?", document_id="doc-1", top_k=5, user_id="u123")
    key2 = generate_rag_cache_key("What is the security policy?", document_id="doc-1", top_k=5, user_id="u123")
    assert key1 == key2
    assert key1.startswith("rag:u123:")


def test_cache_key_normalization():
    """Verify that whitespace variations and letter case normalize to identical keys."""
    key1 = generate_rag_cache_key("  What IS the   Security Policy?  ", document_id="doc-1", top_k=5)
    key2 = generate_rag_cache_key("what is the security policy?", document_id="doc-1", top_k=5)
    assert key1 == key2


def test_cache_key_user_isolation():
    """Verify that queries from different users produce strictly distinct keys (preventing cross-user leakage)."""
    key_user_a = generate_rag_cache_key("What is the password policy?", user_id="user_a")
    key_user_b = generate_rag_cache_key("What is the password policy?", user_id="user_b")
    assert key_user_a != key_user_b
    assert "user_a" in key_user_a
    assert "user_b" in key_user_b


def test_cache_key_document_scoping():
    """Verify that identical queries with different document scopes produce distinct keys."""
    key_global = generate_rag_cache_key("What are the working hours?", document_id=None)
    key_doc1 = generate_rag_cache_key("What are the working hours?", document_id="doc-hr-1")
    key_doc2 = generate_rag_cache_key("What are the working hours?", document_id="doc-hr-2")

    assert key_global != key_doc1
    assert key_doc1 != key_doc2


def test_cache_key_patterns():
    """Verify invalidation pattern helper outputs."""
    assert get_rag_user_pattern("user-42") == "rag:user-42:*"
    assert get_rag_user_pattern(None) == "rag:*:*"
    assert get_rag_global_pattern() == "rag:*"
