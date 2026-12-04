"""The offline golden proof (US-337, US-339, R32-03): record in two roots, replay in a third.

The golden shadow replay runs with mocks driving state; the shadow panel is the cassette panel.
Record mode is reached only through ``monkeypatch``, and every cassette lands in ``tmp_path``.
"""

import json
import os
import socket
from pathlib import Path

import pytest

from evals import cassette as cs
from hakf.connectors.scanner import scan
from hakf.curate.nli import MockNLIScorer
from hakf.curate.triage import load_triage_config
from hakf.gates.judge import JudgeEnsemble, MockJudge
from hakf.gates.judge_config import ENV_PREFIX
from tests.conftest import NetworkBlocked
from tests.integration import test_golden_slice
from tests.live.replay import run_shadow_replay

GOLDEN_CALLS = 30  # shadow judge calls in one golden run (R225)
# Computed from a run with every golden step, steps 11-12 included (OPR.0.3.2.5, lead ruling on
# the Tier A budget). The runs below skip those two steps and must still produce exactly this. An
# intended change to the golden slice, a persona prompt or a default judge model moves both values.
FULL_CALLS_DIGEST = "adf3671511ad1b2718ba4ebec4c0f89ea72928afd4e650468c21f1d56d10d012"  # 30 calls
FULL_IDS_DIGEST = "dc6d515de923f6a366f0fdd2c9c1b06beab002b07ae4a38880849199a6c1526a"  # 24 ids
FULL_UNIQUE_IDS = 24


@pytest.fixture(autouse=True)
def _offline_env(monkeypatch, tmp_path):
    """Drop secret-named variables and model overrides by name (no value is read), move the
    record base, and skip golden steps 11-12: they make no shadow judge call (D-206) and are
    nearly all of a run's time. ``FULL_CALLS_DIGEST`` proves that no call is lost.
    """
    for name in list(os.environ):
        if name.startswith(ENV_PREFIX) or any(
            part in name.upper() for part in ("KEY", "TOKEN", "SECRET")
        ):
            monkeypatch.delenv(name)
    monkeypatch.setattr(cs, "CANDIDATES_BASE", tmp_path / "candidate_outputs")
    monkeypatch.setattr(test_golden_slice, "TEMPLATES", ())


def replay_golden(workdir: Path, cassettes: Path, inner, mode: str):
    """Run the golden replay over a cassette panel; return ``(records, judges, root)``."""
    judges, roots = [], []

    def panel(root: Path) -> JudgeEnsemble:
        roots.append(root)
        judges.extend(cs.golden_panel(root, cassettes, inner, mode=mode))
        return JudgeEnsemble(judges)

    triage = load_triage_config(None)
    result = run_shadow_replay(
        workdir,
        live_scorer=MockNLIScorer(),
        mock_cfg=triage,
        live_cfg=triage,
        live_panel=panel,
    )
    (root,) = roots
    return result.shadow_records, judges, root


def total(judges, name: str) -> int:
    return sum(j.stats[name] for j in judges)


def mock_inner(spec, model):
    return lambda: MockJudge(spec.id, model)


def assert_clean(path: Path, root: Path, scratch: Path) -> None:
    """The write path's own checks on the exact bytes, plus large token counts (R32-03)."""
    text = path.read_text(encoding="utf-8")
    staged = scratch / path.stem
    staged.mkdir(parents=True)
    (staged / path.name).write_bytes(path.read_bytes())
    assert not cs.find_host_path(text, root), path.name
    assert cs.find_secrets(text, staged, root=root) == [], path.name
    doc = json.loads(text)
    doc["outcome"].update(input_tokens=999_999_999, output_tokens=999_999_999)
    assert scan(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False)) == [], path.name


def test_golden_records_identically_in_two_roots_and_replays_offline(monkeypatch, tmp_path):
    base = tmp_path / "candidate_outputs"
    runs = {}
    with monkeypatch.context() as patch:
        patch.setenv("HAKF_LIVE", "1")
        for name in ("a", "b"):
            cassettes = base / name / "cassettes"
            records, judges, root = replay_golden(tmp_path / name, cassettes, mock_inner, "record")
            files = sorted(cassettes.rglob("*.json"))
            assert total(judges, "refused_secret") == total(judges, "refused_host_path") == 0
            assert [r for j in judges for r in j.refusals] == []
            assert total(judges, "misses") == total(judges, "invalid") == 0
            assert total(judges, "recorded") + total(judges, "hits") == GOLDEN_CALLS
            assert total(judges, "recorded") == len(files) > 0
            for path in files:
                assert_clean(path, root, tmp_path / f"scan-{name}")
            ids = {p.relative_to(cassettes).as_posix() for p in files}
            runs[name] = (records, ids, root)
    assert runs["a"][2] != runs["b"][2]
    assert runs["a"][1] == runs["b"][1]
    ids = {Path(relpath).stem for relpath in runs["a"][1]}
    assert len(ids) == FULL_UNIQUE_IDS and cs.digest_of(ids) == FULL_IDS_DIGEST

    with socket.socket(socket.AF_INET) as probe, pytest.raises(NetworkBlocked):
        probe.connect(("192.0.2.1", 9))  # the socket guard is on
    calls = []

    def raising_inner(spec, model):
        def factory():
            calls.append(spec.id)
            raise AssertionError("replay built the inner judge")

        return factory

    cassettes = base / "a" / "cassettes"
    records, judges, _ = replay_golden(tmp_path / "c", cassettes, raising_inner, "replay")
    assert calls == []
    assert total(judges, "misses") == total(judges, "invalid") == 0
    assert total(judges, "hits") == len(records) == GOLDEN_CALLS
    shadow = [(r["step"], r["judge_id"], r["node_ref"], r["shadow"]) for r in records]
    assert shadow == [(r["step"], r["judge_id"], r["node_ref"], r["shadow"]) for r in runs["a"][0]]
    assert {r["shadow"]["outcome"] for r in records} == {"verdict"}

    # the digest the manifest binds covers exactly the key inputs that were recorded
    recorded = set()
    for path in cassettes.rglob("*.json"):
        doc = json.loads(path.read_text(encoding="utf-8"))
        fields = {k: doc[k] for k in ("judge_id", "model", "prompt_id")}
        recorded.add(cs._canonical(cs.key_payload(**fields, **doc["inputs"])))
    payloads = cs.golden_payloads(tmp_path / "d")
    assert len(payloads) == GOLDEN_CALLS and set(payloads) == recorded
    assert cs.digest_of(payloads) == FULL_CALLS_DIGEST
