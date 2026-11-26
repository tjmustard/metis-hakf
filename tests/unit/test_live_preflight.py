"""The pre-spend preflight against stubs (R208) and the price gate (R230)."""

import types

from hakf.defaults import JUDGE_DEFAULTS
from hakf.gates.budget import Price, PriceTable
from hakf.live.preflight import check_cross_encoder, check_dspy, check_prices


def _encoder(*names):
    """A stub CrossEncoder whose __init__ names exactly ``names``."""
    ns = {}
    exec(f"def __init__(self, model_name, {', '.join(n + '=None' for n in names)}): pass", ns)  # noqa: S102
    return type("CrossEncoder", (), {"__init__": ns["__init__"]})


ALL = ("token", "local_files_only", "revision", "trust_remote_code", "device", "max_length")


def test_cross_encoder_with_every_kwarg_has_no_mismatch():
    assert check_cross_encoder(_encoder(*ALL)) == []


def test_cross_encoder_missing_token_names_it():
    got = check_cross_encoder(_encoder(*[n for n in ALL if n != "token"]))
    assert got == ["CrossEncoder.__init__ lacks token"]


def test_cross_encoder_kwargs_catch_all_is_flagged():
    class Loose:
        def __init__(self, model_name, **kwargs):
            pass

    assert len(check_cross_encoder(Loose)) == len(ALL)


def test_cross_encoder_unimportable_reports_not_raises(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    (msg,) = check_cross_encoder()
    assert msg.startswith("CrossEncoder unavailable")


def _dspy(lm_kwargs, usage=True):
    ns = {}
    exec(f"def __init__(self, model, {', '.join(k + '=None' for k in lm_kwargs)}): pass", ns)  # noqa: S102
    mod = types.ModuleType("dspy")
    mod.LM = type("LM", (), {"__init__": ns["__init__"]})
    mod.Prediction = type("Prediction", (), {"get_lm_usage": lambda self: {}} if usage else {})
    return mod


def test_dspy_with_cache_max_tokens_and_usage_has_no_mismatch():
    assert check_dspy(_dspy(("cache", "max_tokens"))) == []


def test_dspy_missing_pieces_are_named():
    assert check_dspy(_dspy(("max_tokens",))) == ["dspy.LM lacks cache"]
    assert check_dspy(_dspy(("cache", "max_tokens"), usage=False))[0].startswith(
        "dspy has no usage path"
    )


def _routing_dspy(lm_init):
    """A stub dspy whose ``LM.__init__`` is ``lm_init``."""
    mod = types.ModuleType("dspy")
    mod.LM = type("LM", (), {"__init__": lm_init})
    mod.Prediction = type("Prediction", (), {"get_lm_usage": lambda self: {}})
    return mod


def test_dspy_native_anthropic_route_imports_nothing_has_no_mismatch():
    assert check_dspy(_routing_dspy(lambda self, model, cache=None, max_tokens=None: None)) == []


def test_dspy_anthropic_route_needing_litellm_is_named(monkeypatch):
    import sys

    monkeypatch.delitem(sys.modules, "litellm", raising=False)

    def init(self, model, cache=None, max_tokens=None):
        sys.modules["litellm"] = types.ModuleType("litellm")

    try:
        assert check_dspy(_routing_dspy(init)) == ["anthropic/ route needs litellm"]
    finally:
        sys.modules.pop("litellm", None)


def test_dspy_anthropic_route_needing_the_sdk_is_named(monkeypatch):
    import sys

    monkeypatch.delitem(sys.modules, "anthropic", raising=False)

    def init(self, model, cache=None, max_tokens=None):
        sys.modules["anthropic"] = types.ModuleType("anthropic")

    try:
        assert check_dspy(_routing_dspy(init)) == ["anthropic/ route needs the anthropic SDK"]
    finally:
        sys.modules.pop("anthropic", None)


def test_dspy_probe_failure_reports_type_only():
    def init(self, model, cache=None, max_tokens=None):
        raise ValueError("sk-ant-secret-key-material")

    (msg,) = check_dspy(_routing_dspy(init))
    assert msg == "anthropic/ route probe failed: ValueError"
    assert "sk-ant" not in msg


def test_dspy_already_imported_litellm_is_not_blamed_on_the_route(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "litellm", types.ModuleType("litellm"))
    assert check_dspy(_routing_dspy(lambda self, model, cache=None, max_tokens=None: None)) == []


def test_dspy_unimportable_reports_not_raises(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "dspy", None)
    (msg,) = check_dspy()
    assert msg.startswith("dspy unavailable")


# ---- check_prices (R230) ----

OVERRIDE = {"HAKF_ACCEPT_UNVERIFIED_PRICES": "1"}


def _table(**models):
    return PriceTable({k: Price(**v) for k, v in models.items()})


def test_check_prices_passes_verified_positive_prices():
    t = _table(a={"input": 3, "output": 15, "unverified": False})
    assert check_prices(t, ["a"], {}) == []


def test_check_prices_names_missing_models():
    assert check_prices(PriceTable(), ["a", "b"], {}) == ["a: no price", "b: no price"]


def test_check_prices_zero_placeholder_fails_even_with_the_override():
    t = _table(a={"input": 0, "output": 0, "unverified": True})
    assert check_prices(t, ["a"], OVERRIDE) == ["a: non-positive price"]
    t = _table(a={"input": 3, "output": 0, "unverified": False})
    assert check_prices(t, ["a"], OVERRIDE) == ["a: non-positive price"]


def test_check_prices_unverified_needs_the_override():
    t = _table(a={"input": 3, "output": 15, "unverified": True})
    assert check_prices(t, ["a"], {}) == ["a: unverified price"]
    assert check_prices(t, ["a"], OVERRIDE) == []


def _write_placeholder_prices(root):
    entry = "{input: 0.0, output: 0.0, source: null, as_of: null, unverified: true}"
    lines = "".join(f"  {d['model']}: {entry}\n" for d in JUDGE_DEFAULTS)
    (root / "config").mkdir()
    (root / "config" / "prices.yaml").write_text("models:\n" + lines)


def test_check_prices_fails_placeholder_prices(tmp_path):
    from hakf.gates.budget import load_prices

    _write_placeholder_prices(tmp_path)
    table = load_prices(tmp_path)
    got = check_prices(table, table.models(), OVERRIDE)
    assert got and all("non-positive" in g for g in got)
