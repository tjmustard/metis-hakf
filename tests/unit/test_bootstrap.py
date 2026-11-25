"""``hakf bootstrap``: the census ranking, template choice, the cap and the staged seed bundle."""

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from hakf.connectors.chunking import Chunk
from hakf.core.clock import FixedClock
from hakf.core.models import JudgeInvariants, JudgeVerdict
from hakf.core.nodefile import load_node
from hakf.core.templates import TemplateRegistry
from hakf.curate.approve import approve, record_human_edit
from hakf.curate.bootstrap import (
    DEFAULT_CAP,
    AlreadySeeded,
    bootstrap,
    census,
    choose_template,
    load_bootstrap_config,
    tokenize_terms,
)
from hakf.curate.discard import DiscardRefused, discard
from hakf.gates.judge import JudgeEnsemble, MockJudge
from hakf.instance import init_instance
from hakf.store.git_markdown import GitMarkdownStore

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "bootstrap"
NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
KINETIC_TEXT = "Owner: Ops\nDecision authority: Lead\n1. Do the first thing.\n2. Do the next."


def chunk(source_id, section, text, **meta):
    return Chunk(source_id, section, text, f"h:{source_id}:{section}", dict(meta))


def make_instance(tmp_path, cap=None):
    root = tmp_path / "inst"
    clock = FixedClock(NOW)
    init_instance(root, "human:test", lambda _s: True, clock)
    store = GitMarkdownStore.init(root, clock, suffix=lambda: "abc123")
    cfg = root / "config"
    (cfg / "connectors.yaml").write_text(
        yaml.safe_dump({"roots": [{"path": str(CORPUS), "source_type": "doc"}]})
    )
    if cap is not None:
        (cfg / "bootstrap.yaml").write_text(yaml.safe_dump({"cap": cap}))
    return root, store, clock


def ensemble():
    return JudgeEnsemble([MockJudge("judge:a", "m"), MockJudge("judge:b", "m")])


def run(tmp_path, cap=None, **kw):
    root, store, clock = make_instance(tmp_path, **kw)
    report = bootstrap(root, cap, store=store, ensemble=ensemble(), clock=clock)
    return root, store, report


# -- the census ------------------------------------------------------------------------------


def test_tokens_are_lowercase_three_plus_and_stopwords_drop():
    assert tokenize_terms("The Alpha-2 of an ox, and beta!", {"the", "and"}) == ["alpha-2", "beta"]


def test_toy_corpus_ranks_in_the_hand_computed_order():
    # Terms, no stopwords. tf: alpha 3, beta 2, gamma 1, delta 1, epsilon 2.
    # spread: alpha 2 (a, b), beta 2, gamma 1, delta 1, epsilon 1 (b only).
    # P1 = (3*2 + 2*2 + 1*1) / sqrt(3) = 11/sqrt(3); P2 = (6 + 4 + 1) / sqrt(3), a tie with P1;
    # P3 = (3*2 + 2*1) / sqrt(2) = 8/sqrt(2).
    p2 = chunk("src:b", "one", "alpha beta delta")
    p1 = chunk("src:a", "one", "alpha beta gamma")
    p3 = chunk("src:b", "two", "alpha epsilon epsilon")
    ranked = census([p2, p3, p1], stopwords=set())
    assert [c.chunk for c in ranked] == [p1, p2, p3]  # the tie goes to (source_id, section_path)
    assert [round(c.score, 6) for c in ranked] == [
        round(11 / math.sqrt(3), 6),
        round(11 / math.sqrt(3), 6),
        round(8 / math.sqrt(2), 6),
    ]


def test_census_is_order_independent():
    chunks = [chunk(f"src:{i}", "s", f"alpha beta term{i} shared") for i in range(5)]
    assert census(chunks, set()) == census(list(reversed(chunks)), set())


# -- template choice -------------------------------------------------------------------------


def test_template_choice():
    assert choose_template(KINETIC_TEXT, "doc") == "tpl:kinetic_sop:v1"
    assert choose_template("Owner: Ops\n1. Step one here.", "doc") == "tpl:domain_concept:v1"
    assert choose_template("A plain definition of a term.", "doc") == "tpl:domain_concept:v1"
    assert choose_template("We chose option B.", "decision_record") == "tpl:decision_record:v1"
    assert choose_template(KINETIC_TEXT, "decision_record") == "tpl:kinetic_sop:v1"


# -- config ----------------------------------------------------------------------------------


def test_default_cap_is_25_without_config(tmp_path):
    assert load_bootstrap_config(tmp_path).cap == DEFAULT_CAP == 25


def test_cap_below_one_is_refused(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "bootstrap.yaml").write_text("cap: 0\n")
    with pytest.raises(ValidationError):
        load_bootstrap_config(tmp_path)


# -- bootstrap -------------------------------------------------------------------------------


def test_cap_holds_and_the_bundle_is_staged_not_promoted(tmp_path):
    _root, store, report = run(tmp_path, cap=2)
    assert len(report.nodes) == 2
    assert store.current().revision == 0
    assert store.list_bundles() == [report.bundle_id]
    assert report.route == "human"


def test_cap_argument_overrides_the_config(tmp_path):
    root, store, clock = make_instance(tmp_path, cap=5)
    report = bootstrap(root, 1, store=store, ensemble=ensemble(), clock=clock)
    assert len(report.nodes) == 1


def test_config_cap_applies_and_the_default_takes_every_passage(tmp_path):
    _r, _s, small = run(tmp_path / "a", cap=3)
    _r, _s, full = run(tmp_path / "b")
    assert len(small.nodes) == 3
    assert full.considered == 7 and len(full.nodes) + len(full.skipped) <= 7
    assert 3 < len(full.nodes) <= DEFAULT_CAP


def test_kinetic_passage_gets_kinetic_template_and_a_definition_a_concept(tmp_path):
    root, _store, report = run(tmp_path)
    staged = root / "graph" / ".staging" / report.bundle_id / "nodes"
    nodes = {n.title: n for n in (load_node(p) for p in sorted(staged.glob("*.md")))}
    assert nodes["Release Runbook"].template_id == "tpl:kinetic_sop:v1"
    assert nodes["Release Runbook"].kinetic_projection.owner_role == "Release Manager"
    assert nodes["Registry"].template_id == "tpl:domain_concept:v1"


def test_two_runs_give_identical_bundles(tmp_path):
    ra, _sa, a = run(tmp_path / "a")
    rb, _sb, b = run(tmp_path / "b")
    assert a.bundle_id == b.bundle_id and a.nodes == b.nodes
    da, db = (r / "graph" / ".staging" / a.bundle_id for r in (ra, rb))
    names = sorted(p.name for p in (da / "nodes").glob("*.md"))
    assert names == sorted(p.name for p in (db / "nodes").glob("*.md"))
    for name in names:
        assert (da / "nodes" / name).read_bytes() == (db / "nodes" / name).read_bytes()


def test_a_seeded_graph_refuses_bootstrap(tmp_path):
    root, store, clock = make_instance(tmp_path)
    first = bootstrap(root, 1, store=store, ensemble=ensemble(), clock=clock)
    assert approve(root, first.bundle_id, "human:test", lambda s: True, store=store) == 1
    with pytest.raises(AlreadySeeded):  # the snapshot now holds a node
        bootstrap(root, store=store, ensemble=ensemble(), clock=clock)
    assert store.list_bundles() == []  # nothing new staged


def test_a_judge_rejection_skips_the_passage_and_the_cap_still_fills(tmp_path):
    _r, _s, first = run(tmp_path / "a", cap=1)
    top = first.nodes[0]
    root, store, clock = make_instance(tmp_path / "b")
    verdict = JudgeVerdict(
        judge_id="judge:a",
        model="m",
        verdict="REJECT",
        invariants=JudgeInvariants(
            canon_compliant=True,
            provenance_grounded=True,
            no_contradiction=True,
            template_complete=True,
        ),
        input_tokens=0,
        output_tokens=0,
        cost_usd=0.0,
        latency_ms=0,
    )
    veto = JudgeEnsemble([MockJudge("judge:a", "m", {top: verdict}), MockJudge("judge:b", "m")])
    again = bootstrap(root, 1, store=store, ensemble=veto, clock=clock)
    assert len(again.nodes) == 1 and again.nodes != first.nodes
    assert [s["reason"] for s in again.skipped] == ["judge_reject"]
    # U1: the rejection is visible, as the curator records it (escalation + R4 event + diff).
    staged = root / "graph" / ".staging" / again.bundle_id
    manifest = json.loads((staged / "bundle.json").read_text(encoding="utf-8"))
    (esc,) = manifest["verdicts"]["escalations"]
    assert esc["reason"] == "judge_reject" and esc["ref"] == top
    (event,) = manifest["verdicts"]["events"]
    assert event["trigger"] == "reject" and event["ref"] == esc["ref"]
    assert f"judge_reject: {top}" in (staged / "bundle.diff.md").read_text(encoding="utf-8")
    assert list(manifest["verdicts"]["nodes"]) == again.nodes
    assert approve(root, again.bundle_id, "human:tj", lambda s: True, store=store) == 1


def test_when_every_passage_is_rejected_a_node_free_bundle_carries_the_escalations(tmp_path):
    _r, _s, everything = run(tmp_path / "a", cap=100)
    root, store, clock = make_instance(tmp_path / "b")
    reject = JudgeVerdict(
        judge_id="judge:a",
        model="m",
        verdict="REJECT",
        invariants=JudgeInvariants(
            canon_compliant=True,
            provenance_grounded=True,
            no_contradiction=True,
            template_complete=True,
        ),
        input_tokens=0,
        output_tokens=0,
        cost_usd=0.0,
        latency_ms=0,
    )
    veto = JudgeEnsemble(
        [
            MockJudge("judge:a", "m", {ref: reject for ref in everything.nodes}),
            MockJudge("judge:b", "m"),
        ]
    )
    report = bootstrap(root, 100, store=store, ensemble=veto, clock=clock)
    assert report.nodes == [] and report.bundle_id is not None
    assert len(report.escalations) == len(report.events) == len(report.skipped) > 0
    assert store.current().revision == 0


def _reject_everything(tmp_path):
    """Bootstrap an instance whose every passage is rejected: a node-free seed bundle."""
    _r, _s, everything = run(tmp_path / "a", cap=100)
    root, store, clock = make_instance(tmp_path / "b")
    reject = JudgeVerdict(
        judge_id="judge:a",
        model="m",
        verdict="REJECT",
        invariants=JudgeInvariants(
            canon_compliant=True,
            provenance_grounded=True,
            no_contradiction=True,
            template_complete=True,
        ),
        input_tokens=0,
        output_tokens=0,
        cost_usd=0.0,
        latency_ms=0,
    )
    veto = JudgeEnsemble(
        [
            MockJudge("judge:a", "m", {ref: reject for ref in everything.nodes}),
            MockJudge("judge:b", "m"),
        ]
    )
    report = bootstrap(root, 100, store=store, ensemble=veto, clock=clock)
    assert report.nodes == [] and report.bundle_id is not None
    return root, store, clock, report


def _demotions(store):
    """Every ``demote:*`` history row in the published trust ledger."""
    data = json.loads((store.current().path / "trust_ledger.json").read_text())
    return [
        row
        for entry in data["templates"].values()
        for row in entry["history"]
        if row["event"].startswith("demote:")
    ]


def test_an_escalation_only_seed_is_approved_and_bootstrap_then_seeds_once(tmp_path):
    root, store, clock, report = _reject_everything(tmp_path)
    assert report.events  # the real seed carries one R4 event per escalation
    with pytest.raises(DiscardRefused):  # a demotion cannot be discarded (RT-206)
        discard(root, report.bundle_id, "human:tj", lambda s: True, "empty", store=store)
    assert approve(root, report.bundle_id, "human:tj", lambda s: True, store=store) == 1
    assert not list((store.current().path / "nodes").glob("*.md"))
    assert len(_demotions(store)) == len(report.events)
    store = GitMarkdownStore(root, clock, suffix=lambda: "def456")  # the fixed clock repeats ids
    again = bootstrap(root, 2, store=store, ensemble=ensemble(), clock=clock)
    assert again.nodes and again.bundle_id != report.bundle_id
    assert again.base_revision == 1
    assert approve(root, again.bundle_id, "human:tj", lambda s: True, store=store) == 2
    with pytest.raises(AlreadySeeded) as err:
        bootstrap(root, 2, store=store, ensemble=ensemble(), clock=clock)
    assert "node" in str(err.value)


def test_a_node_free_human_edit_revision_does_not_lock_bootstrap_out(tmp_path):
    root, store, clock = make_instance(tmp_path)
    tid = next(iter(TemplateRegistry.load(root / "canon").templates))
    result = record_human_edit(root, tid, 0.2, "human:tj", lambda s: True, clock=clock, store=store)
    assert result.revision == 1 and not list((store.current().path / "nodes").glob("*.md"))
    report = bootstrap(root, 2, store=store, ensemble=ensemble(), clock=clock)
    assert report.nodes and report.base_revision == 1


def test_an_empty_bundle_that_is_not_a_seed_still_approves(tmp_path):
    root, store, _clock = make_instance(tmp_path)
    manifest = {"base_revision": 0, "actor": "curator", "route": "human"}
    bid = store.stage_bundle(manifest, [], [], [])  # right base and route, but not bootstrap's
    assert approve(root, bid, "human:tj", lambda s: True, store=store) == 1
