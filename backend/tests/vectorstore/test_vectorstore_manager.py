"""Integration tests for VectorStoreManager (indexing, semantic search, deletion, reload)."""

from datetime import datetime, timezone
from pathlib import Path
import pytest

from app.embeddings.service import EmbeddingService
from app.ingestion.models import DocumentChunk, IngestedDocument
from app.vectorstore.manager import VectorStoreManager


@pytest.fixture
def temp_manager(tmp_path: Path):
    """Create isolated VectorStoreManager writing to a temporary test directory."""
    embedder = EmbeddingService()
    manager = VectorStoreManager(embedder=embedder, index_dir=str(tmp_path / "faiss_test"))
    manager.initialize()
    return manager


def make_sample_ingested_doc(doc_id: str, filename: str, texts: list[str]) -> IngestedDocument:
    """Helper to create an IngestedDocument fixture."""
    chunks = []
    for idx, text in enumerate(texts):
        chunks.append(
            DocumentChunk(
                chunk_id=f"chunk-{doc_id}-{idx}",
                document_id=doc_id,
                chunk_index=idx,
                content=text,
                char_start=idx * 100,
                char_end=(idx + 1) * 100,
                token_count=len(text.split()),
                metadata={"page_number": idx + 1, "filename": filename, "user_id": "user-test"},
                user_id="user-test",
            )
        )

    return IngestedDocument(
        document_id=doc_id,
        original_filename=filename,
        sanitized_filename=filename,
        file_type="txt",
        file_size_bytes=sum(len(t) for t in texts),
        source_type="txt",
        upload_timestamp=datetime.now(timezone.utc),
        extracted_text="\n\n".join(texts),
        chunk_count=len(chunks),
        chunks=chunks,
        metadata={"user_id": "user-test"},
        user_id="user-test",
    )


def test_index_and_semantic_search(temp_manager: VectorStoreManager):
    """Verify document chunks are embedded, indexed into FAISS, and retrievable via semantic query."""
    doc = make_sample_ingested_doc(
        doc_id="doc-finance-1",
        filename="financial_report.txt",
        texts=[
            "The company achieved record revenue growth of 25% in the third quarter of 2025.",
            "Capital expenditures for cloud computing infrastructure amounted to $4.5 million.",
            "Employee retention rates remained stable at 94% across all engineering departments.",
        ],
    )

    indexed_count = temp_manager.index_document(doc)
    assert indexed_count == 3
    assert temp_manager.total_vectors == 3

    # Semantic search for revenue query
    results = temp_manager.search(user_id="user-test", query="How much did revenue grow in Q3?", top_k=2)
    assert len(results) == 2
    top_hit = results[0]
    assert "record revenue growth" in top_hit.content
    assert top_hit.document_id == "doc-finance-1"
    assert top_hit.score > 0.4  # High positive cosine similarity

    # Semantic search for cloud budget query
    results_cloud = temp_manager.search(user_id="user-test", query="infrastructure and cloud expenditure", top_k=1)
    assert len(results_cloud) == 1
    assert "$4.5 million" in results_cloud[0].content


def test_search_document_filter(temp_manager: VectorStoreManager):
    """Verify document_id parameter filters results to the targeted document."""
    doc1 = make_sample_ingested_doc("doc-1", "doc1.txt", ["Software architecture patterns and microservices."])
    doc2 = make_sample_ingested_doc("doc-2", "doc2.txt", ["Software development lifecycle and agile methodologies."])

    temp_manager.index_document(doc1)
    temp_manager.index_document(doc2)
    assert temp_manager.total_vectors == 2

    # Search filtered to doc-1
    results = temp_manager.search(user_id="user-test", query="software engineering", top_k=5, document_id="doc-1")
    assert len(results) == 1
    assert results[0].document_id == "doc-1"


def test_delete_document_purges_vectors_and_metadata(temp_manager: VectorStoreManager):
    """Verify document deletion removes vectors and metadata correctly."""
    doc1 = make_sample_ingested_doc("doc-1", "doc1.txt", ["Database indexing with B-Trees."])
    doc2 = make_sample_ingested_doc("doc-2", "doc2.txt", ["Operating system process scheduling algorithms."])

    temp_manager.index_document(doc1)
    temp_manager.index_document(doc2)
    assert temp_manager.total_vectors == 2

    # Delete doc-1
    remaining = temp_manager.delete_document("doc-1")
    assert remaining == 1
    assert temp_manager.total_vectors == 1

    # Search for doc-1 content should not return it
    results = temp_manager.search(user_id="user-test", query="database indexing", top_k=5)
    assert len(results) == 1
    assert results[0].document_id == "doc-2"


def test_persistence_across_restart(tmp_path: Path):
    """Verify index and metadata persist to disk and reload accurately."""
    embedder = EmbeddingService()
    index_dir = str(tmp_path / "persistent_faiss")

    # Session 1: Create and index
    manager1 = VectorStoreManager(embedder=embedder, index_dir=index_dir)
    manager1.initialize()
    doc = make_sample_ingested_doc("doc-persist", "persist.txt", ["Deep learning transformers for NLP."])
    manager1.index_document(doc)
    assert manager1.total_vectors == 1

    # Session 2: Fresh manager on same directory
    manager2 = VectorStoreManager(embedder=embedder, index_dir=index_dir)
    manager2.initialize()
    assert manager2.total_vectors == 1

    results = manager2.search("transformers in NLP", user_id="user-test", top_k=1)
    assert len(results) == 1
    assert "Deep learning transformers" in results[0].content
