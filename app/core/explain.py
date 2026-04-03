"""AST + heuristics for line-by-line notes; optional LLM hook (stub)."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class ExplainResult:
    content_type: str
    text: str
    imports: list[str]
    functions: list[str]
    issues: list[str]
    line_by_line: list[str]
    llm_notes: str | None = None


def explain_visible_python(text: str) -> ExplainResult:
    raw = text.replace("\r\n", "\n")
    issues: list[str] = []
    try:
        tree = ast.parse(raw)
    except SyntaxError as e:
        return ExplainResult(
            content_type="python",
            text=raw,
            imports=[],
            functions=[],
            issues=[f"SyntaxError: {e.msg} at line {e.lineno}"],
            line_by_line=[],
        )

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

    return ExplainResult(
        content_type="python",
        text=raw,
        imports=imports,
        functions=functions,
        issues=issues,
        line_by_line=line_by_line,
    )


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


def explain_with_llm(
    source: str,
    *,
    client: Callable[[str], str] | None = None,
) -> ExplainResult:
    """
    Placeholder for local or API-backed LLM explanations.
    When `client` is None, returns AST-only result with llm_notes=None.
    """
    base = explain_visible_python(source)
    if client is None:
        return base
    prompt = (
        "Explain this Python briefly for a learner, focusing on control flow and data.\n\n" + source[:8000]
    )
    try:
        notes = client(prompt)
    except Exception as e:  # noqa: BLE001
        base.issues.append(f"LLM error: {e}")
        return base
    base.llm_notes = notes
    return base


def format_explain_markdown(r: ExplainResult) -> str:
    """Human-readable panel text."""
    parts: list[str] = []
    if r.imports:
        parts.append("**Imports:** " + ", ".join(r.imports))
    if r.functions:
        parts.append("**Functions / methods:** " + ", ".join(r.functions))
    if r.issues:
        parts.append("**Issues / warnings:**\n- " + "\n- ".join(r.issues))
    if r.line_by_line:
        lines = r.text.split("\n")
        tbl = []
        for i, note in enumerate(r.line_by_line):
            if i < len(lines):
                tbl.append(f"{i + 1:4d}  {lines[i]}\n      → {note or '—'}")
        parts.append("**Line by line:**\n" + "\n".join(tbl))
    if r.llm_notes:
        parts.append("**LLM:**\n" + r.llm_notes)
    return "\n\n".join(parts) if parts else "(No structured explanation.)"
