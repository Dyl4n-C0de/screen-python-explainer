"""Heuristic extraction of the strongest Python-like block from noisy OCR."""

from __future__ import annotations

import re
from typing import List

_URL_OR_PATH = re.compile(
    r"https?://|github\.com/|blob/master|\.md\s*$|^\s*\|\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_MARKDOWNISH = re.compile(
    r"^#{1,6}\s+\S|^\s*[-*]\s+\S|^\s*```|Preview\s+Code|Blame\s+\d",
    re.IGNORECASE,
)
_PY_START = re.compile(
    r"^\s*(def |async def |class |import |from |@|if |elif |else:|for |while |try:|except|with |async with |return |yield |pass\b|break\b|continue\b|raise )",
)
_PY_MID = re.compile(
    r"^\s*(#.*|[\w.]+\s*=|assert |global |nonlocal |del |print\s*\(|await )",
)


def _line_score(line: str) -> float:
    s = line.strip()
    if not s:
        return 0.0
    if _URL_OR_PATH.search(s) or _MARKDOWNISH.search(s):
        return -4.0
    if re.match(r"^[«»'\"]+", s) and len(s) < 40:
        return -2.0
    if _PY_START.match(s):
        return 3.0
    if s.startswith("#"):
        return 1.5
    if _PY_MID.match(s):
        return 2.0
    if re.match(r"^\s*\w+\s*\(", s):
        return 1.0
    if len(s) <= 2 and not s.isalnum():
        return -1.0
    return -0.5


def _best_contiguous_block(lines: List[str], min_total_score: float = 4.0) -> str:
    """Maximum-sum subarray over line scores; prefers substantial code-like runs."""
    scores = [_line_score(L) for L in lines]
    best_sum = 0.0
    best_i, best_j = 0, 0
    cur_sum = 0.0
    start = 0
    for j, sc in enumerate(scores):
        if cur_sum + sc < 0:
            cur_sum = 0.0
            start = j + 1
            continue
        cur_sum += sc
        if cur_sum > best_sum:
            best_sum = cur_sum
            best_i, best_j = start, j
    if best_sum < min_total_score:
        return ""
    chunk = lines[best_i : best_j + 1]
    return "\n".join(chunk).strip()


def extract_python_block(text: str) -> str:
    """
    Strip UI noise and return the contiguous region that looks most like Python.
    Returns empty string if nothing clears the threshold (caller may fall back to raw).
    """
    raw = text.replace("\r\n", "\n")
    lines = raw.split("\n")
    block = _best_contiguous_block(lines)
    if block:
        return block
    # Fallback: keep lines with non-negative score
    kept = [L for L in lines if _line_score(L) >= 0.5]
    if not kept:
        return ""
    return "\n".join(kept).strip()
