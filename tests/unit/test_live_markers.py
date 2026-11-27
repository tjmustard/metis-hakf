"""The ``live`` / ``live_offline`` markers, the socket guard and the candidate-outputs ignore."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

BODY = """
import socket
import pytest

@pytest.mark.live_offline
def test_offline_opens_a_socket():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.connect(("127.0.0.1", 9))
    finally:
        s.close()

@pytest.mark.live
def test_live_is_unguarded():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.connect(("127.0.0.1", 9))
    except OSError:
        pass  # refused is fine: the guard raises NetworkBlocked (a RuntimeError) instead
    finally:
        s.close()
"""


def _run(tmp_path: Path, live: bool) -> subprocess.CompletedProcess:
    (tmp_path / "conftest.py").write_text(
        (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\nmarkers =\n    live: x\n    live_offline: y\n", encoding="utf-8"
    )
    (tmp_path / "test_probe.py").write_text(BODY, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("HAKF_")}
    if live:
        env["HAKF_LIVE"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rs"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_live_offline_keeps_the_guard_on_under_live(tmp_path):
    out = _run(tmp_path, live=True)
    text = out.stdout + out.stderr
    assert "NetworkBlocked" in text  # the live_offline test hit the guard
    assert "1 failed, 1 passed" in text  # the plain live test was not guarded


def test_live_and_live_offline_skip_without_live(tmp_path):
    out = _run(tmp_path, live=False)
    assert out.returncode == 0, out.stdout
    assert "2 skipped" in out.stdout


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_candidate_outputs_are_git_ignored():
    got = subprocess.run(
        ["git", "check-ignore", "-q", "tests/candidate_outputs/x"], cwd=ROOT, check=False
    )
    assert got.returncode == 0


def test_the_three_live_files_skip_under_plain_pytest():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("HAKF_", "ANTHROPIC_"))}
    files = [f"tests/live/test_{n}_live.py" for n in ("golden", "calibration", "bench_triage")]
    got = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *files],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert got.returncode == 0, got.stdout
    assert "3 skipped" in got.stdout
