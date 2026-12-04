"""The record test's pure helpers (OPR.0.3.2.6, US-340), offline: no dspy, no key, no network.

Cassettes are recorded with a mock inner judge into ``tmp_path`` only.
"""

import json
from pathlib import Path

import pytest

from evals import cassette as cs
from hakf.core import canon as cg
from hakf.core.models import Node
from hakf.core.templates import TemplateRegistry
from hakf.gates.judge import JudgeContext, MockJudge
from tests.live import test_record_cassettes as rec
from tests.live.conftest import CANDIDATES, CANDIDATES_V032
from tests.unit.test_provenance import SOURCE, node_data

JUDGE_ID, MODEL, PROMPT = "judge:auditor", "claude-sonnet-5-5", "p" * 64
ZERO = dict.fromkeys(rec.COUNTS, 0)


@pytest.fixture
def prior(monkeypatch, tmp_path):
    """A prior run with two recorded cassettes; returns ``(run_dir, calls, root)``."""
    monkeypatch.setattr(cs, "CANDIDATES_BASE", tmp_path / "candidate_outputs")
    monkeypatch.setenv("HAKF_LIVE", "1")
    run = tmp_path / "candidate_outputs" / "earlier"
    root = tmp_path / "instance"
    judge = cs.CassetteJudge(
        JUDGE_ID,
        MODEL,
        PROMPT,
        run / "cassettes",
        inner=lambda: MockJudge(JUDGE_ID, MODEL),
        mode="record",
        root=root,
    )
    context = JudgeContext(
        canon=TemplateRegistry.load(Path(cg.PACKAGED_CANON)), sources={"src:1": SOURCE}
    )
    calls = []
    base = Node.model_validate(node_data())
    for version in (1, 2):
        node = base.model_copy(update={"version": version})
        cid, _ = judge.request(node, None, context)
        judge.evaluate(node, None, context)
        calls.append(rec.Call(JUDGE_ID, MODEL, PROMPT, cid))
    assert judge.stats["recorded"] == 2
    return run, calls, root


def test_plan_calls_keeps_repeats_and_derives_the_cassette_id():
    fields = {"judge_id": JUDGE_ID, "model": MODEL, "prompt_id": PROMPT}
    inputs = {"candidate": "c", "parent": "null", "findings": "{}"}
    payload = cs._canonical(cs.key_payload(**fields, **inputs))
    calls = rec.plan_calls([payload, payload])
    assert calls == [rec.Call(**fields, cassette_id=cs.cassette_id(**fields, **inputs))] * 2


def test_v032_runs_have_their_own_directory_and_t4_keeps_its_default():
    assert CANDIDATES_V032 == cs.CANDIDATES_BASE / cs.VERSION_DIR
    assert CANDIDATES.name == "v0.2.0"


def test_copy_prior_takes_only_planned_cassettes_that_load(prior, tmp_path):
    run, calls, root = prior
    unplanned = tmp_path / "all"
    assert rec.copy_prior(calls[:1], run / "cassettes", unplanned, root) == [calls[0].cassette_id]
    assert [p.stem for p in unplanned.rglob("*.json")] == [calls[0].cassette_id]

    bad = run / "cassettes" / cs.judge_slug(JUDGE_ID) / f"{calls[1].cassette_id}.json"
    document = json.loads(bad.read_text(encoding="utf-8"))
    document["inputs"]["candidate"] += " edited"
    bad.write_text(json.dumps(document), encoding="utf-8")
    missing = rec.Call(JUDGE_ID, MODEL, PROMPT, "0" * 64)
    target = tmp_path / "next"
    copied = rec.copy_prior([*calls, calls[0], missing], run / "cassettes", target, root)
    assert copied == [calls[0].cassette_id]
    (only,) = target.rglob("*.json")
    source = run / "cassettes" / only.relative_to(target)
    assert only.read_bytes() == source.read_bytes()


def test_prior_run_dir_accepts_one_existing_run_id(prior):
    run, _, _ = prior
    assert rec.prior_run_dir(run.parent, "earlier") == run
    for bad in ("", ".", "..", "a/b", str(run), "absent"):
        with pytest.raises(ValueError, match=rec.ENV_PRIOR):
            rec.prior_run_dir(run.parent, bad)


def test_chain_spend_adds_the_prior_chain(tmp_path):
    assert rec.chain_spend(0.25, None) == 0.25
    (tmp_path / "cost.json").write_text('{"run_usd": 0.1, "chain_usd": 1.5}', encoding="utf-8")
    assert rec.chain_spend(0.25, tmp_path) == 1.75


@pytest.mark.parametrize(
    "text",
    [None, "not json", "[]", "{}", '{"chain_usd": "1"}', '{"chain_usd": -1}',
     '{"chain_usd": NaN}', '{"chain_usd": true}'],
)  # fmt: skip
def test_unknown_prior_spend_is_refused_not_counted_as_zero(tmp_path, text):
    if text is not None:
        (tmp_path / "cost.json").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="chain_usd"):
        rec.chain_spend(0.0, tmp_path)


def test_completeness():
    done = {**ZERO, "recorded": 24, "hits": 6}
    assert rec.completeness(30, done, [], []) == []
    assert rec.completeness(30, {**done, "hits": 5}, [], [])
    assert rec.completeness(30, {**done, "misses": 1}, [], [])
    assert rec.completeness(30, done, [{"kind": "other"}], [])
    assert rec.completeness(30, done, [], [{"reason": "host_path"}])
    assert rec.totals([]) == ZERO


def test_preflight_names_every_problem_and_reads_no_secret_value():
    class NamesOnly(dict):
        def __getitem__(self, name):
            assert name != "ANTHROPIC_API_KEY", "the key's value was read"
            return super().__getitem__(name)

        def get(self, name, default=None):
            assert name != "ANTHROPIC_API_KEY", "the key's value was read"
            return super().get(name, default)

    good = NamesOnly(HAKF_CASSETTE_MODE="record", ANTHROPIC_API_KEY="unused")
    assert rec.preflight(good, "abc", list) == []
    bad = NamesOnly(HAKF_JUDGE_MODEL__AUDITOR="other")
    problems = rec.preflight(bad, None, lambda: ["claude-x: non-positive price"])
    for needle in ("must be record", "HAKF_JUDGE_MODEL__AUDITOR", "ANTHROPIC_API_KEY", "git sha"):
        assert any(needle in p for p in problems), needle
    assert problems[-1] == "claude-x: non-positive price"
