"""Image text extraction through optional local OCR."""
from io import BytesIO
from typing import Any, Dict
from PIL import Image, UnidentifiedImageError

from app.core.exceptions import CorruptedFileException, DocumentExtractionException, EmptyDocumentException
from app.ingestion.base import BaseDocumentLoader
from app.ingestion.models import ExtractedPage, ExtractionResult
from app.ingestion.ocr import ocr_image


class ImageDocumentLoader(BaseDocumentLoader):
    @property
    def supported_extension(self) -> str:
        return "image"

    def load(self, file_bytes: bytes, filename: str, extra_params: Dict[str, Any] = None) -> ExtractionResult:
        try:
            image = Image.open(BytesIO(file_bytes))
            if image.width * image.height > 40_000_000 or getattr(image, "n_frames", 1) > 100:
                raise CorruptedFileException("Image dimensions or frame count exceed the processing limits.")
            image.load()
            frame_count = getattr(image, "n_frames", 1)
            pages, texts = [], []
            for frame_index in range(frame_count):
                image.seek(frame_index)
                text, confidence = ocr_image(image.copy())
                if text:
                    page_text = f"## Image frame {frame_index + 1}\n{text}"
                    pages.append(ExtractedPage(page_number=frame_index + 1, text=page_text,
                        char_start=sum(len(part) + 2 for part in texts), char_end=sum(len(part) + 2 for part in texts) + len(page_text),
                        metadata={"frame_number": frame_index + 1, "ocr": True, "ocr_confidence": confidence,
                                  "extraction_method": "tesseract"}))
                    texts.append(page_text)
            if not texts:
                raise EmptyDocumentException(f"No readable text was detected in image '{filename}'.")
            return ExtractionResult(full_text="\n\n".join(texts), pages=pages, total_pages=frame_count,
                metadata={"image_width": image.width, "image_height": image.height, "frame_count": frame_count,
                          "ocr_required": True, "ocr_succeeded": True, "extraction_method": "tesseract"})
        except (EmptyDocumentException, DocumentExtractionException):
            raise
        except (UnidentifiedImageError, OSError) as exc:
            raise CorruptedFileException(f"Image file '{filename}' is malformed or unreadable.") from exc
