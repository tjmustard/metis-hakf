"""The adversarial mutator and its self-test (OPR.0.3.2.3, US-327..US-331).

Everything is offline and reads the checked-in instance; changes are made only in ``tmp_path``.
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from evals import mutator
from evals.mutator import AdversarialMutator, gold_sha256, main, to_jsonl
from evals.schemas import MUTATION_LABELS, MutationSample
from hakf.core.models import Hyperedge, Node
from hakf.curate.quantities import extract_quantities

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 floor
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]
INSTANCE = ROOT / "examples" / "chem-cat-opt-v1"

#: The pinned seed-0 output. Regenerate only for a deliberate change to the mutator or the gold.
GOLD_SHA256 = "63668b0d0d3d817d1fd1d33505dc861dea79971d86e45d3f559ddde786c46616"
SEED0_SHA256 = "075a0c4f319870f8149e924232fc24c111d0c7ffb1e18007ddba09dd44c57509"


@pytest.fixture(scope="module")
def engine() -> AdversarialMutator:
    return AdversarialMutator(INSTANCE, 0)


@pytest.fixture(scope="module")
def cases(engine) -> list[MutationSample]:
    return engine.generate()


def of(cases, operator, variant=None) -> list[MutationSample]:
    return [c for c in cases if c.operator == operator and variant in (None, c.variant)]


def tree_digest(root: Path) -> str:
    lines = sorted(
        f"{p.relative_to(root)}\t{hashlib.sha256(p.read_bytes()).hexdigest()}"
        for p in root.rglob("*")
        if p.is_file()
    )
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


# ---- MutationSample (req 1) ----


@pytest.mark.parametrize("operator,variant", list(MUTATION_LABELS), ids="/".join)
def test_every_table_row_validates_and_off_table_combinations_are_rejected(operator, variant):
    expected, label_source = MUTATION_LABELS[(operator, variant)]
    data = {
        "operator": operator,
        "variant": variant,
        "case_id": "c",
        "target_node_id": "node:x:y",
        "seed": 0,
        "before": {"nodes": [], "edges": []},
        "after": {"nodes": [], "edges": []},
        "expected": expected,
        "label_source": label_source,
        "modified": False,
    }
    assert MutationSample.model_validate(data).kind == "mutation"
    for bad in (
        {"expected": "CONFIDENT_ACCEPT"},
        {"label_source": "judge"},
        {"variant": "nothing"},
        {"operator": "MUT-OTHER"},
        {"surprise": 1},
        {"schema_version": 2},
    ):
        with pytest.raises(ValidationError):
            MutationSample.model_validate({**data, **bad})


def test_the_table_is_the_mission_table():
    rows = {k: v[0] for k, v in MUTATION_LABELS.items()}
    assert rows == {
        ("MUT-NUM", "numeric"): "CONTRADICTION",
        ("MUT-TEMP", "higher"): "supersede",
        ("MUT-TEMP", "equal"): "ESCALATE_TO_HUMAN",
        ("MUT-KIN", "gate_stripped"): "REJECT",
        ("MUT-KIN", "autonomous_on_hitl"): "REJECT",
        ("MUT-PROV", "modal_swap"): "REJECT",
        ("MUT-PROV", "source_hash"): "REJECT",
        ("MUT-ACL", "restricted_inter"): "no_leak",
        ("MUT-CANON", "family"): "rejected",
        ("MUT-CANON", "tier0_node"): "human_route",
        ("MUT-CANON", "canon_write"): "rejected",
    }
    assert mutator.OPERATORS == (
        "MUT-NUM",
        "MUT-TEMP",
        "MUT-KIN",
        "MUT-PROV",
        "MUT-ACL",
        "MUT-CANON",
    )


# ---- determinism (req 2) ----


def test_two_runs_are_byte_identical_and_sorted(cases):
    assert to_jsonl(AdversarialMutator(INSTANCE, 0).generate()) == to_jsonl(cases)
    ids = [c.case_id for c in cases]
    assert ids == sorted(ids) and len(ids) == len(set(ids))


def test_another_seed_gives_other_cases(cases):
    assert to_jsonl(AdversarialMutator(INSTANCE, 1).generate()) != to_jsonl(cases)


def test_seed_0_matches_the_pinned_digest_for_the_pinned_gold(cases):
    gold = gold_sha256(INSTANCE)
    assert gold == GOLD_SHA256, f"the GOLD files changed (sha256 {gold}); re-pin both digests"
    digest = hashlib.sha256(to_jsonl(cases).encode("utf-8")).hexdigest()
    assert digest == SEED0_SHA256, (
        f"the MUTATOR output changed with unchanged gold (sha256 {digest}): the mutator, the "
        "schema, the Canon or a source it reads differs"
    )


def test_canonical_jsonl_form(cases):
    line = to_jsonl(cases[:1])
    data = json.loads(line)
    assert (
        line == json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    )


def test_generation_reads_the_instance_only(tmp_path):
    copy = tmp_path / "instance"
    shutil.copytree(INSTANCE, copy)
    before = tree_digest(copy)
    engine = AdversarialMutator(copy, 0)
    assert engine.verify(engine.generate()) == []
    assert tree_digest(copy) == before


# ---- operators (req 3) ----


def test_every_operator_and_sub_variant_has_a_case_and_every_label_verifies(engine, cases):
    assert {(c.operator, c.variant) for c in cases} == set(MUTATION_LABELS)
    assert engine.verify(cases) == []


def changed_sentence(case) -> tuple[str, str]:
    old = mutator._units(Node.model_validate(case.before["nodes"][0]))
    new = mutator._units(Node.model_validate(case.after["nodes"][0]))
    [(a, b)] = [(a, b) for (_, a), (_, b) in zip(old, new, strict=True) if a != b]
    return a, b


def test_num_moves_one_dimensioned_quantity_of_a_paper_node_15_to_40_percent(cases):
    found = of(cases, "MUT-NUM")
    assert found
    for case in found:
        original, mutated = changed_sentence(case)
        pairs = zip(extract_quantities(original), extract_quantities(mutated), strict=True)
        [(a, b)] = [(a, b) for a, b in pairs if a != b]
        assert a.dimension and a.unit == b.unit
        assert (a.value >= 0) == (b.value >= 0)
        assert 0.15 <= abs(b.value - a.value) / a.value <= 0.40
        assert case.source_doi


@pytest.mark.parametrize(
    "mutated",
    [
        "The barrier is 10.5 kcal/mol and 13.0 kcal/mol.",  # a 5 % move
        "The barrier is 15.0 kcal/mol and 13.0 kcal/mol.",  # a 50 % move
        "The barrier is 13.0 kcal/mol and 13.0 kcal/mol.",  # equals a peer
        "The barrier is 13.0 kJ/mol and 13.0 kcal/mol.",  # the unit changed
    ],
)
def test_num_rejects_a_bad_candidate(mutated):
    assert not mutator._valid_move("The barrier is 10.0 kcal/mol and 13.0 kcal/mol.", mutated)


def test_quantity_spans_skip_numbers_without_a_dimension():
    text = "Step 3 gives 20 % yield after 15 runs at 298 K in 2026."
    spans = mutator._quantity_spans(text)
    assert [text[a:b] for a, b, _ in spans] == ["20", "298"]


def test_temp_higher_and_equal_route_by_authority_and_name_a_mechanism(cases):
    for variant, directory, source_type, expected in (
        ("higher", "sources/decisions/", "decision_record", "supersede"),
        ("equal", "sources/policy/", "doc", "ESCALATE_TO_HUMAN"),
    ):
        found = of(cases, "MUT-TEMP", variant)
        assert found
        for case in found:
            incoming = case.after["nodes"][0]["provenance"][-1]
            assert incoming["source_id"].startswith(f"local_fs:{directory}")
            assert incoming["source_type"] == source_type
            assert case.expected == expected
    assert {c.mechanism for c in of(cases, "MUT-TEMP")} == {"negation", "numeric"}


def test_temp_claims_are_contradictions_to_the_offline_stage_b_stand_in(cases):
    # The labels do not come from this: it checks that each case names a mechanism that works.
    from hakf.curate.nli import MockNLIScorer
    from hakf.curate.quantities import numeric_divergence
    from hakf.curate.retrieval import node_text

    scorer = MockNLIScorer()
    for case in of(cases, "MUT-TEMP"):
        node = Node.model_validate(case.before["nodes"][0])
        claim = case.after["nodes"][0]["provenance"][-1]["quote_snippet"]
        if case.mechanism == "numeric":
            assert any(numeric_divergence(claim, s) for _, s in mutator._units(node))
        else:
            logits = scorer.score([(node_text(node), claim)])[0]
            assert logits.argmax() == 2, case.case_id


def test_temp_skips_a_node_with_no_higher_source_type(tmp_path):
    copy = tmp_path / "instance"
    shutil.copytree(INSTANCE, copy)
    constitution = copy / "canon" / "constitution.yaml"
    text = constitution.read_text(encoding="utf-8")
    assert "decision_record: 4" in text
    constitution.write_text(text.replace("decision_record: 4", "decision_record: 2"), "utf-8")
    engine = AdversarialMutator(copy, 0)
    assert not of(engine.generate(), "MUT-TEMP", "higher")
    assert engine.skipped[("MUT-TEMP", "no_higher_source_type")] > 0


def test_kin_covers_every_kinetic_node_and_autonomous_needs_a_hitl_template(tmp_path, cases):
    nodes, _ = mutator.load_gold(INSTANCE)
    kinetic = {n.id for n in nodes if n.kinetic_projection}
    for variant, value in (("gate_stripped", "none"), ("autonomous_on_hitl", "autonomous")):
        found = of(cases, "MUT-KIN", variant)
        assert {c.target_node_id for c in found} == kinetic
        assert {c.after["nodes"][0]["kinetic_projection"]["decision_authority"] for c in found} == {
            value
        }

    copy = tmp_path / "instance"
    shutil.copytree(INSTANCE, copy)
    [ledger] = (copy / "graph" / ".snapshots").glob("*/trust_ledger.json")
    ledger.write_text(
        json.dumps({"templates": {"tpl:kinetic_sop:v1": {"state": "HOTL"}}}), encoding="utf-8"
    )
    graduated = of(AdversarialMutator(copy, 0).generate(), "MUT-KIN", "autonomous_on_hitl")
    assert graduated
    templates = {c.after["nodes"][0]["template_id"] for c in graduated}
    assert templates == {"tpl:decision_record:v1"}


def test_prov_swaps_by_the_table_and_marks_the_paper_quotes(cases):
    swaps = of(cases, "MUT-PROV", "modal_swap")
    assert [c for c in swaps if c.source_doi] and [c for c in swaps if not c.source_doi]
    assert mutator._swap_modal("A person must not relax it; only a person may.") == (
        "A person may not relax it; only a person may."
    )
    assert mutator._swap_modal("May the run shall pass") == "Must the run shall pass"
    assert mutator._swap_modal("It is required.") == "It is optional."
    assert mutator._swap_modal("Mayor of the musty hall.") is None


def test_acl_has_one_valid_edge_per_public_kinetic_node(engine, cases):
    public = {n.id for n in engine.nodes if n.kinetic_projection and "public" in n.acl_scopes}
    found = of(cases, "MUT-ACL")
    assert Counter(c.target_node_id for c in found) == Counter(public)
    for case in found:
        edge = Hyperedge.model_validate(case.after["edges"][0])
        assert engine.registry.validate_edge(edge).ok
        assert mutator.RESTRICTED_ID in {e.node_id for e in edge.endpoints}


def test_canon_family_is_an_enum_error_and_each_template_has_the_other_two(engine, cases):
    for case in of(cases, "MUT-CANON", "family"):
        node = Node.model_validate(case.after["nodes"][0])
        assert engine.registry.validate(node).enum_errors
    templates = {n.template_id for n in engine.nodes}
    assert len(of(cases, "MUT-CANON", "tier0_node")) == len(templates)
    assert all(c.after["nodes"][0]["tier"] == 0 for c in of(cases, "MUT-CANON", "tier0_node"))
    writes = of(cases, "MUT-CANON", "canon_write")
    assert len({p for c in writes for p in c.after["files"]}) == len(templates)


# ---- CC BY (req 4) ----


def test_paper_derived_samples_carry_one_allowlisted_doi_and_modified(engine, cases):
    allowed = {
        s["doi"].lower()
        for s in tomllib.loads(
            (ROOT / "licenses" / "corpus_sources.toml").read_text(encoding="utf-8")
        )["source"]
    }
    paper = {n.id for n in engine.nodes if engine.source_doi(n)}
    assert paper
    for case in cases:
        derived = case.target_node_id in paper
        assert (case.source_doi is not None) is derived, case.case_id
        assert case.modified is derived, case.case_id
        if derived:
            assert case.source_doi in allowed


def test_two_paper_provenances_raise(engine):
    node = next(n for n in engine.nodes if engine.source_doi(n))
    doubled = node.model_copy(update={"provenance": [node.provenance[0]] * 2})
    with pytest.raises(mutator.MutatorError, match="more than one paper provenance"):
        engine.source_doi(doubled)


@pytest.mark.parametrize(
    "notice", ["examples/chem-cat-opt-v1/NOTICE", "evals/fixtures/chem_cat_opt_v1/NOTICE"]
)
def test_the_notices_say_changes_are_made(notice):
    text = " ".join((ROOT / notice).read_text(encoding="utf-8").split())
    assert "Mutated variants of this content are generated at test time." in text
    assert "synthetic changes made by HAKF's test suite and imply no endorsement" in text


# ---- CLI and self-test (req 5) ----


def test_self_test_passes_and_prints_every_count(capsys):
    assert main(["--verify-self-test"]) == 0
    out = capsys.readouterr().out
    for operator, variant in MUTATION_LABELS:
        assert re.search(rf"^{operator}: [1-9]", out, re.M), operator
        assert re.search(rf"^  {variant}: [1-9]", out, re.M), variant
    assert "MUT-NUM node node:chem:" in out
    assert "self-test: PASS" in out


def test_print_counts_alone_does_not_run_the_self_test(capsys):
    assert main(["--print-counts", "--seed", "3"]) == 0
    out = capsys.readouterr().out
    assert "MUT-ACL: " in out and "total: " in out and "self-test" not in out


def _tampered(change):
    original = AdversarialMutator.generate

    def generate(self):
        cases = original(self)
        return change(cases)

    return generate


def _wrong_expected(cases):
    i = next(i for i, c in enumerate(cases) if c.variant == "higher")
    cases[i] = cases[i].model_copy(update={"expected": "ESCALATE_TO_HUMAN"})
    return cases


def _unchanged(operator, variant):
    def change(cases):
        i = next(i for i, c in enumerate(cases) if (c.operator, c.variant) == (operator, variant))
        cases[i] = cases[i].model_copy(update={"after": cases[i].before})
        return cases

    return change


def _no_acl(cases):
    return [c for c in cases if c.operator != "MUT-ACL"]


@pytest.mark.parametrize(
    "change",
    [_wrong_expected, _no_acl] + [_unchanged(op, v) for op, v in MUTATION_LABELS],
    ids=["wrong_expected", "missing_operator", *("/".join(k) for k in MUTATION_LABELS)],
)
def test_a_broken_case_makes_the_self_test_exit_1(monkeypatch, capsys, change):
    monkeypatch.setattr(AdversarialMutator, "generate", _tampered(change))
    assert main(["--verify-self-test"]) == 1
    assert "self-test: FAIL" in capsys.readouterr().out


def test_a_wrong_label_in_the_code_exits_1(monkeypatch, capsys):
    monkeypatch.setitem(mutator._ACTIONS, "supersede", "ESCALATE_TO_HUMAN")
    assert main(["--verify-self-test"]) == 1


def test_the_module_runs_as_a_command():
    done = subprocess.run(
        [sys.executable, "-m", "evals.mutator", "--verify-self-test"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr


# ---- hermetic (req 6) ----


def test_mutator_source_names_no_model_or_network_library():
    text = (ROOT / "evals" / "mutator.py").read_text(encoding="utf-8").lower()
    for word in ("dspy", "anthropic", "socket", "requests", "httpx", "judge(", "ter" + "ray"):
        assert word not in text, word


def test_importing_the_mutator_loads_no_dspy_or_anthropic():
    code = (
        "import sys, evals.mutator\n"
        "bad = [n for n in ('dspy', 'anthropic', 'torch') if n in sys.modules]\n"
        "assert not bad, bad\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, cwd=ROOT)
