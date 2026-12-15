"""Cache key generation and hashing utilities for secure, collision-free key naming."""

import hashlib
from typing import Optional


def generate_rag_cache_key(
    query: str,
    document_id: Optional[str] = None,
    top_k: Optional[int] = None,
    user_id: Optional[str] = None,
    llm_profile: Optional[str] = None,
    corpus_version: Optional[str] = None,
) -> str:
    """
    Generate a deterministic, secure Redis cache key for RAG queries.

    Key Format:
        rag:{user_id}:{document_scope_hash}:{query_hash}

    Args:
        query: User input query string.
        document_id: Optional UUID filter restricting retrieval to a specific document.
        top_k: Number of retrieved chunks requested.
        user_id: Optional authenticated user UUID (defaults to 'global' for unauthenticated/shared scope).

    Returns:
        Hashed, collision-resistant Redis key string.
    """
    # 1. Normalize query (lowercase, whitespace collapsed)
    normalized_query = " ".join(query.strip().lower().split())
    query_hash = hashlib.sha256(normalized_query.encode("utf-8")).hexdigest()[:16]

    # 2. Compute scope hash covering document filter and top_k
    scope_str = f"doc:{document_id or 'all'}|k:{top_k or 5}|llm:{llm_profile or 'default'}|corpus:{corpus_version or 'unknown'}"
    scope_hash = hashlib.sha256(scope_str.encode("utf-8")).hexdigest()[:16]

    # 3. User isolation partition
    user_scope = user_id or "global"

    return f"rag:{user_scope}:{scope_hash}:{query_hash}"


def get_rag_user_pattern(user_id: Optional[str] = None) -> str:
    """Return key pattern for invalidating all queries of a specific user."""
    user_scope = user_id or "*"
    return f"rag:{user_scope}:*"


def get_rag_global_pattern() -> str:
    """Return key pattern for invalidating all cached RAG responses."""
    return "rag:*"
