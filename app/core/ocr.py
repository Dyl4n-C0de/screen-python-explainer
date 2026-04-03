"""Tesseract OCR wrapper."""

from __future__ import annotations

from PIL import Image

try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore[misc, assignment]


def image_to_text(image: Image.Image, lang: str = "eng") -> str:
    if pytesseract is None:
        raise RuntimeError("pytesseract is not installed")
    return pytesseract.image_to_string(image, lang=lang) or ""
