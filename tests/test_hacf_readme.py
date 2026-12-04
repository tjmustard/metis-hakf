"""The HACF README check; the HACF installer wrote this file once, and it is yours to edit."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_hacf_readme() -> None:
    """Fail only when the README check exits 1 (the README, roadmap and CHANGELOG disagree)."""
    proc = subprocess.run(
        ["python3", ".agents/scripts/hyper_readme.py", "check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 1, proc.stdout + proc.stderr
