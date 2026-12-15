"""Real local OCR integration coverage; skipped only when the opt-in engine is absent."""
from io import BytesIO
import shutil

import pytest


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract executable is not installed")
def test_png_ocr_extracts_text_with_provenance(monkeypatch):
    Image = pytest.importorskip("PIL.Image")
    ImageDraw = pytest.importorskip("PIL.ImageDraw")
    ImageFont = pytest.importorskip("PIL.ImageFont")
    pytest.importorskip("pytesseract")
    from app.core.config import Settings
    monkeypatch.setattr("app.ingestion.ocr.get_settings", lambda: Settings(OCR_ENABLED=True))
    image = Image.new("RGB", (1400, 300), "white")
    ImageDraw.Draw(image).text((40, 80), "DOCUMIND TEST 2026", fill="black", font=ImageFont.load_default(size=80))
    payload = BytesIO()
    image.save(payload, format="PNG")

    from app.ingestion.image_loader import ImageDocumentLoader
    result = ImageDocumentLoader().load(payload.getvalue(), "test.png")
    assert "DOCUMIND" in result.full_text.upper()
    assert result.pages[0].metadata["ocr"] is True
    assert "ocr_confidence" in result.pages[0].metadata
