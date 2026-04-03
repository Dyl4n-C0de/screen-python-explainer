"""Screen capture helpers and structured Python / traceback analysis."""

from __future__ import annotations

import ast
import io
import json
import re
from typing import Any

import mss
from PIL import Image

try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore[misc, assignment]

# Last region set by select_region; read_region_text uses it when no override is given.
_region: dict[str, int] | None = None

_TRACEBACK_HEADER = re.compile(r"^Traceback \(most recent call last\):\s*$", re.MULTILINE)
_FILE_LINE = re.compile(
    r'^\s*File "(?P<file>[^"]+)", line (?P<line>\d+), in (?P<func>.+)$',
    re.MULTILINE,
)
_EXCEPTION_LINE = re.compile(r"^(\w+(?:\.\w+)*Error|\w+Exception|KeyboardInterrupt|SystemExit):\s*(.*)$")


def get_region() -> dict[str, int] | None:
    return _region.copy() if _region else None


def select_region(x: int, y: int, width: int, height: int) -> dict[str, Any]:
    """Store a screen rectangle in pixel coordinates (primary monitor, origin top-left)."""
    global _region
    if width <= 0 or height <= 0:
        return {"ok": False, "error": "width and height must be positive", "region": None}
    _region = {"x": int(x), "y": int(y), "width": int(width), "height": int(height)}
    return {"ok": True, "region": _region.copy()}


def read_region_text(
    x: int | None = None,
    y: int | None = None,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    """Capture the given rectangle (or last select_region) and run OCR."""
    if pytesseract is None:
        return {
            "ok": False,
            "error": "pytesseract is not installed",
            "text": "",
            "region": None,
        }

    region = _region
    if x is not None and y is not None and width is not None and height is not None:
        if width <= 0 or height <= 0:
            return {"ok": False, "error": "width and height must be positive", "text": "", "region": None}
        region = {"x": int(x), "y": int(y), "width": int(width), "height": int(height)}
    if region is None:
        return {
            "ok": False,
            "error": "No region set; call select_region first or pass x, y, width, height",
            "text": "",
            "region": None,
        }

    mon = {"left": region["x"], "top": region["y"], "width": region["width"], "height": region["height"]}
    try:
        with mss.mss() as sct:
            shot = sct.grab(mon)
            img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    except Exception as e:
        return {"ok": False, "error": f"screen capture failed: {e}", "text": "", "region": region.copy()}

    try:
        text = pytesseract.image_to_string(img)
    except Exception as e:
        return {
            "ok": False,
            "error": f"OCR failed (is tesseract installed?): {e}",
            "text": "",
            "region": region.copy(),
        }

    return {
        "ok": True,
        "text": text,
        "region": region.copy(),
        "error": None,
    }


def detect_content_type(text: str) -> dict[str, Any]:
    """Rough classification of text from screen or clipboard."""
    s = text.strip()
    if not s:
        return {"content_type": "empty", "confidence": 1.0, "notes": "No text to classify"}

    if _TRACEBACK_HEADER.search(s) or (
        "Traceback" in s and _FILE_LINE.search(s) and _EXCEPTION_LINE.search(s.split("\n")[-1].strip())
    ):
        return {"content_type": "traceback", "confidence": 0.9, "notes": None}

    try:
        ast.parse(s)
        py_score = _python_likeness(s)
        return {
            "content_type": "python",
            "confidence": min(1.0, 0.5 + py_score * 0.1),
            "notes": "Valid Python syntax",
        }
    except SyntaxError:
        pass

    try:
        json.loads(s)
        return {"content_type": "json", "confidence": 0.95, "notes": None}
    except json.JSONDecodeError:
        pass

    if re.search(r"^#{1,6}\s+\S", s, re.MULTILINE) or (s.count("\n") < 20 and s.startswith("#")):
        return {"content_type": "markdown", "confidence": 0.5, "notes": "Heuristic"}

    py_score = _python_likeness(s)
    if py_score >= 3:
        return {"content_type": "python", "confidence": 0.55, "notes": "Looks like Python but does not parse"}

    return {"content_type": "plain", "confidence": 0.4, "notes": None}


def _python_likeness(s: str) -> int:
    score = 0
    if re.search(r"^\s*(import|from)\s+\w+", s, re.MULTILINE):
        score += 2
    if re.search(r"^\s*def\s+\w+\s*\(", s, re.MULTILINE):
        score += 2
    if re.search(r"^\s*class\s+\w+", s, re.MULTILINE):
        score += 1
    if "if __name__" in s:
        score += 1
    return score


def explain_visible_python(text: str) -> dict[str, Any]:
    """Parse Python source and return structured explanation (imports, functions, line notes)."""
    raw = text.replace("\r\n", "\n")
    issues: list[str] = []
    try:
        tree = ast.parse(raw)
    except SyntaxError as e:
        return {
            "content_type": "python",
            "text": raw,
            "imports": [],
            "functions": [],
            "issues": [f"SyntaxError: {e.msg} at line {e.lineno}"],
            "line_by_line": [],
        }

    imports: list[str] = []
    functions: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for alias in node.names:
                if alias.name == "*":
                    imports.append(f"{mod}.*" if mod else "*")
                else:
                    imports.append(f"{mod}.{alias.name}" if mod else alias.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    functions.append(f"{node.name}.{item.name}")

    lines = raw.split("\n")
    line_by_line = [_describe_line(i + 1, line, tree) for i, line in enumerate(lines)]

    return {
        "content_type": "python",
        "text": raw,
        "imports": imports,
        "functions": functions,
        "issues": issues,
        "line_by_line": line_by_line,
    }


def _describe_line(lineno: int, line: str, tree: ast.Module) -> str:
    stripped = line.strip()
    if not stripped:
        return ""
    if stripped.startswith("#"):
        return "Comment."

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and getattr(node, "lineno", None) == lineno:
            if isinstance(node, ast.Import):
                parts: list[str] = []
                for a in node.names:
                    nm = a.asname or a.name
                    parts.append(f"the {nm} module" if nm.isidentifier() else repr(nm))
                if len(parts) == 1:
                    return f"Imports {parts[0]}."
                return "Imports " + ", ".join(parts[:-1]) + f", and {parts[-1]}."
            mod = node.module or ""
            names = [a.name for a in node.names]
            return f"Imports from {mod!r}: {', '.join(names)}." if mod else f"Imports: {', '.join(names)}."

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and getattr(node, "lineno", None) == lineno:
            kind = "async function" if isinstance(node, ast.AsyncFunctionDef) else "function"
            return f"Defines a {kind} named {node.name!r}."

        if isinstance(node, ast.ClassDef) and getattr(node, "lineno", None) == lineno:
            return f"Defines class {node.name!r}."

        if isinstance(node, ast.Assign) and getattr(node, "lineno", None) == lineno:
            targets = []
            for t in node.targets:
                if isinstance(t, ast.Name):
                    targets.append(t.id)
                elif isinstance(t, ast.Attribute):
                    targets.append(ast.unparse(t))
            if targets:
                return f"Assigns to {', '.join(targets)}."

        if isinstance(node, ast.AnnAssign) and getattr(node, "lineno", None) == lineno:
            if isinstance(node.target, ast.Name):
                ann = ast.unparse(node.annotation) if node.annotation else "value"
                return f"Annotated assignment for {node.target.id!r} ({ann})."

        if isinstance(node, ast.Return) and getattr(node, "lineno", None) == lineno:
            return "Returns a value from the function."

        if isinstance(node, ast.Expr) and getattr(node, "lineno", None) == lineno:
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                return "Expression statement (string literal, often a docstring)."
            if isinstance(node.value, ast.Call):
                func = node.value.func
                name = ast.unparse(func) if isinstance(func, (ast.Name, ast.Attribute)) else "callable"
                if isinstance(func, ast.Name) and func.id == "print" and node.value.args:
                    arg0 = node.value.args[0]
                    if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                        return f"Prints {arg0.value!r} when the line runs."
                return f"Calls {name}."

    if stripped.startswith(("if ", "elif ")):
        return "Conditional branch."
    if stripped.startswith(("for ", "while ")):
        return "Loop."
    if stripped.startswith(("try:", "except", "finally:", "else:")):
        return "Exception handling structure."
    if stripped.startswith(("with ", "async with ")):
        return "Context manager block."
    return "Statement."


def analyze_traceback(text: str) -> dict[str, Any]:
    """Parse a Python traceback string into structured fields."""
    s = text.strip()
    if not s:
        return {
            "ok": False,
            "error": "empty traceback",
            "exception_type": None,
            "message": None,
            "frames": [],
            "summary": None,
        }

    frames: list[dict[str, Any]] = []
    for m in _FILE_LINE.finditer(s):
        frames.append(
            {
                "file": m.group("file"),
                "line": int(m.group("line")),
                "function": m.group("func").strip(),
            }
        )

    last = s.strip().split("\n")[-1]
    em = _EXCEPTION_LINE.match(last.strip())
    exc_type = em.group(1) if em else None
    message = em.group(2) if em else None

    summary = None
    if frames:
        last_frame = frames[-1]
        summary = (
            f"{exc_type or 'Exception'} in {last_frame['function']} "
            f"({last_frame['file']} line {last_frame['line']})"
        )

    return {
        "ok": True,
        "error": None,
        "exception_type": exc_type,
        "message": message,
        "frames": frames,
        "summary": summary,
    }
