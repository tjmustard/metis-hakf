"""Fail-closed licence guard over the whole uv.lock (US-017, R20, R40)."""

import importlib.util
import os
import subprocess
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 floor
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]

_spec = importlib.util.spec_from_file_location(
    "licence_refresh", ROOT / "scripts/licence_refresh.py"
)
refresh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(refresh)

ALLOWLIST = tomllib.loads((ROOT / "licenses/allowlist.toml").read_text(encoding="utf-8"))
POLICY = ALLOWLIST["policy"]
ENTRIES = ALLOWLIST["package"]
OK_IDS = set(POLICY["allowed"]) | set(POLICY["dependency_only"])
EXTRAS = ["triage", "judge", "connectors", "mcp", "hnx"]


def _entry_key(entry):
    return refresh.normalise(entry["name"]), entry["version"]


def _locked():
    return [(refresh.normalise(n), v) for n, v in refresh.locked_packages(ROOT / "uv.lock")]


def _passes(tree):
    if isinstance(tree, str):
        return tree in OK_IDS
    op, kids = tree
    results = [_passes(k) for k in kids]
    return any(results) if op == "OR" else all(results)


def _export(*flags):
    env = {**os.environ, "UV_OFFLINE": "1"}
    cmd = ["uv", "export", "--frozen", "--no-dev", "--no-hashes", "--no-emit-project", *flags]
    return subprocess.run(cmd, cwd=ROOT, env=env, check=True, capture_output=True, text=True).stdout


def test_every_locked_name_and_version_has_an_entry():
    have = {_entry_key(e) for e in ENTRIES}
    missing = sorted(f"{n}=={v}" for n, v in _locked() if (n, v) not in have)
    assert not missing, f"unreviewed packages (no allowlist entry for name and version): {missing}"


def test_no_duplicate_entries():
    keys = [_entry_key(e) for e in ENTRIES]
    dupes = sorted({f"{n}=={v}" for n, v in keys if keys.count((n, v)) > 1})
    assert not dupes, f"duplicate allowlist entries: {dupes}"


def test_versions_are_exact_not_specifiers():
    bad = [e["name"] for e in ENTRIES if set(e["version"]) & set("<>=!~,* ")]
    assert not bad, f"allowlist versions must be exact locked versions: {bad}"


def test_every_entry_is_evidenced_and_classified():
    for e in ENTRIES:
        label = f"{e['name']}=={e['version']}"
        assert e["spdx"] != "UNKNOWN", f"{label}: spdx is UNKNOWN"
        assert e["evidence"] != "needs-file", f"{label}: evidence is needs-file"
        assert e["reviewed_by"] != "proposed", f"{label}: still a proposal"
        assert e["evidence"].split(":", 1)[0] in {"pypi", "file"}, f"{label}: bad evidence"


def test_spdx_expressions_parse_and_are_permitted():
    failures = []
    for e in ENTRIES:
        label = f"{e['name']}=={e['version']}"
        tree = refresh.parse_spdx(e["spdx"])
        if tree is None:
            failures.append(f"{label}: unparseable SPDX {e['spdx']!r}")
        elif not _passes(tree) and "exception" not in e:
            failures.append(f"{label}: {e['spdx']!r} is not permitted")
    assert not failures, "; ".join(failures)


def test_the_only_exception_is_igraph():
    excepted = [e["name"] for e in ENTRIES if "exception" in e]
    assert excepted == ["igraph"], f"exceptions other than igraph: {excepted}"
    assert ENTRIES[[e["name"] for e in ENTRIES].index("igraph")]["exception"] == (
        "TJ Q5: GPL, [hnx] extra only"
    )


def test_no_forbidden_package_is_locked():
    forbidden = {refresh.normalise(n) for n in POLICY["forbidden_names"]}
    hit = sorted({n for n, _ in _locked() if n in forbidden})
    assert not hit, f"forbidden packages in uv.lock: {hit}"


def test_no_nvidia_package_is_locked():
    hit = sorted({n for n, _ in _locked() if n.startswith("nvidia-")})
    assert not hit, f"nvidia-* packages in uv.lock (CPU-only torch, TJ Q6 A): {hit}"


def test_spdx_evaluator_semantics():
    assert _passes(refresh.parse_spdx("MIT OR GPL-3.0-only"))
    assert not _passes(refresh.parse_spdx("MIT AND GPL-3.0-only"))
    assert _passes(refresh.parse_spdx("(MIT OR Apache-2.0) AND BSD-3-Clause"))
    assert _passes(refresh.parse_spdx("Apache-2.0 WITH LLVM-exception"))
    assert refresh.parse_spdx("MIT License") is None
    assert refresh.parse_spdx("MIT AND") is None


def test_igraph_only_in_the_hnx_export():
    for extra in EXTRAS:
        names = {
            line.split("==")[0].strip().lower()
            for line in _export("--extra", extra).splitlines()
            if "==" in line
        }
        assert ("igraph" in names) == (extra == "hnx"), f"igraph presence wrong for --extra {extra}"
