"""Optional local Tesseract OCR adapter. OCR is opt-in and never silently skipped."""
from app.core.config import get_settings
from app.core.exceptions import DocumentExtractionException


def ocr_image(image):
    settings = get_settings()
    if not settings.OCR_ENABLED:
        raise DocumentExtractionException("OCR is disabled. Set OCR_ENABLED=true and install Tesseract to process scanned pages.")
    try:
        import pytesseract
        from PIL import ImageOps, ImageEnhance, ImageFilter
        prepared = ImageOps.grayscale(image)
        if prepared.width < 1200:
            ratio = 1200 / prepared.width
            prepared = prepared.resize((1200, int(prepared.height * ratio)))
        prepared = ImageEnhance.Contrast(prepared).enhance(1.5).filter(ImageFilter.MedianFilter())
        data = pytesseract.image_to_data(prepared, lang=settings.OCR_TESSERACT_LANG, output_type=pytesseract.Output.DICT,
            config=f"--psm {settings.OCR_TESSERACT_PSM}", timeout=settings.OCR_TIMEOUT_SECONDS)
        words = [word for word in data["text"] if word and word.strip()]
        confidences = [float(value) for value, word in zip(data["conf"], data["text"]) if word and word.strip() and str(value).lstrip("-").isdigit() and float(value) >= 0]
        text = " ".join(words).strip()
        confidence = round(sum(confidences) / len(confidences), 2) if confidences else None
        return text, confidence
    except ImportError as exc:
        raise DocumentExtractionException("OCR requires Pillow and pytesseract, plus the Tesseract executable.") from exc
    except Exception as exc:
        raise DocumentExtractionException(f"OCR failed ({type(exc).__name__}).") from exc
