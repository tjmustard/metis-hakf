"""MockJudge, JudgeEnsemble, judge config and the DSPy adapter seam."""

import re
import sys
from pathlib import Path

import pytest

from hakf.core import canon as cg
from hakf.core.models import JudgeError, JudgeInvariants, JudgeVerdict, Node
from hakf.core.templates import TemplateRegistry
from hakf.curate.triage import Route, RouteLabel
from hakf.defaults import JUDGE_DEFAULTS
from hakf.errors import MissingExtra
from hakf.gates.judge import JudgeContext, JudgeEnsemble, MockJudge
from hakf.gates.judge_config import (
    JudgeConfig,
    JudgeConfigError,
    build_ensemble,
    default_config,
    env_name,
    load_config,
)
from tests.unit.test_provenance import SOURCE, node_data

SRC = Path(__file__).resolve().parents[2] / "src" / "hakf"


@pytest.fixture(scope="module")
def reg():
    return TemplateRegistry.load(Path(cg.PACKAGED_CANON))


@pytest.fixture
def ctx(reg):
    return JudgeContext(canon=reg, sources={"src:1": SOURCE})


def good() -> Node:
    return Node.model_validate(node_data())


def verdict(name="CONFIDENT_ACCEPT", jid="judge:x", **inv) -> JudgeVerdict:
    flags = (
        dict(
            canon_compliant=True,
            provenance_grounded=True,
            no_contradiction=True,
            template_complete=True,
        )
        | inv
    )
    return JudgeVerdict(
        judge_id=jid,
        model="m",
        verdict=name,
        invariants=JudgeInvariants(**flags),
        input_tokens=3,
        output_tokens=2,
        cost_usd=0.5,
        latency_ms=7,
    )


def err(jid="judge:x") -> JudgeError:
    return JudgeError(judge_id=jid, model="m", kind="timeout", detail="slow")


def panel(*outcomes):
    return JudgeEnsemble(
        [MockJudge(f"judge:j{i}", "m", {"node:chem:reactor@v1": o}) for i, o in enumerate(outcomes)]
    )


def test_mock_accepts_a_good_node(ctx):
    res = JudgeEnsemble([MockJudge("judge:a", "m"), MockJudge("judge:b", "m")]).run(
        good(), None, ctx
    )
    assert res.verdict == "CONFIDENT_ACCEPT" and res.unanimous
    assert res.cost_usd == 0 and res.input_tokens == 0 and res.latency_ms == 0


def test_mock_rejects_each_failed_invariant(ctx, reg):
    bad_enum = Node.model_validate(node_data(decay_rate="nope"))
    bad_prov = Node.model_validate(node_data(provenance=[]))
    contra = [Route(RouteLabel.CONTRADICTION, "node:chem:other@v1", "nli")]
    for node, c in [
        (bad_enum, ctx),
        (bad_prov, ctx),
        (good(), JudgeContext(canon=reg, triage_routes=contra)),
    ]:
        assert MockJudge("judge:a", "m").evaluate(node, None, c).verdict == "REJECT"


def test_superseding_candidate_may_contradict(reg):
    node = Node.model_validate(
        node_data(version=2, supersedes_version=1, supersedes_dimension="context")
    )
    c = JudgeContext(canon=reg, triage_routes=[Route(RouteLabel.CONTRADICTION, "x@v1", "nli")])
    assert MockJudge("judge:a", "m").evaluate(node, None, c).verdict == "CONFIDENT_ACCEPT"


@pytest.mark.parametrize(
    ("outcomes", "expected", "unanimous"),
    [
        ([verdict(), verdict("REJECT"), err()], "REJECT", False),
        ([verdict(), verdict("ESCALATE_TO_HUMAN")], "ESCALATE_TO_HUMAN", False),
        ([verdict(), err()], "ESCALATE_TO_HUMAN", False),
        ([verdict(), verdict()], "CONFIDENT_ACCEPT", True),
    ],
)
def test_aggregation_table(ctx, outcomes, expected, unanimous):
    res = panel(*outcomes).run(good(), None, ctx)
    assert res.verdict == expected and res.unanimous is unanimous


def test_single_judge_error_escalates_and_is_recorded(ctx):
    res = panel(err()).run(good(), None, ctx)
    assert res.verdict == "ESCALATE_TO_HUMAN" and isinstance(res.outcomes[0], JudgeError)


def test_raising_judge_fails_closed(ctx):
    class Boom:
        judge_id, model = "judge:boom", "m"

        def evaluate(self, *a):
            raise RuntimeError("x")

    res = JudgeEnsemble([Boom()]).run(good(), None, ctx)
    assert res.verdict == "ESCALATE_TO_HUMAN" and res.outcomes[0].kind == "other"


def test_empty_panel_escalates(ctx):
    assert JudgeEnsemble([]).run(good(), None, ctx).verdict == "ESCALATE_TO_HUMAN"


def test_totals_are_summed(ctx):
    res = panel(verdict(), verdict()).run(good(), None, ctx)
    assert (res.input_tokens, res.output_tokens, res.cost_usd, res.latency_ms) == (6, 4, 1.0, 14)


def test_judge_cannot_override_deterministic_false(ctx):
    incomplete = Node.model_validate(node_data(sections={}))
    lie = verdict(template_complete=True)
    res = JudgeEnsemble([MockJudge("judge:a", "m", {"node:chem:reactor@v1": lie})]).run(
        incomplete, None, ctx
    )
    assert res.verdict == "REJECT"
    assert res.outcomes[0].invariants.template_complete is False


def test_judge_cannot_claim_grounding_without_provenance(ctx):
    ungrounded = Node.model_validate(node_data(provenance=[]))
    res = panel(verdict(provenance_grounded=True)).run(ungrounded, None, ctx)
    assert res.verdict == "REJECT"


def test_parent_vs_candidate_deterministic_regression(ctx):
    parent = good()
    candidate = Node.model_validate(node_data(version=2, provenance=[]))
    res = JudgeEnsemble([MockJudge("judge:a", "m")]).run(candidate, parent, ctx)
    assert res.verdict != "CONFIDENT_ACCEPT"
    assert "provenance_grounded" in res.regressions and res.pairwise_ok is False


def test_parent_vs_candidate_judge_invariant_regression_escalates(ctx):
    parent, cand = good(), Node.model_validate(node_data(version=2))
    jud = MockJudge(
        "judge:a",
        "m",
        {
            "node:chem:reactor@v1": verdict(),
            "node:chem:reactor@v2": verdict(no_contradiction=False),
        },
    )
    res = JudgeEnsemble([jud]).run(cand, parent, ctx)
    assert res.verdict == "ESCALATE_TO_HUMAN" and res.regressions == ["no_contradiction"]


def test_judge_self_reported_false_cannot_confident_accept(ctx):
    incomplete = Node.model_validate(node_data(sections={}))
    for flag in ("template_complete", "provenance_grounded"):
        node = (
            incomplete
            if flag == "template_complete"
            else Node.model_validate(node_data(provenance=[]))
        )
        res = panel(verdict("CONFIDENT_ACCEPT", **{flag: False})).run(node, None, ctx)
        assert res.verdict == "REJECT" and not res.unanimous
        assert res.outcomes[0].verdict == "REJECT"


class SpyJudge:
    judge_id, model = "judge:spy", "m"

    def __init__(self):
        self.parents = []

    def evaluate(self, candidate, parent, context):
        self.parents.append((candidate.version, parent))
        return verdict()


def test_judge_receives_the_parent(ctx):
    spy, parent = SpyJudge(), good()
    JudgeEnsemble([spy]).run(Node.model_validate(node_data(version=2)), parent, ctx)
    assert spy.parents[0] == (2, parent)


def test_parent_given_and_no_regression_accepts(ctx):
    res = JudgeEnsemble([MockJudge("judge:a", "m")]).run(
        Node.model_validate(node_data(version=2)), good(), ctx
    )
    assert res.verdict == "CONFIDENT_ACCEPT" and res.pairwise_ok is True


# ---- config ----


def test_env_name():
    assert env_name("judge:schema-auditor") == "HAKF_JUDGE_MODEL__SCHEMA_AUDITOR"


def models(ens):
    return {j.judge_id: j.model for j in ens.judges}


def test_default_models_come_from_defaults():
    got = models(build_ensemble(default_config(), env={}))
    assert got == {d["id"]: d["model"] for d in JUDGE_DEFAULTS}


def test_env_override_sets_recorded_model(ctx):
    ens = build_ensemble(default_config(), env={"HAKF_JUDGE_MODEL__SCHEMA_AUDITOR": "x"})
    res = ens.run(good(), None, ctx)
    by_id = {o.judge_id: o.model for o in res.outcomes}
    assert by_id["judge:schema-auditor"] == "x"
    assert by_id["judge:contradiction-critic"] != "x"


def test_yaml_changes_model_without_code_change(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "judges.yaml").write_text(
        "backend: mock\njudges:\n"
        "  - {id: 'judge:a', persona: ContradictionCritic, model: from-yaml}\n"
        "  - {id: 'judge:b', persona: ContradictionCritic}\n"
    )
    cfg = load_config(tmp_path)
    got = models(build_ensemble(cfg, env={"HAKF_JUDGE_MODEL__A": "from-env"}))
    assert got["judge:a"] == "from-env"
    assert models(build_ensemble(cfg, env={}))["judge:a"] == "from-yaml"
    assert models(build_ensemble(cfg, env={}))["judge:b"] in {d["model"] for d in JUDGE_DEFAULTS}


@pytest.mark.parametrize(
    "body",
    [
        "backend: mock\njudges: [{id: 'judge:a', persona: ContradictionCritic},"
        " {id: 'judge:a', persona: ContradictionCritic}]",
        "backend: mock\njudges: [{id: 'judge:a', persona: Nobody}]",
        "backend: gpu\njudges: [{id: 'judge:a', persona: ContradictionCritic}]",
        "backend: mock\njudges: [{id: 'a', persona: ContradictionCritic}]",
    ],
)
def test_config_validation(tmp_path, body):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "judges.yaml").write_text(body)
    with pytest.raises(JudgeConfigError):
        load_config(tmp_path)


def test_missing_config_gives_defaults(tmp_path):
    assert load_config(tmp_path) == default_config()


# ---- dspy seam and the no-literal rule ----


def test_dspy_backend_without_dspy_raises_missing_extra(monkeypatch):
    monkeypatch.setitem(sys.modules, "dspy", None)  # makes `import dspy` raise ImportError
    cfg = JudgeConfig.model_validate({"backend": "dspy", "judges": JUDGE_DEFAULTS})
    with pytest.raises(MissingExtra) as info:
        build_ensemble(cfg, env={})
    assert info.value.extra == "judge"


def test_core_does_not_import_dspy_at_module_import():
    import subprocess

    code = "import sys, hakf.gates.judge_config; assert 'dspy' not in sys.modules"
    subprocess.run(
        [sys.executable, "-I", "-c", code], check=True, env={"PYTHONPATH": str(SRC.parent)}
    )


def test_no_model_literal_outside_defaults():
    offenders = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if p.name != "defaults.py" and re.search(r"claude-", p.read_text(encoding="utf-8"))
    ]
    assert offenders == []


# ---- R230: a non-positive price is no price (fail closed, before spend) ----


def _dspy_judge(meter, prices, env):
    from hakf.gates.judge_dspy import DspyJudge

    return DspyJudge("judge:t", "ContradictionCritic", "m", prices=prices, meter=meter, env=env)


def _table(**kw):
    from hakf.gates.budget import Price, PriceTable

    return PriceTable({"m": Price(**kw)})


@pytest.fixture
def dspy_stub(monkeypatch):
    from tests.unit.test_budget import Stub

    s = Stub()
    monkeypatch.setitem(sys.modules, "dspy", s.module())
    return s


@pytest.mark.parametrize(("inp", "out"), [(0.0, 0.0), (0.0, 15.0), (3.0, 0.0), (3.0, -1.0)])
def test_non_positive_price_is_refused_even_with_the_override(ctx, dspy_stub, inp, out):
    from hakf.gates.budget import (
        DETAIL_UNPRICED_MODEL,
        ENV_ACCEPT_UNVERIFIED,
        BudgetMeter,
        Price,
        PriceTable,
    )

    meter = BudgetMeter(5)
    # model_construct: the loader bars a negative price, but the judge must not rely on that
    price = Price.model_construct(input=inp, output=out, source="x", as_of="y", unverified=False)
    j = _dspy_judge(meter, PriceTable({"m": price}), {ENV_ACCEPT_UNVERIFIED: "1"})
    got = j.evaluate(good(), None, ctx)
    assert isinstance(got, JudgeError) and got.detail == DETAIL_UNPRICED_MODEL
    assert meter.spent == 0 and meter.report()["calls"] == 0
    assert dspy_stub.lm_calls == []


def test_negative_usage_charges_the_ceiling(ctx, dspy_stub):
    from hakf.gates.budget import BudgetMeter
    from tests.unit.test_budget import Out

    meter = BudgetMeter(5)
    dspy_stub.script = [
        Out({"m": {"prompt_tokens": -5, "completion_tokens": 10}}),
    ]
    j = _dspy_judge(meter, _table(input=3.0, output=15.0, unverified=False), {})
    got = j.evaluate(good(), None, ctx)
    assert isinstance(got, JudgeError)
    charge = meter.report()["charges"][0]
    assert charge["estimated"] is True and charge["input_tokens"] > 0 and meter.spent > 0
