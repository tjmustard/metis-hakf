"""The `[mcp]` adapter; the real test is skipped when the extra is absent."""

import asyncio
import sys

import pytest

from hakf.errors import MissingExtra
from hakf.mcp_stdio import TOOL_NAMES, build_server
from tests.unit.test_git_store import open_store


def test_without_the_extra_building_the_server_names_it(tmp_path, monkeypatch):
    store = open_store(tmp_path)
    monkeypatch.setitem(sys.modules, "mcp", None)
    monkeypatch.setitem(sys.modules, "mcp.server", None)
    monkeypatch.setitem(sys.modules, "mcp.server.mcpserver", None)
    with pytest.raises(MissingExtra) as raised:
        build_server(store.root, {"public"})
    assert raised.value.extra == "mcp"


def test_the_seven_tools_are_registered(tmp_path):
    pytest.importorskip("mcp")
    store = open_store(tmp_path)
    server = build_server(store.root, {"public"})
    tools = asyncio.run(server.list_tools())
    assert sorted(t.name for t in tools) == sorted(TOOL_NAMES) and len(TOOL_NAMES) == 7
