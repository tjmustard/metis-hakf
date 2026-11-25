"""US-016: the shipped rig/metis validates under the installed OpenRig (read-only commands)."""

import filecmp
import shutil
import subprocess
from pathlib import Path

import pytest

from hakf.instance import PACKAGED_RIG, init_instance

AGENTS = ("worker", "judge-panel", "curator")
needs_rig = pytest.mark.skipif(shutil.which("rig") is None, reason="rig is not on PATH")


def _run(*cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=60)


@needs_rig
def test_rig_and_agent_specs_validate(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    copy = tmp_path / "metis"
    shutil.copytree(PACKAGED_RIG, copy)
    with capsys.disabled():
        print(f"\nrig --version: {_run('rig', '--version').stdout.strip()}")
    res = _run("rig", "spec", "validate", str(copy / "rig.yaml"))
    assert res.returncode == 0, res.stdout + res.stderr
    assert "Rig spec valid: metis" in res.stdout
    for a in AGENTS:
        res = _run("rig", "agent", "validate", str(copy / "agents" / a / "agent.yaml"))
        assert res.returncode == 0, res.stdout + res.stderr


def test_init_copy_is_byte_identical_to_package_data(tmp_path: Path) -> None:
    root = tmp_path / "inst"
    init_instance(root, "human:test", lambda _msg: True)
    out = root / "rig" / "metis"
    files = sorted(p.relative_to(PACKAGED_RIG) for p in PACKAGED_RIG.rglob("*") if p.is_file())
    assert files
    assert sorted(p.relative_to(out) for p in out.rglob("*") if p.is_file()) == files
    for rel in files:
        assert filecmp.cmp(PACKAGED_RIG / rel, out / rel, shallow=False), rel
