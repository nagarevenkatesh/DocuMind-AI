"""Metadata mapping store linking FAISS integer vector IDs to rich chunk provenance."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.logging import get_logger

logger = get_logger("vectorstore.metadata")


class MetadataStore:
    """Stores chunk provenance and text content mapped to integer FAISS index positions."""

    def __init__(self):
        # Maps integer FAISS vector ID -> Chunk record dictionary
        self._records: Dict[int, Dict[str, Any]] = {}

    @property
    def total_records(self) -> int:
        """Total metadata records stored."""
        return len(self._records)

    def add_record(self, faiss_id: int, record: Dict[str, Any]) -> None:
        """Associate a chunk record with an integer FAISS ID."""
        self._records[int(faiss_id)] = record

    def get_record(self, faiss_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve chunk metadata associated with a FAISS integer ID."""
        return self._records.get(int(faiss_id))

    def get_all_records(self) -> Dict[int, Dict[str, Any]]:
        """Return full mapping dictionary."""
        return self._records

    def delete_by_document_id(self, document_id: str) -> List[Dict[str, Any]]:
        """Remove all records belonging to a given document UUID and return remaining records.

        Args:
            document_id: UUID of document to remove.

        Returns:
            List of remaining chunk dictionaries for index rebuilding.
        """
        remaining: List[Dict[str, Any]] = []
        removed_count = 0

        for faiss_id, record in list(self._records.items()):
            if record.get("document_id") == document_id:
                removed_count += 1
            else:
                remaining.append(record)

        # Clear and re-populate records with new contiguous indices
        self._records = {idx: rec for idx, rec in enumerate(remaining)}

        logger.info(
            f"Removed {removed_count} chunk records for document '{document_id}' from metadata store. "
            f"Remaining records: {len(self._records)}"
        )
        return remaining

    def save(self, filepath: str) -> None:
        """Persist metadata dictionary to a formatted JSON file.

        Args:
            filepath: Destination path (e.g. 'data/faiss/metadata.json').
        """
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)

        # Convert int keys to string for standard JSON serialization
        serializable_data = {str(k): v for k, v in self._records.items()}

        with open(path, "w", encoding="utf-8") as f:
            json.dump(serializable_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Persisted {len(self._records)} metadata records to '{path}'.")

    def load(self, filepath: str) -> bool:
        """Load metadata mapping from JSON file.

        Args:
            filepath: Path to metadata.json file.

        Returns:
            True if loaded successfully, False if file does not exist.
        """
        path = Path(filepath)
        if not path.exists():
            logger.info(f"No existing metadata file found at '{path}'. Starting with empty metadata store.")
            return False

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            self._records = {int(k): v for k, v in data.items()}
            logger.info(f"Loaded {len(self._records)} metadata records from '{path}'.")
            return True
        except Exception as e:
            logger.error(f"Failed to load metadata file from '{path}': {e}. Resetting metadata store.")
            self._records.clear()
            return False

    def clear(self) -> None:
        """Clear all in-memory metadata records."""
        self._records.clear()
