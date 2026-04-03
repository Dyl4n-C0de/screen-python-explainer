"""stdio MCP entrypoint for Cursor (path given in .cursor/mcp.json)."""

from __future__ import annotations

import sys
from pathlib import Path

_root = Path(__file__).resolve().parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from analyzer.mcp_server import main

if __name__ == "__main__":
    main()
