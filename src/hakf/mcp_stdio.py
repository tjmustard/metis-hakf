"""The ``[mcp]`` stdio adapter: the seven ``Surface`` tools as thin ``MCPServer`` wrappers.

``mcp`` is imported inside ``build_server`` only, so the core and its offline suite never load
it. Bound scopes are fixed when the server is built; a caller's ``caller_scopes`` can only narrow
them. Stdio only: there is no network transport in v0.1.0.
"""

from collections.abc import Collection
from datetime import datetime
from pathlib import Path
from typing import Any

from hakf.core.clock import Clock
from hakf.errors import MissingExtra
from hakf.mcp_server import Surface

TOOL_NAMES = (
    "session_manifest",
    "assemble_context_packet",
    "browse_semantics",
    "resolve_semantics",
    "resolve_workflow",
    "flag_knowledge_gap",
    "propose_patch",
)


def build_server(
    root: Path | str, bound_scopes: Collection[str], clock: Clock | None = None
) -> Any:
    """Build the ``MCPServer("hakf")`` server with the seven tools registered.

    Raises:
        MissingExtra: when the ``mcp`` package is not installed.
    """
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError as exc:
        raise MissingExtra("mcp") from exc

    surface = Surface(root, bound_scopes, clock)
    server = MCPServer("hakf")

    @server.tool()
    def session_manifest(caller_scopes: list[str] | None = None):
        """Canon summary (constitution version, enums, invariants) and the ETag."""
        return surface.session_manifest(caller_scopes)

    @server.tool()
    def assemble_context_packet(
        intent: str,
        domain: str | None = None,
        token_budget: int = 2048,
        as_of: datetime | None = None,
        caller_scopes: list[str] | None = None,
    ):
        """Assemble a cited, token-budgeted context packet for an intent."""
        return surface.assemble_context_packet(intent, domain, token_budget, as_of, caller_scopes)

    @server.tool()
    def browse_semantics(
        query: str,
        dimension: str | None = None,
        tag: str | None = None,
        caller_scopes: list[str] | None = None,
    ):
        """Rank the visible nodes against a query."""
        return surface.browse_semantics(query, dimension, tag, caller_scopes)

    @server.tool()
    def resolve_semantics(node_ids: list[str], caller_scopes: list[str] | None = None):
        """Return the visible nodes among the ids, in full."""
        return surface.resolve_semantics(node_ids, caller_scopes)

    @server.tool()
    def resolve_workflow(node_id_or_trigger: str, caller_scopes: list[str] | None = None):
        """Return the workflow of a node, or of the nodes a trigger names."""
        return surface.resolve_workflow(node_id_or_trigger, caller_scopes)

    @server.tool()
    def flag_knowledge_gap(
        intent: str,
        node_refs: list[str] | None = None,
        detail: str = "",
        caller_scopes: list[str] | None = None,
    ):
        """Record that the graph lacked something the caller needed."""
        return surface.flag_knowledge_gap(intent, node_refs or [], detail, caller_scopes)

    @server.tool()
    def propose_patch(node_ref: str, detail: str, caller_scopes: list[str] | None = None):
        """Propose a correction to a node; a human reviews it."""
        return surface.propose_patch(node_ref, detail, caller_scopes)

    return server


def main(root: Path | str, bound_scopes: Collection[str]) -> None:
    """Run the server over stdio until the client disconnects."""
    build_server(root, bound_scopes).run(transport="stdio")
