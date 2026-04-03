"""OpenCV preprocessing before OCR."""

from __future__ import annotations

import numpy as np
from PIL import Image

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore[misc, assignment]


def preprocess_for_ocr(image: Image.Image) -> Image.Image:
    """
    Grayscale, mild denoise, adaptive threshold, optional upscale.
    Falls back to original if opencv is unavailable.
    """
    if cv2 is None:
        return image.convert("RGB")

    rgb = np.array(image.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gray = cv2.bilateralFilter(gray, 5, 25, 25)
    thr = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 12
    )
    h, w = thr.shape[:2]
    if max(h, w) < 800:
        scale = 800 / max(h, w)
        thr = cv2.resize(thr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    return Image.fromarray(thr)
