"""Parser integration tests using real in-memory Office files."""
from io import BytesIO

import pytest

from app.ingestion.xlsx_loader import XlsxDocumentLoader
from app.ingestion.pptx_loader import PptxDocumentLoader


def test_xlsx_extraction_keeps_sheet_and_row_provenance():
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    first = workbook.active
    first.title = "Budget"
    first.append(["Item", "Amount"])
    first.append(["Travel", 1250])
    workbook.create_sheet("Notes").append(["Status"])
    buffer = BytesIO()
    workbook.save(buffer)

    result = XlsxDocumentLoader().load(buffer.getvalue(), "budget.xlsx")
    assert "Sheet: Budget" in result.full_text
    assert "Amount: 1250" in result.full_text
    assert result.pages[0].metadata["sheet_name"] == "Budget"
    assert result.metadata["sheet_count"] == 2


def test_pptx_extraction_keeps_slide_and_table_content():
    pptx = pytest.importorskip("pptx")
    presentation = pptx.Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    textbox = slide.shapes.add_textbox(0, 0, 3000000, 500000)
    textbox.text = "Quarterly revenue"
    table_shape = slide.shapes.add_table(2, 2, 0, 600000, 3000000, 800000)
    table_shape.table.cell(0, 0).text = "Region"
    table_shape.table.cell(0, 1).text = "Sales"
    table_shape.table.cell(1, 0).text = "North"
    table_shape.table.cell(1, 1).text = "42"
    buffer = BytesIO()
    presentation.save(buffer)

    result = PptxDocumentLoader().load(buffer.getvalue(), "quarterly.pptx")
    assert "Quarterly revenue" in result.full_text
    assert "North | 42" in result.full_text
    assert result.pages[0].metadata["slide_number"] == 1

