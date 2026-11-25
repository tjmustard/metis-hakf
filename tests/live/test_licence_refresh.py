import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.live
def test_refresher_proposes_without_writing(capsys):
    spec = importlib.util.spec_from_file_location(
        "licence_refresh", ROOT / "scripts/licence_refresh.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    allow = ROOT / "licenses" / "allowlist.toml"
    before = allow.read_bytes() if allow.exists() else None
    assert mod.main() == 0
    after = allow.read_bytes() if allow.exists() else None
    assert before == after
