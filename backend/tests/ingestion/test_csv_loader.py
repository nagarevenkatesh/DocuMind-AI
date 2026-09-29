"""Unit tests for CsvDocumentLoader."""

import pytest
from app.core.exceptions import EmptyDocumentException
from app.ingestion.csv_loader import CsvDocumentLoader


def test_csv_loader_converts_rows_to_descriptive_text():
    """Verify CSV rows are converted into clear key-value descriptive text passages."""
    csv_content = (
        "Name,Department,Role,Salary\n"
        "Alice,Engineering,Lead Architect,150000\n"
        "Bob,Design,UI Specialist,95000\n"
        "Charlie,Research,AI Engineer,140000\n"
    )
    file_bytes = csv_content.encode("utf-8")
    loader = CsvDocumentLoader()
    result = loader.load(file_bytes, "employees.csv")

    assert result.metadata["row_count"] == 3
    assert result.metadata["column_count"] == 4
    assert "Name: Alice | Department: Engineering | Role: Lead Architect | Salary: 150000" in result.full_text
    assert "Name: Bob | Department: Design | Role: UI Specialist | Salary: 95000" in result.full_text
    assert len(result.pages) == 3


def test_csv_loader_handles_semicolon_delimiter():
    """Verify semicolon-delimited CSV is parsed accurately."""
    csv_content = (
        "Metric;Value;Status\n"
        "Latency;25ms;Optimal\n"
        "Accuracy;98.5%;Passed\n"
    )
    file_bytes = csv_content.encode("utf-8")
    loader = CsvDocumentLoader()
    result = loader.load(file_bytes, "metrics.csv")

    assert result.metadata["row_count"] == 2
    assert "Metric: Latency | Value: 25ms | Status: Optimal" in result.full_text


def test_csv_loader_empty_or_header_only_raises_exception():
    """Verify CSV with only headers raises EmptyDocumentException."""
    header_only = b"Name,Age,City\n"
    loader = CsvDocumentLoader()
    with pytest.raises(EmptyDocumentException):
        loader.load(header_only, "headers_only.csv")
