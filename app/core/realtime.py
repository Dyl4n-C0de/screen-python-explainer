"""Compare successive OCR/cleaned text to avoid noisy re-explanation."""

from __future__ import annotations

import difflib
import re


def normalize_for_compare(text: str) -> str:
    """Collapse whitespace and case-fold for stable similarity."""
    s = text.replace("\r\n", "\n").strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s


def similarity(a: str, b: str) -> float:
    """Ratio in [0, 1]; 1.0 means identical after normalization."""
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def should_skip_reexplain(
    previous: str,
    current: str,
    *,
    threshold: float = 0.95,
) -> bool:
    """If cleaned (or raw) text barely changed, skip running AST/LLM again."""
    pa = normalize_for_compare(previous)
    pb = normalize_for_compare(current)
    return similarity(pa, pb) >= threshold
