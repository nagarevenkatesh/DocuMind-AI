"""Unit tests for SemanticRetriever component."""

from app.retrieval.semantic_retriever import SemanticRetriever
from app.schemas.search import SearchResultItem


class FakeVectorStoreManager:
    """Fake vector store manager for semantic retriever testing."""

    def __init__(self, items=None):
        self.items = items or []
        self.last_query = None
        self.last_top_k = None
        self.last_doc_id = None

    def search(self, query: str, user_id: str, top_k: int = 5, document_id: str = None):
        self.last_query = query
        self.last_top_k = top_k
        self.last_doc_id = document_id
        return self.items


def test_semantic_retriever_converts_search_results():
    sample_item = SearchResultItem(
        chunk_id="chunk-sem-1",
        document_id="doc-1",
        original_filename="manual.pdf",
        page_number=3,
        chunk_index=0,
        content="Dense embedding semantic search test content.",
        score=0.884,
        source_type="pdf",
    )
    fake_mgr = FakeVectorStoreManager(items=[sample_item])
    retriever = SemanticRetriever(store_manager=fake_mgr)

    candidates = retriever.retrieve(query="semantic query", user_id="user-test", top_k=4, document_id="doc-1")

    assert len(candidates) == 1
    cand = candidates[0]
    assert cand.chunk_id == "chunk-sem-1"
    assert cand.semantic_score == 0.884
    assert cand.score == 0.884
    assert cand.retrieval_methods == ["semantic"]
    assert fake_mgr.last_query == "semantic query"
    assert fake_mgr.last_top_k == 4
    assert fake_mgr.last_doc_id == "doc-1"


def test_semantic_retriever_empty():
    fake_mgr = FakeVectorStoreManager(items=[])
    retriever = SemanticRetriever(store_manager=fake_mgr)

    candidates = retriever.retrieve(query="nonexistent", user_id="user-test")
    assert candidates == []
