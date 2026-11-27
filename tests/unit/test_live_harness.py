"""The live harness pieces, offline: route diff, shadow judge, outputs and the secret scan."""

import json
from pathlib import Path

import pytest

from hakf.core import canon as cg
from hakf.core.models import JudgeError, JudgeInvariants, JudgeVerdict, Node
from hakf.core.templates import TemplateRegistry
from hakf.curate.claims import decompose
from hakf.curate.nli import MockNLIScorer, pair_key
from hakf.curate.retrieval import HybridNodeIndex
from hakf.curate.triage import TriageConfig
from hakf.gates.judge import JudgeContext, JudgeEnsemble, MockJudge
from hakf.live.outputs import inside_repo, scan_for_secrets, write_json
from hakf.live.route_diff import diff_routes
from hakf.live.shadow import ShadowJudge, ShadowSink, shadow_ensemble
from tests.unit.test_provenance import SOURCE, node_data

REPO = Path(__file__).resolve().parents[2]


def good() -> Node:
    return Node.model_validate(node_data())


@pytest.fixture
def nodes():
    return [good()]


@pytest.fixture
def ctx():
    return JudgeContext(
        canon=TemplateRegistry.load(Path(cg.PACKAGED_CANON)), sources={"src:1": SOURCE}
    )


# ---- diff_routes ----


def test_diff_routes_one_forced_divergence_gives_one_diverged_row(nodes):
    text = good().sections["Context Projection"]
    (claim,) = decompose(text)[:1]
    cfg = TriageConfig()
    mock = MockNLIScorer()
    # a table that forces a contradiction for the claim against the node text
    index = HybridNodeIndex(nodes)
    (ref, _), *_ = index.search(claim.text, 1)
    index_text = index.texts[ref]
    forced = MockNLIScorer(table={pair_key(index_text, claim.text): [0.0, 0.0, 9.0]})
    rows = diff_routes(nodes, [text], mock, forced, cfg, cfg, "step_x")
    diverged = [r for r in rows if r["diverged"]]
    assert len(diverged) == 1 and diverged[0]["live_route"] == "CONTRADICTION"
    assert diverged[0]["claim_hash"] == pair_key(claim.text, "")
    assert all(r["step"] == "step_x" for r in rows)


def test_diff_routes_identical_scorers_never_diverge(nodes):
    cfg = TriageConfig()
    rows = diff_routes(nodes, ["Some claim here."], MockNLIScorer(), MockNLIScorer(), cfg, cfg, "s")
    assert rows and not any(r["diverged"] for r in rows)


# ---- ShadowJudge ----


class Fixed:
    def __init__(self, outcome, judge_id="judge:x", model="m"):
        self.outcome, self.judge_id, self.model = outcome, judge_id, model

    def evaluate(self, candidate, parent, context):
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


def _verdict(jid="judge:x"):
    return JudgeVerdict(
        judge_id=jid,
        model="m",
        verdict="CONFIDENT_ACCEPT",
        invariants=JudgeInvariants(
            canon_compliant=True,
            provenance_grounded=True,
            no_contradiction=True,
            template_complete=True,
        ),
        input_tokens=1,
        output_tokens=1,
        cost_usd=0.0,
        latency_ms=1,
    )


def test_shadow_judge_returns_the_primary_and_records_both(ctx):
    sink = ShadowSink()
    primary = _verdict()
    shadow = JudgeError(judge_id="judge:x", model="m", kind="other", detail="boom")
    judge = ShadowJudge(Fixed(primary), Fixed(shadow), sink, lambda: "step_t")
    assert judge.evaluate(good(), None, ctx) is primary
    (rec,) = sink.records
    assert rec["step"] == "step_t" and rec["node_ref"] == f"{good().id}@v{good().version}"
    assert rec["primary"]["outcome"] == "verdict" and rec["shadow"]["outcome"] == "error"
    assert rec["shadow"]["kind"] == "other" and rec["shadow"]["detail"] == "boom"


def test_shadow_judge_redacts_secrets_in_the_shadow_detail(ctx, monkeypatch):
    monkeypatch.setenv("FAKE_API_KEY", "abcd1234efgh5678")
    sink = ShadowSink()
    leak = JudgeError(
        judge_id="judge:x", model="m", kind="other", detail="auth failed for abcd1234efgh5678"
    )
    ShadowJudge(Fixed(_verdict()), Fixed(leak), sink, lambda: "s").evaluate(good(), None, ctx)
    text = json.dumps(sink.records)
    assert "abcd1234" not in text and "***" in text


def test_a_raising_shadow_is_recorded_not_raised(ctx):
    sink = ShadowSink()
    judge = ShadowJudge(Fixed(_verdict()), Fixed(RuntimeError("down")), sink, lambda: "s")
    assert isinstance(judge.evaluate(good(), None, ctx), JudgeVerdict)
    assert sink.records[0]["shadow"]["detail"] == "RuntimeError: down"


def test_shadow_ensemble_pairs_by_judge_id():
    sink = ShadowSink()
    a = JudgeEnsemble([MockJudge("judge:a", "m"), MockJudge("judge:b", "m")])
    b = JudgeEnsemble([MockJudge("judge:a", "n"), MockJudge("judge:b", "n")])
    assert [j.judge_id for j in shadow_ensemble(a, b, sink, lambda: "s").judges] == [
        "judge:a",
        "judge:b",
    ]
    with pytest.raises(ValueError):
        shadow_ensemble(a, JudgeEnsemble([MockJudge("judge:z", "n")]), sink, lambda: "s")


# ---- outputs ----


def test_write_json_sorts_keys(tmp_path):
    path = write_json(tmp_path / "run", "x.json", {"b": 1, "a": 2})
    assert path.read_text().index('"a"') < path.read_text().index('"b"')


def test_scan_for_secrets_names_files_and_never_the_value(tmp_path):
    secret = "zzSECRETvalue0123456789"
    env = {"MY_API_KEY": secret, "OTHER": "notasecretvalue99", "SHORT_TOKEN": "tiny"}
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "leaky.json").write_text(f'{{"x": "see {secret[4:16]} here"}}')
    (tmp_path / "clean.json").write_text('{"x": "nothing"}')
    hits = scan_for_secrets(tmp_path, env)
    assert hits == ["sub/leaky.json"]
    assert all(secret[4:12] not in h for h in hits)


def test_scan_for_secrets_ignores_short_values_and_other_names(tmp_path):
    (tmp_path / "f.json").write_text("tiny and notasecretvalue99")
    env = {"MY_API_KEY": "tiny", "OTHER": "notasecretvalue99"}
    assert scan_for_secrets(tmp_path, env) == []
    assert scan_for_secrets(tmp_path / "missing", env) == []


def test_inside_repo():
    assert inside_repo(REPO / "tests" / "x")
    assert inside_repo(REPO)
    assert not inside_repo(Path("/tmp/elsewhere/dev.jsonl"))
    assert not inside_repo(REPO.parent / "other")
    assert inside_repo(REPO / ".." / REPO.name / "tests")
