"""Unit tests for MetadataStore mapping."""

from pathlib import Path
from app.vectorstore.metadata_store import MetadataStore


def test_metadata_store_add_and_get():
    """Verify storing and retrieving metadata records by integer ID."""
    store = MetadataStore()
    record = {
        "chunk_id": "c1",
        "document_id": "d1",
        "content": "Sample chunk content",
        "page_number": 1,
    }
    store.add_record(0, record)
    assert store.total_records == 1

    retrieved = store.get_record(0)
    assert retrieved is not None
    assert retrieved["chunk_id"] == "c1"
    assert retrieved["document_id"] == "d1"


def test_metadata_store_delete_by_document_id():
    """Verify deleting records for a specific document UUID re-indexes remaining."""
    store = MetadataStore()
    store.add_record(0, {"chunk_id": "c1", "document_id": "doc-A"})
    store.add_record(1, {"chunk_id": "c2", "document_id": "doc-B"})
    store.add_record(2, {"chunk_id": "c3", "document_id": "doc-A"})
    assert store.total_records == 3

    # Delete doc-A
    remaining = store.delete_by_document_id("doc-A")
    assert len(remaining) == 1
    assert store.total_records == 1
    assert store.get_record(0)["document_id"] == "doc-B"


def test_metadata_store_save_and_load(tmp_path: Path):
    """Verify JSON serialization and deserialization of metadata."""
    store = MetadataStore()
    store.add_record(0, {"chunk_id": "c1", "document_id": "d1", "page": 1})
    store.add_record(1, {"chunk_id": "c2", "document_id": "d1", "page": 2})

    meta_file = str(tmp_path / "metadata.json")
    store.save(meta_file)

    new_store = MetadataStore()
    loaded = new_store.load(meta_file)
    assert loaded is True
    assert new_store.total_records == 2
    assert new_store.get_record(1)["chunk_id"] == "c2"
