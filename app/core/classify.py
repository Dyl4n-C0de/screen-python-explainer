"""Rough content classification (Python-first)."""

from __future__ import annotations

import ast
import json
import re
from typing import Any

_TRACEBACK_HEADER = re.compile(r"^Traceback \(most recent call last\):\s*$", re.MULTILINE)
_FILE_LINE = re.compile(
    r'^\s*File "(?P<file>[^"]+)", line (?P<line>\d+), in (?P<func>.+)$',
    re.MULTILINE,
)


def classify(text: str) -> dict[str, Any]:
    s = text.strip()
    if not s:
        return {"content_type": "empty", "confidence": 1.0, "notes": "No text"}

    if _TRACEBACK_HEADER.search(s) and _FILE_LINE.search(s):
        return {"content_type": "traceback", "confidence": 0.85, "notes": None}

    try:
        ast.parse(s)
        return {"content_type": "python", "confidence": 0.9, "notes": "Valid Python syntax"}
    except SyntaxError:
        pass

    try:
        json.loads(s)
        return {"content_type": "json", "confidence": 0.9, "notes": None}
    except json.JSONDecodeError:
        pass

    if re.search(r"^#{1,6}\s+\S", s, re.MULTILINE):
        return {"content_type": "markdown", "confidence": 0.45, "notes": "Heuristic"}

    py_hits = sum(
        1
        for pat in (
            r"^\s*def\s+\w+",
            r"^\s*class\s+\w+",
            r"^\s*(import|from)\s+\w+",
            r"^\s*if\s+",
            r"^\s*for\s+\w+\s+in\s+",
        )
        if re.search(pat, s, re.MULTILINE)
    )
    if py_hits >= 2:
        return {"content_type": "python", "confidence": 0.55, "notes": "Looks like Python; does not parse"}

    return {"content_type": "plain", "confidence": 0.35, "notes": None}
