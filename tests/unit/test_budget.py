"""Judge metering: prices, the process-wide fail-closed budget, redaction and validate."""

import re
import sys
import types
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

import hakf.cli as cli
from hakf.core import canon as cg
from hakf.core.models import JudgeError, JudgeVerdict, Node
from hakf.core.templates import TemplateRegistry
from hakf.defaults import JUDGE_DEFAULTS, JUDGE_MODEL_SONNET
from hakf.gates.budget import (
    DETAIL_BUDGET_EXCEEDED,
    DETAIL_UNPRICED_MODEL,
    DETAIL_UNVERIFIED_PRICE,
    DETAIL_USAGE_UNAVAILABLE,
    BudgetConfigError,
    BudgetMeter,
    Price,
    PriceConfigError,
    PriceTable,
    get_budget_meter,
    load_prices,
    redact,
    reset_budget_meter,
)
from hakf.gates.judge import JudgeContext
from hakf.gates.judge_config import JudgeConfig, build_ensemble
from hakf.gates.judge_dspy import DspyJudge
from tests.unit.test_provenance import SOURCE, node_data

SRC = Path(__file__).resolve().parents[2] / "src" / "hakf"
CONFIG = Path(__file__).resolve().parents[2] / "config"
MODEL = JUDGE_MODEL_SONNET
PRICED = PriceTable({MODEL: Price(input=3.0, output=15.0, unverified=False)})


class Stub:
    """A stand-in ``dspy`` that records LM kwargs and returns scripted outputs."""

    def __init__(self):
        self.lm_calls: list[tuple[str, dict]] = []
        self.contexts: list[dict] = []
        self.script: list = []

    def module(self):
        stub = self
        mod = types.ModuleType("dspy")

        class Signature:
            @classmethod
            def with_instructions(cls, text):
                return cls

        mod.Signature = Signature
        mod.InputField = mod.OutputField = lambda **kw: None

        class Predict:
            def __init__(self, sig):
                pass

            def __call__(self, **kw):
                item = stub.script.pop(0)
                if isinstance(item, BaseException):
                    raise item
                return item

        class LM:
            def __init__(self, name, **kw):
                stub.lm_calls.append((name, kw))

        class context:  # noqa: N801 - mirrors dspy.context
            def __init__(self, **kw):
                stub.contexts.append(kw)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        mod.Predict, mod.LM, mod.context = Predict, LM, context
        return mod


class Out:
    def __init__(self, usage=None, verdict="CONFIDENT_ACCEPT", **kw):
        self.verdict = verdict
        self.canon_compliant = self.provenance_grounded = True
        self.no_contradiction = self.template_complete = True
        self._usage = usage
        self.__dict__.update(kw)

    def get_lm_usage(self):
        if self._usage == "boom":
            raise RuntimeError("no usage")
        return self._usage


def usage(i=1000, o=200):
    return {"anthropic/m": {"prompt_tokens": i, "completion_tokens": o}}


@pytest.fixture
def stub(monkeypatch):
    s = Stub()
    monkeypatch.setitem(sys.modules, "dspy", s.module())
    reset_budget_meter()
    yield s
    reset_budget_meter()


@pytest.fixture
def ctx():
    return JudgeContext(
        canon=TemplateRegistry.load(Path(cg.PACKAGED_CANON)), sources={"src:1": SOURCE}
    )


def cand() -> Node:
    return Node.model_validate(node_data())


def judge(meter, prices=PRICED, env=None, **kw):
    return DspyJudge(
        "judge:t", "ContradictionCritic", MODEL, prices=prices, meter=meter, env=env or {}, **kw
    )


# ---- cost arithmetic (US-206) ----


def test_cost_on_verdict_and_in_meter(stub, ctx):
    meter = BudgetMeter(5)
    stub.script = [Out(usage())]
    out = judge(meter).evaluate(cand(), None, ctx)
    assert isinstance(out, JudgeVerdict)
    assert (out.input_tokens, out.output_tokens, out.cost_usd) == (1000, 200, 0.006)
    assert meter.spent == 0.006
    rep = meter.report()
    assert rep["calls"] == 1 and rep["cap_usd"] == 5.0 and rep["charges"][0]["estimated"] is False


# ---- every started call is charged (US-219) ----


def test_parse_failure_is_charged(stub, ctx):
    meter = BudgetMeter(5)
    stub.script = [Out(usage(), verdict="MAYBE")]
    out = judge(meter).evaluate(cand(), None, ctx)
    assert isinstance(out, JudgeError) and out.kind == "parse_failure"
    assert meter.spent == 0.006


@pytest.mark.parametrize("missing", [None, {}, "boom"])
def test_missing_usage_charges_the_ceiling(stub, ctx, missing):
    meter = BudgetMeter(5)
    stub.script = [Out(missing)]
    out = judge(meter, max_tokens=500).evaluate(cand(), None, ctx)
    assert isinstance(out, JudgeError) and out.detail == DETAIL_USAGE_UNAVAILABLE
    charge = meter.report()["charges"][0]
    assert charge["estimated"] is True and charge["output_tokens"] == 500
    assert charge["input_tokens"] > 0 and meter.spent > 0


def test_a_raising_predict_is_charged_at_the_ceiling(stub, ctx):
    meter = BudgetMeter(5)
    stub.script = [RuntimeError("provider down")]
    out = judge(meter).evaluate(cand(), None, ctx)
    assert isinstance(out, JudgeError) and out.kind == "other"
    assert meter.spent > 0 and meter.report()["charges"][0]["estimated"] is True


def test_a_timeout_is_charged_too(stub, ctx):
    meter = BudgetMeter(5)
    stub.script = [TimeoutError("slow")]
    out = judge(meter).evaluate(cand(), None, ctx)
    assert out.kind == "timeout" and meter.spent > 0


# ---- the cap (US-208, R203) ----


def test_cap_refuses_the_third_call_with_no_lm(stub, ctx):
    meter = BudgetMeter(0.01)
    stub.script = [Out(usage()), Out(usage())]
    j = judge(meter)
    assert isinstance(j.evaluate(cand(), None, ctx), JudgeVerdict)
    assert isinstance(j.evaluate(cand(), None, ctx), JudgeVerdict)  # 0.006 < 0.01: allowed
    built = len(stub.lm_calls)
    third = j.evaluate(cand(), None, ctx)
    assert isinstance(third, JudgeError) and third.detail == DETAIL_BUDGET_EXCEEDED
    assert len(stub.lm_calls) == built and meter.spent == 0.012


def test_ensemble_escalates_when_over_cap(stub, ctx):
    cfg = JudgeConfig.model_validate({"backend": "dspy", "judges": JUDGE_DEFAULTS})
    prices = PriceTable(
        {d["model"]: Price(input=3, output=15, unverified=False) for d in JUDGE_DEFAULTS}
    )
    meter = BudgetMeter(0.001)
    meter.charge("x", "m", 1, 1, 0.01, estimated=False, outcome="ok")
    result = build_ensemble(cfg, env={}, prices=prices, meter=meter).run(cand(), None, ctx)
    assert result.verdict == "ESCALATE_TO_HUMAN"
    assert stub.lm_calls == []


def test_two_ensembles_share_the_process_meter(stub, ctx, monkeypatch):
    monkeypatch.delenv("HAKF_LIVE_MAX_USD", raising=False)
    cfg = JudgeConfig.model_validate({"backend": "dspy", "judges": JUDGE_DEFAULTS[:1]})
    a = build_ensemble(cfg, env={}, prices=PRICED)
    b = build_ensemble(cfg, env={}, prices=PRICED)
    stub.script = [Out(usage()), Out(usage())]
    a.run(cand(), None, ctx)
    b.run(cand(), None, ctx)
    assert get_budget_meter().spent == 0.012


@pytest.mark.parametrize(
    "bad", ["abc", "nan", "inf", "0", "-1", float("nan"), 0, True, None.__class__]
)
def test_bad_caps_raise(bad):
    with pytest.raises(BudgetConfigError):
        BudgetMeter(bad)


def test_cap_sources(monkeypatch, tmp_path):
    monkeypatch.delenv("HAKF_LIVE_MAX_USD", raising=False)
    reset_budget_meter()
    assert get_budget_meter().cap_usd == 5.0
    reset_budget_meter()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "judges.yaml").write_text("budget_usd: 2.5\njudges: []\n")
    assert get_budget_meter(tmp_path).cap_usd == 2.5
    reset_budget_meter()
    monkeypatch.setenv("HAKF_LIVE_MAX_USD", "nan")
    with pytest.raises(BudgetConfigError):
        get_budget_meter(tmp_path)
    reset_budget_meter()


# ---- refusals before spend (US-207) ----


def test_unpriced_and_unverified_are_refused_without_an_lm(stub, ctx):
    meter = BudgetMeter(5)
    out = judge(meter, prices=PriceTable()).evaluate(cand(), None, ctx)
    assert out.detail == DETAIL_UNPRICED_MODEL
    unverified = PriceTable({MODEL: Price(input=3, output=15, unverified=True)})
    out = judge(meter, prices=unverified).evaluate(cand(), None, ctx)
    assert out.detail == DETAIL_UNVERIFIED_PRICE
    assert stub.lm_calls == [] and meter.spent == 0


def test_accept_env_admits_unverified_prices(stub, ctx):
    unverified = PriceTable({MODEL: Price(input=3, output=15, unverified=True)})
    stub.script = [Out(usage())]
    out = judge(
        BudgetMeter(5), prices=unverified, env={"HAKF_ACCEPT_UNVERIFIED_PRICES": "1"}
    ).evaluate(cand(), None, ctx)
    assert isinstance(out, JudgeVerdict)


# ---- LM kwargs (US-226) ----


def test_lm_is_uncached_bounded_and_tracks_usage(stub, ctx):
    stub.script = [Out(usage())]
    judge(BudgetMeter(5), max_tokens=321).evaluate(cand(), None, ctx)
    name, kw = stub.lm_calls[0]
    assert name == "anthropic/" + MODEL and kw == {"cache": False, "max_tokens": 321}
    assert stub.contexts[0]["track_usage"] is True


# ---- redaction (R216) ----


def test_a_planted_key_is_redacted_from_detail(stub, ctx):
    secret = "sk-ant-ABCDEFGH12345678"
    env = {"ANTHROPIC_API_KEY": "zzTOPSECRETVALUE99"}
    stub.script = [RuntimeError(f"auth failed {secret} and zzTOPSECRETVALUE99 " + "x" * 400)]
    out = judge(BudgetMeter(5), env=env).evaluate(cand(), None, ctx)
    assert "ABCDEFGH" not in out.detail and "TOPSECRET" not in out.detail
    assert "sk-***" in out.detail and len(out.detail) <= 300


def test_redact_masks_partial_env_substrings():
    assert "SECRETVALU" not in redact("leak: SECRETVALU", {"MY_TOKEN": "xxSECRETVALUEyy"})


# ---- prices.yaml (R221) ----


def _write_placeholder_prices(root: Path) -> None:
    entry = {"input": 0.0, "output": 0.0, "source": None, "as_of": None, "unverified": True}
    models = {d["model"]: dict(entry) for d in JUDGE_DEFAULTS}
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "prices.yaml").write_text(yaml.safe_dump({"models": models}))


def test_shipped_prices_load_and_cover_the_default_judge_models():
    table = load_prices(CONFIG.parent)
    assert table.models() == sorted(d["model"] for d in JUDGE_DEFAULTS)


def test_placeholder_prices_load_as_unverified_zeros(tmp_path):
    _write_placeholder_prices(tmp_path)
    table = load_prices(tmp_path)
    assert table.models() == sorted(d["model"] for d in JUDGE_DEFAULTS)
    for m in table.models():
        p = table.price(m)
        assert (p.input, p.output, p.source, p.as_of, p.unverified) == (0.0, 0.0, None, None, True)


def test_missing_prices_is_an_empty_table(tmp_path):
    assert load_prices(tmp_path).models() == []


def test_invalid_prices_raise(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "prices.yaml").write_text("models: {m: {input: -1, output: 0}}\n")
    with pytest.raises(PriceConfigError):
        load_prices(tmp_path)


def test_no_price_literal_in_src():
    pat = re.compile(r"(input|output)\s*[=:]\s*\d+\.\d+")
    offenders = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if p.name != "budget.py" and pat.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == []


# ---- hakf validate ----

runner = CliRunner()


def _inst(tmp_path, backend, models=None, prices=None):
    from tests.unit.test_git_store import open_store

    open_store(tmp_path)
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "judges.yaml").write_text(
        yaml.safe_dump({"backend": backend, "judges": JUDGE_DEFAULTS})
    )
    if prices is not None:
        (tmp_path / "config" / "prices.yaml").write_text(yaml.safe_dump({"models": prices}))
    return tmp_path


def _validate(root):
    return runner.invoke(cli.app, ["validate", "--root", str(root)])


def test_validate_fails_dspy_models_with_no_price(tmp_path):
    out = _validate(_inst(tmp_path, "dspy"))
    assert "FAIL config/prices.yaml" in out.output and MODEL in out.output


def test_validate_warns_on_unverified_prices(tmp_path):
    # R230: a positive but unverified price warns; a zero placeholder now FAILs (test_judges.py).
    prices = {d["model"]: {"input": 1, "output": 1, "unverified": True} for d in JUDGE_DEFAULTS}
    out = _validate(_inst(tmp_path, "dspy", prices=prices))
    assert "ok   config/prices.yaml" in out.output and "WARN" in out.output


def test_validate_env_override_model_without_price_fails(tmp_path, monkeypatch):
    prices = {d["model"]: {"input": 1, "output": 1, "unverified": False} for d in JUDGE_DEFAULTS}
    monkeypatch.setenv("HAKF_JUDGE_MODEL__SCHEMA_AUDITOR", "other-model")
    out = _validate(_inst(tmp_path, "dspy", prices=prices))
    assert "FAIL config/prices.yaml" in out.output and "other-model" in out.output


def test_validate_mock_backend_skips_the_price_check(tmp_path):
    out = _validate(_inst(tmp_path, "mock"))
    assert "ok   config/prices.yaml" in out.output and "WARN" not in out.output
