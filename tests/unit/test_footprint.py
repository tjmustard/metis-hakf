"""The core install stays light (R29): no heavy or optional package in the default export."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

HEAVY = {
    "torch",
    "transformers",
    "sentence-transformers",
    "dspy",
    "hypernetx",
    "igraph",
    "mcp",
    "watchfiles",
}


# uv has no --no-extras flag: an export includes no extra unless --extra or --all-extras is given.
def test_core_export_has_no_heavy_or_optional_package():
    env = {**os.environ, "UV_OFFLINE": "1"}
    cmd = ["uv", "export", "--frozen", "--no-dev", "--no-hashes"]
    out = subprocess.run(cmd, cwd=ROOT, env=env, check=True, capture_output=True, text=True).stdout
    names = {line.split("==")[0].strip().lower() for line in out.splitlines() if "==" in line}
    assert names, "core export is empty"
    assert not names & HEAVY, f"heavy packages in the core export: {sorted(names & HEAVY)}"
