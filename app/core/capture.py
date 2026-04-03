"""Screen capture via mss into a PIL image."""

from __future__ import annotations

from typing import Tuple

import mss
from PIL import Image


def capture_region(x: int, y: int, width: int, height: int) -> Image.Image:
    """Grab a rectangle in global screen coordinates (origin top-left)."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    mon = {"left": int(x), "top": int(y), "width": int(width), "height": int(height)}
    with mss.mss() as sct:
        shot = sct.grab(mon)
    return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")


def region_tuple(rect) -> Tuple[int, int, int, int]:
    """QRect-like: (x, y, width, height)."""
    return int(rect.x()), int(rect.y()), int(rect.width()), int(rect.height())
