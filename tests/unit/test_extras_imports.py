"""Executable import facts for the [slack] and [github] extras (R320): no async HTTP/websocket."""

import subprocess
import sys

import pytest

pytestmark = pytest.mark.extras

FORBIDDEN = ["aiohttp", "httpx", "tornado", "websockets", "websocket", "cgi"]

_PROBE = """
import json, sys
import {module}
bad = sorted(m for m in sys.modules if m.split(".")[0] in {forbidden!r})
print(json.dumps(bad))
"""


@pytest.mark.parametrize("module", ["gidgethub.sansio", "slack_sdk.socket_mode.builtin.client"])
def test_import_pulls_no_async_http_or_websocket_library(module):
    code = _PROBE.format(module=module, forbidden=FORBIDDEN)
    out = subprocess.run(
        [sys.executable, "-I", "-c", code], check=True, capture_output=True, text=True
    ).stdout
    assert out.strip() == "[]", f"{module} imported forbidden modules: {out.strip()}"
