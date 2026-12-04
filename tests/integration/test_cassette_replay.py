"""Replay the golden shadow replay over TJ's promoted cassettes (US-339, R32-09).

No manifest: skip. A manifest whose ``golden_inputs_digest`` differs from today's is stale: TJ's
RT-3209 C says skip, and fail under ``HAKF_CASSETTE_STRICT=1`` (the mission-close and tag
checklists). A fresh manifest must replay with no miss, no invalid file and no inner judge call.
"""

import json
import os
import shutil
import socket
import subprocess
import sys

import pytest

from evals import cassette as cs
from hakf.gates.judge_config import ENV_PREFIX
from tests.conftest import NetworkBlocked
from tests.integration import test_golden_slice
from tests.integration.test_cassette_golden_offline import (
    GOLDEN_CALLS,
    mock_inner,
    replay_golden,
    total,
)

# Read at import: tests/conftest.py unsets the cassette variables around every offline test.
STRICT = os.environ.get("HAKF_CASSETTE_STRICT") == "1"
NO_MANIFEST = "no promoted cassettes: TJ records (R1) and promotes (R2)"
STALE = "stale manifest: re-record (TJ R1)"


@pytest.fixture(autouse=True)
def _default_golden(monkeypatch):
    """Use the default judge models, and skip golden steps 11-12: they make no shadow judge call
    (D-206) and are nearly all of a run's time (see test_cassette_golden_offline.py). A call
    added there later would change the digest, so a manifest could only read as stale.
    """
    for name in list(os.environ):
        if name.startswith(ENV_PREFIX):
            monkeypatch.delenv(name)
    monkeypatch.setattr(test_golden_slice, "TEMPLATES", ())


def check_promoted(fixtures, workdir, *, strict: bool) -> None:
    """Skip, fail or replay the cassettes promoted into ``fixtures``."""
    manifest = fixtures / cs.MANIFEST_NAME
    if not os.path.lexists(manifest):
        pytest.skip(NO_MANIFEST)
    recorded_digest = json.loads(manifest.read_bytes())["golden_inputs_digest"]
    if recorded_digest != cs.golden_inputs_digest(workdir / "digest"):
        (pytest.fail if strict else pytest.skip)(STALE)
    assert cs.manifest_problems(fixtures) == []
    with socket.socket(socket.AF_INET) as probe, pytest.raises(NetworkBlocked):
        probe.connect(("192.0.2.1", 9))  # the socket guard is on
    calls = []

    def raising_inner(spec, model):
        def factory():
            calls.append(spec.id)
            raise AssertionError("replay built the inner judge")

        return factory

    records, judges, _ = replay_golden(workdir / "replay", fixtures, raising_inner, "replay")
    assert (total(judges, "misses"), total(judges, "invalid"), calls) == (0, 0, [])
    assert total(judges, "hits") == len(records) == GOLDEN_CALLS
    assert {r["shadow"]["outcome"] for r in records} == {"verdict"}


def test_promoted_cassettes_replay_offline(tmp_path):
    check_promoted(cs.FIXTURES_BASE / "cassettes", tmp_path, strict=STRICT)


# --- every branch, over tmp_path fixtures ---------------------------------------------------------


def test_no_manifest_skips_even_when_strict(tmp_path):
    with pytest.raises(pytest.skip.Exception, match=r"R1.*R2"):
        check_promoted(tmp_path, tmp_path / "work", strict=True)


@pytest.mark.parametrize(
    ("strict", "outcome"), [(False, pytest.skip.Exception), (True, pytest.fail.Exception)]
)
def test_a_stale_manifest_skips_and_fails_when_strict(tmp_path, strict, outcome):
    manifest = {"manifest_schema": 1, "golden_inputs_digest": "0" * 64, "files": {}}
    (tmp_path / cs.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(outcome) as raised:
        check_promoted(tmp_path, tmp_path / "work", strict=strict)
    assert raised.value.msg == STALE


def test_a_fresh_manifest_replays_and_fails_on_a_changed_or_missing_cassette(monkeypatch, tmp_path):
    monkeypatch.setattr(cs, "CANDIDATES_BASE", tmp_path / "candidate_outputs")
    run = tmp_path / "candidate_outputs" / cs.VERSION_DIR / "run"
    with monkeypatch.context() as patch:
        patch.setenv("HAKF_LIVE", "1")
        replay_golden(tmp_path / "record", run / "cassettes", mock_inner, "record")
    (run / "run.json").write_text('{"git_sha": "abc"}', encoding="utf-8")
    fixtures = tmp_path / "fixtures"
    shutil.copytree(run / "cassettes", fixtures)
    cs.write_manifest(fixtures, "run")
    check_promoted(fixtures, tmp_path / "fresh", strict=True)

    # an outcome edited after promotion: the manifest's file digest no longer matches
    edited = sorted(fixtures.rglob("*.json"))
    edited = next(p for p in edited if p.name != cs.MANIFEST_NAME)
    original = edited.read_bytes()
    edited.write_bytes(original + b"\n")
    with pytest.raises(AssertionError, match="mismatch"):
        check_promoted(fixtures, tmp_path / "edited", strict=False)

    # a consistent manifest that lacks a cassette: the replay misses
    edited.unlink()
    cs.write_manifest(fixtures, "run")
    with pytest.raises(AssertionError):
        check_promoted(fixtures, tmp_path / "missing", strict=False)


def test_strict_reaches_the_test_through_the_offline_conftest(tmp_path):
    """The tag check's variable survives conftest's unset: a stale manifest fails the real test."""
    (tmp_path / "fixtures" / "cassettes").mkdir(parents=True)
    manifest = {"manifest_schema": 1, "golden_inputs_digest": "0" * 64, "files": {}}
    (tmp_path / "fixtures" / "cassettes" / cs.MANIFEST_NAME).write_text(json.dumps(manifest))
    (tmp_path / "stale_plugin.py").write_text(
        "from pathlib import Path\n"
        "from evals import cassette as cs\n"
        f"cs.FIXTURES_BASE = Path({str(tmp_path / 'fixtures')!r})\n"
        "cs.golden_inputs_digest = lambda workdir=None: 'today'\n",
        encoding="utf-8",
    )
    env = {**os.environ, "HAKF_CASSETTE_STRICT": "1"}
    env["PYTHONPATH"] = os.pathsep.join([str(tmp_path), str(cs.REPO)])
    got = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "stale_plugin",
         f"{__file__}::test_promoted_cassettes_replay_offline"],
        cwd=cs.REPO,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )  # fmt: skip
    assert got.returncode == 1, got.stdout
    assert STALE in got.stdout
