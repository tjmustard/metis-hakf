## Planned
Slice 13 (OPR.0.1.0.13, tool surface and CLI) serves the seven tools over MCP stdio, built with `from mcp.server.fastmcp import FastMCP`.

## What forced the replan
The locked `mcp` 2.3.0 has no `FastMCP`. The module `mcp.server.fastmcp` is a stub that raises "FastMCP was renamed to MCPServer". The audit of slice 13 (iteration 1) caught it. Replan R42, commit 21bd31e.

## What changed
- Slice 13 names `MCPServer` from `mcp.server.mcpserver`, with `MCPServer("hakf")`, `@server.tool()` and `run(transport="stdio")`, in its scope, mini-requirement 4, tasks 3 and 6, and the proof contract.
- No lock change and no `mcp<2` pin.
- The proof contract now requires `tests/unit/test_mcp_stdio.py` to pass with the `[mcp]` extra installed, not only to skip offline. The rebuild is commit 9406d5d.
- Lead decision (audit option A).
