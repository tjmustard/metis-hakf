"""Stage B triage: routes, numeric divergence, veto, temperature, determinism."""

from pathlib import Path

import numpy as np
import pytest
import yaml

from hakf.curate.claims import Claim, decompose
from hakf.curate.nli import CrossEncoderNLIScorer, MockNLIScorer, pair_key, reorder_logits
from hakf.curate.quantities import extract_quantities, numeric_divergence
from hakf.curate.retrieval import HybridNodeIndex
from hakf.curate.triage import (
    RouteLabel,
    StageBTriageEngine,
    TriageConfig,
    TriageConfigError,
    load_nli_models,
    load_triage_config,
    softmax,
)
from hakf.defaults import NLI_MODEL, NLI_MODEL_LARGE, TRIAGE_DEFAULTS
from hakf.errors import HakfError, MissingExtra
from tests.unit.test_retrieval import make_node

ENTAIL, NEUTRAL, CONTRA = (6.0, 0.0, 0.0), (0.0, 6.0, 0.0), (0.0, 0.0, 6.0)


def _setup(summary, table_for=None, cfg=None, node_slug="sop"):
    node = make_node(node_slug, "Screening SOP", summary)
    idx = HybridNodeIndex([node])
    ref = f"node:test:{node_slug}@v1"
    table = {}
    for claim, fwd, rev in table_for or []:
        table[pair_key(idx.texts[ref], claim)] = fwd
        if rev is not None:
            table[pair_key(claim, idx.texts[ref])] = rev
    return StageBTriageEngine(idx, MockNLIScorer(table=table), cfg), ref


def test_three_named_routes():
    summary = "Catalyst loading is fixed. Reactions run under nitrogen."
    eng, ref = _setup(
        summary,
        [
            ("Catalyst loading is fixed always", ENTAIL, NEUTRAL),
            ("Catalyst loading is variable", CONTRA, None),
        ],
    )
    skip = eng.route(Claim("Catalyst loading is fixed always"))
    assert (skip.label, skip.matched_ref, skip.reason) == (RouteLabel.SKIP, ref, "entailed")
    contra = eng.route(Claim("Catalyst loading is variable"))
    assert (contra.label, contra.reason) == (RouteLabel.CONTRADICTION, "nli")
    novel = eng.route(Claim("Completely unrelated penguin facts"))
    assert (novel.label, novel.reason) == (RouteLabel.NOVEL_EXTENSION, "no_retrieval")
    assert contra.section == "Context Projection"
    assert contra.probs["contradiction"] > 0.9


def test_neutral_is_novel():
    eng, _ = _setup(
        "Catalyst loading is fixed.", [("Catalyst loading changes weekly", NEUTRAL, None)]
    )
    r = eng.route(Claim("Catalyst loading changes weekly"))
    assert r.label is RouteLabel.NOVEL_EXTENSION and r.reason == "neutral"


def test_numeric_divergence_beats_entail_logits():
    eng, _ = _setup(
        "Add 50 mg of catalyst to the flask.",
        [("Add 5 mg of catalyst to the flask", ENTAIL, NEUTRAL)],
    )
    r = eng.route(Claim("Add 5 mg of catalyst to the flask"))
    assert (r.label, r.reason) == (RouteLabel.CONTRADICTION, "numeric")


@pytest.mark.parametrize(
    ("node_sentence", "claim"),
    [
        (
            "Quench the mixture at Step 4 of the procedure.",
            "Quench the mixture at Step 3 of the procedure",
        ),
        ("Released in 2026 as the stable channel.", "Released in 2025 as the stable channel"),
        ("Requires tool v1.2 for the stable channel.", "Requires tool v1.3 for the stable channel"),
    ],
)
def test_ordinals_years_versions_do_not_contradict(node_sentence, claim):
    eng, _ = _setup(node_sentence, [(claim, ENTAIL, NEUTRAL)])
    assert eng.route(Claim(claim)).label is RouteLabel.SKIP


def test_unit_normalised_energies_do_not_diverge():
    assert not numeric_divergence("Barrier is 5 kcal/mol", "Barrier is 20.92 kJ/mol")
    assert numeric_divergence("Barrier is 5 kcal/mol", "Barrier is 25 kJ/mol")
    assert not numeric_divergence("Hold at 25 °C", "Hold at 298.15 K")
    assert not numeric_divergence("Use 500 µL", "Use 0.5 mL")
    assert not numeric_divergence("Add 5 mg and 50 mg", "Add 50 mg then 5 mg")
    assert not numeric_divergence("Step 3 only", "Step 4 only")


def test_extract_ignores():
    got = extract_quantities("Step 3, #3, 3rd, 2025, v1.2, 1.2.3, 5 mg, 12")
    assert [(q.value, q.unit) for q in got] == [(5.0, "mg"), (12.0, None)]


def test_reverse_veto_flips_forward_entailment():
    claim = "Catalyst loading is fixed always"
    fwd = (2.0, 0.0, 0.0)  # p_entail ~ 0.79: inside the veto band
    eng, ref = _setup("Catalyst loading is fixed.", [(claim, fwd, CONTRA)])
    r = eng.route(Claim(claim))
    assert (r.label, r.reason, r.matched_ref) == (RouteLabel.CONTRADICTION, "veto", ref)
    eng2, _ = _setup("Catalyst loading is fixed.", [(claim, fwd, NEUTRAL)])
    assert eng2.route(Claim(claim)).label is RouteLabel.SKIP


def test_no_veto_above_band():
    claim = "Catalyst loading is fixed always"
    eng, _ = _setup("Catalyst loading is fixed.", [(claim, (9.0, 0.0, 0.0), CONTRA)])
    assert eng.route(Claim(claim)).label is RouteLabel.SKIP


def test_temperature_changes_probs_not_logits():
    logits = np.array([[2.0, 0.0, 0.0]])
    assert not np.allclose(softmax(logits, 1.0), softmax(logits, 3.0))
    scorer = MockNLIScorer(seed=3)
    a = scorer.score([("catalyst is fixed", "catalyst is fixed")])
    claim = "Catalyst loading is fixed always"
    probs = []
    for t in (1.0, 3.0):
        eng, _ = _setup(
            "Catalyst loading is fixed.",
            [(claim, (2.0, 0.0, 0.0), NEUTRAL)],
            TriageConfig(temperature=t),
        )
        probs.append(eng.route(Claim(claim)).probs["entailment"])
    assert probs[0] > probs[1]
    assert np.array_equal(a, scorer.score([("catalyst is fixed", "catalyst is fixed")]))


def test_mock_rules_and_determinism():
    s = MockNLIScorer(seed=1)
    ent, neu, con = s.score(
        [
            ("the catalyst loading is fixed", "catalyst loading is fixed"),
            ("the catalyst loading is fixed", "penguins swim fast"),
            ("the catalyst loading is fixed", "catalyst loading is not fixed"),
        ]
    )
    assert ent.argmax() == 0 and neu.argmax() == 1 and con.argmax() == 2
    pair = [("a b c", "a b c")]
    assert np.array_equal(MockNLIScorer(seed=1).score(pair), MockNLIScorer(seed=1).score(pair))
    assert not np.array_equal(MockNLIScorer(seed=2).score(pair), MockNLIScorer(seed=1).score(pair))


def test_engine_deterministic():
    node = make_node("sop", "SOP", "Catalyst loading is fixed. Add 50 mg of catalyst.")
    runs = []
    for _ in range(2):
        eng = StageBTriageEngine(HybridNodeIndex([node]), MockNLIScorer(seed=7))
        runs.append(eng.triage("Catalyst loading is fixed. Add 5 mg of catalyst."))
    assert runs[0] == runs[1]
    assert [r.label for _, r in runs[0]] == [RouteLabel.SKIP, RouteLabel.CONTRADICTION]


class _AllNeutral:
    def score(self, pairs):
        return np.tile(NEUTRAL, (len(pairs), 1))


def _neutral_engine(nodes):
    """An engine over ``nodes`` whose scorer calls every pair neutral."""
    return StageBTriageEngine(HybridNodeIndex(nodes), _AllNeutral())


def test_neutral_route_carries_the_first_aligned_candidate():
    claim = Claim("Catalyst loading is fixed always")
    a = make_node("a", "SOP", "Catalyst loading is fixed always today.", {"Alpha": "Zzz yyy."})
    b = make_node("b", "SOP", "Unrelated penguin facts.", {"Beta": "Catalyst loading is fixed."})
    eng = _neutral_engine([a, b])
    ranked = [(r, 1.0) for r in ("node:test:b@v1", "node:test:a@v1")]
    # b ranks first but has an aligned sentence only in a section; a aligns in its summary
    r = eng.route(claim, ranked)
    assert r.label is RouteLabel.NOVEL_EXTENSION and r.reason == "neutral"
    assert r.matched_ref == "node:test:b@v1" and r.section == "Beta"
    # the top-ranked node has no aligned sentence: the second one is carried
    c = make_node("c", "SOP", "Totally different words here.")
    eng = _neutral_engine([c, a])
    r = eng.route(claim, [("node:test:c@v1", 1.0), ("node:test:a@v1", 0.9)])
    assert (r.matched_ref, r.section) == ("node:test:a@v1", "Context Projection")
    assert r.reason == "neutral" and r.probs["neutral"] > 0.9


def test_neutral_route_with_no_aligned_node_has_no_ref():
    claim = Claim("Catalyst loading is fixed always")
    c = make_node("c", "SOP", "Totally different words here.")
    r = _neutral_engine([c]).route(claim, [("node:test:c@v1", 1.0)])
    assert r.label is RouteLabel.NOVEL_EXTENSION and r.reason == "neutral"
    assert r.matched_ref is None and r.section is None and r.probs["neutral"] > 0.9


def test_no_retrieval_keeps_no_ref():
    a = make_node("a", "SOP", "Catalyst loading is fixed always today.")
    r = _neutral_engine([a]).route(Claim("Catalyst loading is fixed always"), [])
    assert (r.reason, r.matched_ref, r.section) == ("no_retrieval", None, None)


def test_neutral_route_is_deterministic():
    a = make_node("a", "SOP", "Catalyst loading is fixed always today.")
    eng = _neutral_engine([a])
    claim = Claim("Catalyst loading is fixed always")
    assert eng.route(claim) == eng.route(claim)


def test_precedence_contradiction_over_skip():
    a = make_node("a", "SOP", "Catalyst loading is fixed always.")
    b = make_node("b", "SOP", "Catalyst loading is fixed always today.")
    idx = HybridNodeIndex([a, b])
    claim = "Catalyst loading is fixed always"
    table = {
        pair_key(idx.texts["node:test:a@v1"], claim): ENTAIL,
        pair_key(claim, idx.texts["node:test:a@v1"]): NEUTRAL,
        pair_key(idx.texts["node:test:b@v1"], claim): CONTRA,
    }
    r = StageBTriageEngine(idx, MockNLIScorer(table=table)).route(Claim(claim))
    assert (r.label, r.matched_ref) == (RouteLabel.CONTRADICTION, "node:test:b@v1")


def test_decompose():
    text = "# Intro\nFirst claim here. Second claim here; third claim here!\n- list item one\nno\n"
    got = decompose(text)
    assert [c.text for c in got] == [
        "First claim here.",
        "Second claim here",
        "third claim here!",
        "list item one",
    ]
    assert got[0].section_path == "Intro"
    assert decompose(text) == got


def test_reorder_logits():
    out = reorder_logits([[1.0, 2.0, 3.0]], ["contradiction", "entailment", "neutral"])
    assert out.tolist() == [[2.0, 3.0, 1.0]]


def test_cross_encoder_without_extra():
    try:
        import sentence_transformers  # noqa: F401
    except ImportError:
        with pytest.raises(MissingExtra) as e:
            CrossEncoderNLIScorer()
        assert e.value.extra == "triage"
    else:
        pytest.skip("triage extra installed; adapter would download a model")


def test_defaults_dumped_to_yaml_load_equal_to_the_defaults(tmp_path):
    path = write_cfg(tmp_path, yaml.safe_dump(TRIAGE_DEFAULTS))
    assert load_triage_config(path) == load_triage_config(None)
    assert load_triage_config(None).k == TRIAGE_DEFAULTS["retrieval"]["k"]


def test_shipped_triage_yaml_is_valid():
    """Validity only: the operator edits its temperatures, revisions and calibration (R233)."""
    path = Path(__file__).resolve().parents[2] / "config" / "triage.yaml"
    load_triage_config(path)
    models = yaml.safe_load(path.read_text(encoding="utf-8"))["nli"]["models"]
    assert set(models) == set(TRIAGE_DEFAULTS["nli"]["models"])
    assert all(entry["label_order"] for entry in models.values())


# -- per-model NLI configuration (R218) --------------------------------------------------------

LARGE = "dleemiller/ModernCE-large-nli"


def write_cfg(tmp_path, text):
    path = tmp_path / "triage.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_carry_both_models_and_the_base_is_selected():
    cfg = load_triage_config(None)
    assert cfg.model == NLI_MODEL and NLI_MODEL_LARGE == LARGE
    assert set(TRIAGE_DEFAULTS["nli"]["models"]) == {NLI_MODEL, NLI_MODEL_LARGE}
    assert (cfg.device, cfg.local_files_only, cfg.batch_size, cfg.max_length, cfg.revision) == (
        "cpu",
        True,
        16,
        1024,
        None,
    )


def test_a_file_models_mapping_replaces_the_default_mapping(tmp_path):
    path = write_cfg(
        tmp_path,
        "nli:\n  model: org/only\n  models:\n    org/only:\n      temperature: 2.5\n"
        "      label_order: [neutral, entailment, contradiction]\n      revision: r1\n",
    )
    assert list(load_nli_models(path)) == ["org/only"]
    cfg = load_triage_config(path)
    assert (cfg.model, cfg.temperature, cfg.revision) == ("org/only", 2.5, "r1")
    assert cfg.label_order == ("neutral", "entailment", "contradiction")


def test_the_v010_shape_maps_onto_the_selected_models_entry(tmp_path):
    path = write_cfg(
        tmp_path,
        "nli:\n  temperature: 3.0\n  label_order: [entailment, neutral, contradiction]\n",
    )
    cfg = load_triage_config(path)
    assert cfg.temperature == 3.0 and cfg.label_order == ("entailment", "neutral", "contradiction")
    assert cfg.model == NLI_MODEL
    assert load_nli_models(path)[NLI_MODEL]["temperature"] == 3.0
    assert load_nli_models(path)[NLI_MODEL_LARGE]["temperature"] == 1.0  # untouched


def test_the_v010_shape_loads_to_the_same_config_as_before(tmp_path):
    path = write_cfg(
        tmp_path,
        "retrieval: {k: 3, min_retrieval: 0.1}\nnli:\n  temperature: 1.0\n  entail_threshold: 0.7\n"
        "  label_order: [contradiction, entailment, neutral]\nnumeric_rel_tol: 0.02\n",
    )
    cfg = load_triage_config(path)
    assert (cfg.k, cfg.min_retrieval, cfg.entail_threshold, cfg.numeric_rel_tol) == (
        3,
        0.1,
        0.7,
        0.02,
    )
    assert (cfg.temperature, cfg.contra_threshold, cfg.label_order) == (
        1.0,
        0.5,
        ("contradiction", "entailment", "neutral"),
    )


def test_both_shapes_in_one_file_is_an_error_naming_the_conflict(tmp_path):
    path = write_cfg(
        tmp_path,
        "nli:\n  temperature: 2.0\n  models:\n    "
        + NLI_MODEL
        + ":\n      temperature: 1.0\n      label_order: [contradiction, entailment, neutral]\n",
    )
    with pytest.raises(TriageConfigError, match="temperature.*models|models.*temperature"):
        load_triage_config(path)
    with pytest.raises(TriageConfigError):
        load_nli_models(path)


def test_a_model_with_no_entry_is_an_error(tmp_path):
    with pytest.raises(TriageConfigError, match="org/missing"):
        load_triage_config(write_cfg(tmp_path, "nli:\n  model: org/missing\n"))


def test_triage_config_error_is_a_hakf_error():
    assert issubclass(TriageConfigError, HakfError)
