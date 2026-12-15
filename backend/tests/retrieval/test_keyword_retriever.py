"""Unit tests for KeywordRetriever (BM25) component."""

from app.retrieval.keyword_retriever import KeywordRetriever


def test_keyword_retriever_exact_match_and_ranking():
    records = [
        {
            "chunk_id": "c1",
            "document_id": "d1",
            "original_filename": "policy_hr.txt",
            "page_number": None,
            "chunk_index": 0,
            "content": "Reference document for security protocol POL-SEC-998.",
            "source_type": "txt",
            "user_id": "user-test",
            "metadata": {"user_id": "user-test"},
        },
        {
            "chunk_id": "c2",
            "document_id": "d2",
            "original_filename": "benefits.txt",
            "page_number": None,
            "chunk_index": 0,
            "content": "Health insurance and wellness reimbursement benefits.",
            "source_type": "txt",
            "user_id": "user-test",
            "metadata": {"user_id": "user-test"},
        },
        {
            "chunk_id": "c3",
            "document_id": "d1",
            "original_filename": "policy_hr.txt",
            "page_number": None,
            "chunk_index": 1,
            "content": "Additional details on security protocol POL-SEC-998 guidelines.",
            "source_type": "txt",
            "user_id": "user-test",
            "metadata": {"user_id": "user-test"},
        },
        {
            "chunk_id": "c4",
            "document_id": "d3",
            "original_filename": "other.txt",
            "page_number": None,
            "chunk_index": 0,
            "content": "Unrelated culinary recipes and dining guide.",
            "source_type": "txt",
            "user_id": "user-test",
            "metadata": {"user_id": "user-test"},
        },
    ]

    retriever = KeywordRetriever()
    retriever.build_index(records)

    # Search for exact technical code
    candidates = retriever.retrieve(query="POL-SEC-998", user_id="user-test", top_k=5)

    assert len(candidates) >= 1
    assert candidates[0].chunk_id in ["c1", "c3"]
    assert candidates[0].retrieval_methods == ["bm25"]
    assert candidates[0].bm25_score > 0.0


def test_keyword_retriever_document_filter():
    records = [
        {"chunk_id": "c1", "document_id": "doc-a", "content": "Machine learning algorithms and optimization.", "user_id": "user-test"},
        {"chunk_id": "c2", "document_id": "doc-b", "content": "Machine learning frameworks and models.", "user_id": "user-test"},
        {"chunk_id": "c3", "document_id": "doc-c", "content": "Culinary arts and traditional food preparation.", "user_id": "user-test"},
    ]
    retriever = KeywordRetriever()
    retriever.build_index(records)

    results = retriever.retrieve(query="machine learning", user_id="user-test", document_id="doc-a")
    assert len(results) == 1
    assert results[0].document_id == "doc-a"


def test_keyword_retriever_empty_query_and_corpus():
    retriever = KeywordRetriever()
    retriever.build_index([])

    assert retriever.retrieve(query="test", user_id="user-test") == []
    assert retriever.retrieve(query="   ", user_id="user-test") == []
