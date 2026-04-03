"""MCP server exposing screen OCR and Python / traceback analysis tools."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from analyzer.screen_analysis import (
    analyze_traceback as analyze_traceback_impl,
    detect_content_type as detect_content_type_impl,
    explain_visible_python as explain_visible_python_impl,
    read_region_text as read_region_text_impl,
    select_region as select_region_impl,
)

mcp = FastMCP(
    "Screen Python Analyzer",
    instructions=(
        "Tools to select a screen region, OCR text from it, classify content, "
        "explain Python source, and parse tracebacks. Each tool returns a JSON object "
        "(serialized as structured text for the client)."
    ),
)


@mcp.tool()
def select_region(x: int, y: int, width: int, height: int) -> dict[str, Any]:
    """Remember a screen rectangle (pixels, primary display). Used by read_region_text."""
    return select_region_impl(x, y, width, height)


@mcp.tool()
def read_region_text(
    x: int | None = None,
    y: int | None = None,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    """OCR the last selected region, or the rectangle given by x, y, width, height."""
    return read_region_text_impl(x=x, y=y, width=width, height=height)


@mcp.tool()
def detect_content_type(text: str) -> dict[str, Any]:
    """Classify text as python, traceback, json, markdown, plain, or empty."""
    return detect_content_type_impl(text)


@mcp.tool()
def explain_visible_python(source: str) -> dict[str, Any]:
    """Parse Python source and return imports, functions, issues, and line-by-line notes."""
    return explain_visible_python_impl(source)


@mcp.tool()
def analyze_traceback(traceback_text: str) -> dict[str, Any]:
    """Parse a Python traceback into exception type, message, and stack frames."""
    return analyze_traceback_impl(traceback_text)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
