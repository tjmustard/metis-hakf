"""The curator: synthesis, authority routing, scopes, bundles, approval and HOTL (slice 10)."""

import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from hakf.core.canon import CanonDrift, CanonViolation
from hakf.core.clock import FixedClock
from hakf.core.context import ContextCompiler
from hakf.core.models import GapFlag, Node, SourceEnvelope
from hakf.core.nodefile import load_node
from hakf.core.templates import TemplateRegistry
from hakf.curate.approve import (
    ApprovalRefused,
    NeedsHuman,
    _attributed_resolving,
    approve,
    auto_promote,
    record_human_edit,
)
from hakf.curate.claims import Claim, decompose
from hakf.curate.curator import Curator, UnknownFlag, route_contradiction
from hakf.curate.synth import (
    ScopeConflict,
    SynthesisIncomplete,
    TemplateFillSynthesizer,
    derive_scopes,
    narrow_scopes,
)
from hakf.curate.triage import Route, RouteLabel
from hakf.gates.judge import JudgeEnsemble, MockJudge
from hakf.gates.trust import TrustError
from hakf.instance import init_instance
from hakf.queue.flags import append_flag
from hakf.queue.resolutions import read_resolved_ids, unresolved_flags
from hakf.store.git_markdown import GitMarkdownStore
from tests.contract.store_contract import publish
from tests.unit.test_provenance import node_data, sha

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
DC, KS = "tpl:domain_concept:v1", "tpl:kinetic_sop:v1"
AUTH = {"canon": 5, "decision_record": 4, "github": 3, "transcript": 2, "doc": 2, "slack": 1}


class Neutral:
    """An NLI scorer that calls everything neutral, so only numeric divergence contradicts."""

    def score(self, pairs):
        return np.tile([0.0, 6.0, 0.0], (len(pairs), 1))


@pytest.fixture
def world(tmp_path):
    clock = FixedClock(NOW)
    init_instance(tmp_path, "human:test", lambda _s: True, clock)
    store = GitMarkdownStore.init(tmp_path, clock)
    return tmp_path, store, clock


def seed(store, **over):
    """Publish the reactor node (80 °C) as revision 1 and return it."""
    fact = "The reactor runs at 80 °C."
    over = {
        "valid_from": T0.isoformat(),  # R44: the parent precedes the fixture clock NOW
        "context_projection": {"summary": fact},
        "sections": {"Context Projection": fact},
        **over,
    }
    node = Node.model_validate(node_data(**over))
    bundle = store.stage_bundle(
        {"base_revision": store.current().revision, "actor": "human:test", "route": "seed"},
        [node],
        [],
        [],
    )
    store.promote(bundle, ledger_update=None)
    return node


def make_curator(world, **kw):
    root, store, clock = world
    ens = JudgeEnsemble([MockJudge("judge:a", "m"), MockJudge("judge:b", "m")])
    return Curator(root, store, Neutral(), ens, clock=clock, **kw)


def item(text, source_type="doc", scopes=("team",), section="Reactor", chunk="c1", sid="src:2"):
    return {
        "source_id": sid,
        "source_type": source_type,
        "acl_scopes": list(scopes),
        "path": "notes/reactor.md",
        "source_sha256": sha(text),
        "chunk_hash": chunk,
        "section_path": section,
        "text": text,
    }


def staged(root, bundle_id):
    base = root / "graph" / ".staging" / bundle_id
    data = json.loads((base / "bundle.json").read_text())
    nodes = {p.name: load_node(p) for p in sorted((base / "nodes").glob("*.md"))}
    return data, nodes


def set_hotl(store, tid, clock):
    """Publish a ledger with ``tid`` already HOTL, through a node-free bundle."""
    bid = store.stage_bundle(
        {"base_revision": store.current().revision, "actor": "human:test", "route": "t"},
        [],
        [],
        [],
    )
    store.promote(bid, ledger_update=lambda d: {"templates": {tid: {"state": "HOTL"}}})


def ledger_of(store):
    return json.loads((store.current().path / "trust_ledger.json").read_text())


CONTRA_TEXT = "The reactor runs at 95 °C."


# -- authority routing (R14, D-4) ------------------------------------------------------------


def test_route_contradiction_three_authorities():
    node = Node.model_validate(node_data())  # grounded by a ``doc`` (authority 2)
    auth = AUTH.__getitem__
    up = route_contradiction(node, CONTRA_TEXT, "decision_record", auth)
    eq = route_contradiction(node, Claim(CONTRA_TEXT), "doc", auth)
    down = route_contradiction(node, CONTRA_TEXT, "slack", auth)
    assert (up.action, up.new_authority, up.prior_authority) == ("supersede", 4, 2)
    assert (eq.action, eq.new_authority, eq.prior_authority) == ("escalate", 2, 2)
    assert down.action == "skip"


def test_grounding_is_the_best_overlapping_quote_and_ties_go_first():
    base = node_data()["provenance"][0]
    first = {**base, "source_type": "slack", "quote_snippet": "unrelated words only"}
    second = {**base, "source_type": "canon"}
    node = Node.model_validate(node_data(provenance=[first, second]))
    got = route_contradiction(node, "The reactor runs at 95 C", "doc", AUTH.__getitem__)
    assert got.grounding.source_type == "canon" and got.prior_authority == 5
    tie = Node.model_validate(
        node_data(
            provenance=[{**first, "quote_snippet": "zzz"}, {**second, "quote_snippet": "yyy"}]
        )
    )
    assert route_contradiction(tie, "qqq", "doc", AUTH.__getitem__).grounding.source_type == "slack"


def test_higher_authority_supersedes(world):
    root, store, _ = world
    seed(store)
    report = make_curator(world).run([item(CONTRA_TEXT, "decision_record")])
    assert report.nodes == ["node:chem:reactor@v2"]
    data, nodes = staged(root, report.bundle_id)
    v2 = nodes["node__chem__reactor@v2.md"]
    assert v2.supersedes_version == 1 and v2.supersedes_dimension == "context"
    assert (
        "95 °C" in v2.sections["Context Projection"]
        and "80 °C" not in v2.sections["Context Projection"]
    )
    assert v2.context_projection.summary == CONTRA_TEXT
    assert [p["ref"] for p in data["patches"]] == ["node:chem:reactor@v1"]
    assert set(data["patches"][0]) == {"ref", "valid_to"}
    assert (root / "graph" / ".staging" / report.bundle_id / "bundle.diff.md").read_text().count(
        "```diff"
    ) == 1
    assert str(report.base_revision) == data["base_revision"] == "1"


def test_equal_authority_escalates_and_writes_no_node(world):
    root, store, _ = world
    seed(store)
    report = make_curator(world).run([item(CONTRA_TEXT, "doc")])
    assert report.nodes == []
    assert [e["reason"] for e in report.escalations] == ["equal_authority"]
    assert report.escalations[0]["ref"] == "node:chem:reactor@v1"
    _, nodes = staged(root, report.bundle_id)
    assert nodes == {}


def test_lower_authority_is_skipped_with_one_flag(world):
    root, store, _ = world
    seed(store)
    cur = make_curator(world)
    report = cur.run([item(CONTRA_TEXT, "slack")])
    assert report.nodes == [] and report.escalations == [] and report.events == []
    assert report.bundle_id is None and store.list_bundles() == []
    assert not (root / "graph" / ".staging").exists() or not any(
        (root / "graph" / ".staging").iterdir()
    )
    lines = [json.loads(x) for x in (root / "queue/flags/flags.jsonl").read_text().splitlines()]
    assert [(f["kind"], f["node_refs"]) for f in lines] == [
        ("contradiction_rejected", ["node:chem:reactor"])
    ]
    cur.run([item(CONTRA_TEXT, "slack")])  # same chunk again: the flag is not duplicated
    assert len((root / "queue/flags/flags.jsonl").read_text().splitlines()) == 1


# -- scopes (R5(d)) --------------------------------------------------------------------------


def env(scopes):
    return SourceEnvelope(
        source_id="s",
        source_type="doc",
        acl_scopes=scopes,
        path="p",
        text="t",
        sha256="0" * 64,
        fetched_at=NOW,
    )


def test_derive_scopes():
    team = Node.model_validate(node_data())
    assert derive_scopes(None, env(["public"])) == ["public"]
    assert derive_scopes(team, env(["public"])) == ["team"]
    assert derive_scopes(team, env(["team"])) == ["team"]
    assert derive_scopes(None, env([])) == ["instance"]
    with pytest.raises(ScopeConflict):
        derive_scopes(team, env(["restricted:leadership"]))
    assert narrow_scopes(["team", "ops"], ["ops", "x"]) == ["ops"]
    assert narrow_scopes(["public"], ["ops"]) == ["ops"]
    assert narrow_scopes(["team"], ["ops"]) is None


def test_differing_non_public_scopes_escalate(world):
    root, store, _ = world
    seed(store)
    report = make_curator(world).run(
        [item(CONTRA_TEXT, "decision_record", scopes=("restricted:leadership",))]
    )
    assert report.nodes == [] and [e["reason"] for e in report.escalations] == ["scope_conflict"]


def flag(flag_id, scopes, kind="gap", refs=()):
    return GapFlag(
        flag_id=flag_id,
        ts=NOW,
        kind=kind,
        effective_scopes=list(scopes),
        intent="answer",
        node_refs=list(refs),
        detail="d",
        graph_revision="1",
    )


def test_resolved_flag_narrows_the_node_scopes(world):
    root, store, _ = world
    seed(store, acl_scopes=["team", "ops"])
    append_flag(root, flag("flag:g1", ["ops", "other"]))
    report = make_curator(world).run(
        [item(CONTRA_TEXT, "decision_record", scopes=("team", "ops"))], ["flag:g1"]
    )
    _, nodes = staged(root, report.bundle_id)
    assert nodes["node__chem__reactor@v2.md"].acl_scopes == ["ops"]
    append_flag(root, flag("flag:g2", ["elsewhere"]))
    again = make_curator(world).run(
        [item(CONTRA_TEXT, "decision_record", scopes=("team", "ops"), chunk="c2")], ["flag:g2"]
    )
    assert again.nodes == [] and again.escalations[0]["reason"] == "scope_conflict"
    with pytest.raises(UnknownFlag):
        make_curator(world).run([], ["flag:nope"])


# -- synthesis (R2) --------------------------------------------------------------------------


def synth(world):
    return TemplateFillSynthesizer(TemplateRegistry.load(world[0] / "canon"))


def test_new_node_id_and_provenance(world):
    root, _, clock = world
    text = "Catalyst loading is fixed for screening."
    src = SourceEnvelope(
        source_id="src:9",
        source_type="doc",
        acl_scopes=["team"],
        path="a.md",
        text=text,
        sha256=sha(text),
        fetched_at=NOW,
    )
    claim = decompose(text)[0]
    route = Route(RouteLabel.NOVEL_EXTENSION)
    tpl = synth(world).registry.templates[DC]
    meta = {"section_path": "Screening Plan > Catalysts", "text": text, "domain": "chem"}
    node = synth(world).synthesize([(claim, route)], None, tpl, src, meta, clock)
    assert (node.id, node.version, node.supersedes_version) == ("node:chem:screening-plan", 1, None)
    assert node.provenance[0].quote_snippet == text and node.context_projection.summary == text
    default = synth(world).synthesize([(claim, route)], None, tpl, src, {"text": text}, clock)
    assert default.id == "node:general:a"


def test_novel_extension_on_a_matched_node_appends(world):
    root, store, clock = world
    matched = seed(store)
    text = "Pressure is logged every minute."
    src = SourceEnvelope(
        source_id="src:3",
        source_type="doc",
        acl_scopes=["team"],
        path="a.md",
        text=text,
        sha256=sha(text),
        fetched_at=NOW,
    )
    claim = decompose(text)[0]
    node = synth(world).synthesize(
        [(claim, Route(RouteLabel.NOVEL_EXTENSION, "node:chem:reactor@v1"))],
        matched,
        synth(world).registry.templates[DC],
        src,
        {"text": text},
        clock,
    )
    assert node.version == 2 and node.supersedes_version is None
    assert node.sections["Context Projection"].endswith(text) and len(node.provenance) == 2


def test_neutral_claim_extends_the_aligned_node_else_builds_a_new_one(world):
    root, store, _ = world
    seed(store)
    report = make_curator(world).run([item("The reactor is monitored at 80 °C.")])
    (route,) = report.routes
    assert route["label"] == "NOVEL_EXTENSION" and route["outcome"] == "extend"
    assert route["matched_ref"] == "node:chem:reactor@v1"
    assert report.nodes == ["node:chem:reactor@v2"]
    _, nodes = staged(root, report.bundle_id)
    assert nodes["node__chem__reactor@v2.md"].version == 2
    other = make_curator(world).run(
        [item("Catalyst loading is fixed for screening.", section="Screening", chunk="c2")]
    )
    (route,) = other.routes
    assert route["outcome"] == "new" and route["matched_ref"] is None
    assert other.nodes and other.nodes[0].endswith("@v1")


def test_missing_owner_role_is_incomplete_and_escalates(world):
    root, store, clock = world
    text = "Weigh the reagent carefully before use."
    src = SourceEnvelope(
        source_id="src:4",
        source_type="doc",
        acl_scopes=["team"],
        path="a.md",
        text=text,
        sha256=sha(text),
        fetched_at=NOW,
    )
    claim = decompose(text)[0]
    tpl = synth(world).registry.templates[KS]
    with pytest.raises(SynthesisIncomplete, match="owner_role"):
        synth(world).synthesize(
            [(claim, Route(RouteLabel.NOVEL_EXTENSION))], None, tpl, src, {"text": text}, clock
        )
    report = make_curator(world, default_template=KS).run([item(text, sid="src:4")])
    assert report.nodes == []
    assert [e["reason"] for e in report.escalations] == ["synthesis_incomplete"]
    assert report.events[0]["trigger"] == "escalate"


def test_labelled_lines_fill_the_kinetic_projection(world):
    text = (
        "Weigh the reagent carefully before use.\n"
        "Owner: Process Chemist\nDecision authority: Lab Lead"
    )
    report = make_curator(world, default_template=KS).run([item(text, sid="src:5")])
    assert len(report.nodes) == 1, report.escalations
    _, nodes = staged(world[0], report.bundle_id)
    node = next(iter(nodes.values()))
    assert node.kinetic_projection.owner_role == "Process Chemist"
    assert "Owner: Process Chemist" in node.sections["Kinetic Projection"]
    assert node.self_cross_relations[0].relation == "governs_execution"
    assert node.trust_state == "HITL"


# -- approval (R3, R12) ----------------------------------------------------------------------


def novel_bundle(world, flags=()):
    report = make_curator(world).run([item("Catalyst loading is fixed for screening.")], flags)
    assert report.nodes, report.escalations
    return report


def test_approve_refuses_agents_and_a_missing_confirmer(world):
    root, store, _ = world
    report = novel_bundle(world)
    for actor, confirmer in (("agent:curator", lambda s: True), ("human:tj", None)):
        with pytest.raises(CanonViolation):
            approve(root, report.bundle_id, actor, confirmer, store=store)
    with pytest.raises(CanonViolation):
        approve(root, report.bundle_id, "human:tj", lambda s: False, store=store)
    assert store.current().revision == 0 and store.list_bundles() == [report.bundle_id]


def test_approve_refuses_on_canon_drift(world):
    root, store, _ = world
    report = novel_bundle(world)
    tpl = root / "canon" / "templates" / "domain_concept.yaml"
    tpl.write_text(tpl.read_text() + "\n# tampered\n")
    with pytest.raises(CanonDrift):
        approve(root, report.bundle_id, "human:tj", lambda s: True, store=store)
    assert store.current().revision == 0


def test_resolving_a_ratification_missing_flag_balances_the_count(world):
    root, _, _ = world
    append_flag(root, flag("flag:r1", ["team"], kind="ratification_missing", refs=["n1"]))
    nodes = {"n1": DC}
    assert unresolved_flags(root, DC, nodes) == 1
    attributed = _attributed_resolving(root, DC, nodes, {"flag:r1"})
    assert unresolved_flags(root, DC, nodes) - attributed == 0


def test_approve_promotes_records_trust_and_resolves_flags(world):
    root, store, clock = world
    append_flag(root, flag("flag:g1", ["team"]))
    append_flag(root, flag("flag:g2", ["team"]))
    report = novel_bundle(world, ["flag:g1", "flag:g2"])
    seen = []
    rev = approve(
        root,
        report.bundle_id,
        "human:tj",
        lambda s: seen.append(s) or True,
        clock=clock,
        store=store,
    )
    assert rev == 1 and store.current().revision == 1 and len(seen) == 1
    assert read_resolved_ids(root) == {"flag:g1", "flag:g2"}
    lines = [
        json.loads(x) for x in (root / "queue/flags/resolutions.jsonl").read_text().splitlines()
    ]
    assert [(r["resolution"], r["actor"], r["bundle_id"]) for r in lines] == [
        ("resolved", "human:tj", report.bundle_id)
    ] * 2
    entry = ledger_of(store)["templates"][DC]
    assert (entry["total_runs"], entry["consecutive_passes"]) == (1, 1)
    assert store.read(frozenset({"team"})).nodes[0].id == "node:general:reactor"


def test_approve_refuses_a_bundle_with_a_rejected_node(world):
    root, store, _ = world
    report = novel_bundle(world)
    path = root / "graph" / ".staging" / report.bundle_id / "bundle.json"
    data = json.loads(path.read_text())
    ref = next(iter(data["verdicts"]["nodes"]))
    data["verdicts"]["nodes"][ref]["verdict"] = "REJECT"
    path.write_text(json.dumps(data))
    with pytest.raises(ApprovalRefused):
        approve(root, report.bundle_id, "human:tj", lambda s: True, store=store)


def test_approved_bundle_applies_the_demotion_events(world):
    root, store, clock = world
    seed(store)
    set_hotl(store, DC, clock)
    report = make_curator(world).run([item(CONTRA_TEXT, "doc")])
    approve(root, report.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    entry = ledger_of(store)["templates"][DC]
    assert entry["state"] == "HITL" and entry["contradictions"] == 1


def test_stale_node_bearing_demotion_is_carried_forward_not_lost(world):
    from hakf.store.base import RevisionConflict

    root, store, clock = world
    seed(store)
    set_hotl(store, DC, clock)
    b1 = make_curator(world).run([item(CONTRA_TEXT, "decision_record")])
    assert b1.nodes and b1.events
    b2 = make_curator(world).run([item("Catalyst loading is fixed for screening.", chunk="c2")])
    approve(root, b2.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    rev = store.current().revision
    with pytest.raises(RevisionConflict, match="carried"):
        approve(root, b1.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    assert store.current().revision == rev  # the stale nodes are refused
    carried = [b for b in store.list_bundles() if b != b1.bundle_id]
    assert len(carried) == 1
    data, nodes = staged(root, carried[0])
    assert not nodes and data["verdicts"]["events"] == b1.events
    # idempotent: a second attempt reuses the carried bundle
    with pytest.raises(RevisionConflict):
        approve(root, b1.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    assert [b for b in store.list_bundles() if b != b1.bundle_id] == carried
    # HOTL stays blocked until the carried bundle is approved
    b3 = make_curator(world).run([item("Solvent volume is fixed.", chunk="c3", section="Solvent")])
    if b3.nodes:
        with pytest.raises(NeedsHuman):
            auto_promote(root, b3.bundle_id, clock, store=store)
    approve(root, carried[0], "human:tj", lambda s: True, clock=clock, store=store)
    entry = ledger_of(store)["templates"][DC]
    assert entry["state"] == "HITL" and entry["contradictions"] == 1
    with pytest.raises(RevisionConflict):  # no double count, no new bundle after promotion
        approve(root, b1.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    assert ledger_of(store)["templates"][DC]["contradictions"] == 1
    assert carried[0] not in store.list_bundles()


def _stale_pair(world):
    """Stage a node-bearing contradiction (b1), then make its base stale with another promote."""
    root, store, clock = world
    seed(store)
    set_hotl(store, DC, clock)
    b1 = make_curator(world).run([item(CONTRA_TEXT, "decision_record")])
    assert b1.nodes and b1.events
    b2 = make_curator(world).run([item("Catalyst loading is fixed for screening.", chunk="c2")])
    approve(root, b2.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    return b1


def _approve_in_child(root, barrier, bundle_id, out):
    from hakf.store.base import RevisionConflict

    barrier.wait(30)
    try:
        approve(root, bundle_id, "human:tj", lambda s: True, clock=FixedClock(NOW))
        out.put("approved")
    except RevisionConflict as exc:
        out.put(str(exc))


def test_two_processes_approving_one_stale_bundle_carry_it_once(world):
    import multiprocessing
    import re

    root, store, clock = world
    b1 = _stale_pair(world)
    ctx = multiprocessing.get_context("fork")
    barrier, out = ctx.Barrier(2), ctx.Queue()
    procs = [
        ctx.Process(target=_approve_in_child, args=(root, barrier, b1.bundle_id, out))
        for _ in range(2)
    ]
    for p in procs:
        p.start()
    messages = [out.get(timeout=60) for _ in procs]
    for p in procs:
        p.join(30)
        assert p.exitcode == 0
    named = {m: re.search(r"bundle (b-\S+?):", m) for m in messages}
    assert all(named.values()), messages
    ids = {m.group(1) for m in named.values()}
    carried = [b for b in store.list_bundles() if b != b1.bundle_id]
    assert len(ids) == 1 and carried == list(ids)
    approve(root, carried[0], "human:tj", lambda s: True, clock=clock, store=store)
    entry = ledger_of(store)["templates"][DC]
    assert entry["state"] == "HITL" and entry["contradictions"] == 1  # one demotion, not two


def test_two_stale_bundles_with_the_same_events_share_one_carried_bundle(world):
    from hakf.store.base import RevisionConflict

    root, store, clock = world
    b1 = _stale_pair(world)
    data, nodes = staged(root, b1.bundle_id)
    twin = store.stage_bundle(
        {
            "base_revision": data["base_revision"],
            "actor": data["actor"],
            "route": data["route"],
            "verdicts": data["verdicts"],
        },
        list(nodes.values()),
        [],
        [],
    )
    for stale in (b1.bundle_id, twin):
        with pytest.raises(RevisionConflict, match="carried"):
            approve(root, stale, "human:tj", lambda s: True, clock=clock, store=store)
    carried = [b for b in store.list_bundles() if b not in (b1.bundle_id, twin)]
    assert len(carried) == 1
    assert staged(root, carried[0])[0]["verdicts"]["carry_key"]
    assert (root / "graph" / ".staging" / twin / "carried_to").read_text() == carried[0]


def test_a_carried_bundle_cannot_be_discarded(world):
    from hakf.curate.discard import DiscardRefused, discard
    from hakf.store.base import RevisionConflict

    root, store, clock = world
    b1 = _stale_pair(world)
    with pytest.raises(RevisionConflict, match="carried"):
        approve(root, b1.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    (carried,) = [b for b in store.list_bundles() if b != b1.bundle_id]
    with pytest.raises(DiscardRefused):  # it carries R4 events: a demotion cannot be discarded
        discard(root, carried, "human:tj", lambda s: True, "no", clock=clock, store=store)


def test_a_node_free_escalation_bundle_still_approves(world):
    root, store, clock = world
    seed(store)
    bid = store.stage_bundle(
        {
            "base_revision": store.current().revision,
            "actor": "curator",
            "route": "human",
            "verdicts": {"nodes": {}, "escalations": [], "events": []},
        },
        [],
        [],
        [],
    )
    rev = approve(root, bid, "human:tj", lambda s: True, clock=clock, store=store)
    assert rev == store.current().revision == 2


# -- HOTL auto-promotion ---------------------------------------------------------------------


def test_hitl_bundle_needs_a_human(world):
    root, store, clock = world
    report = novel_bundle(world)
    assert report.route == "human"
    with pytest.raises(NeedsHuman, match="not HOTL"):
        auto_promote(root, report.bundle_id, clock, store=store)
    assert store.current().revision == 0 and not (root / "queue/notifications.jsonl").exists()


def test_all_hotl_unanimous_bundle_auto_promotes_with_one_notification(world):
    root, store, clock = world
    set_hotl(store, DC, clock)
    report = novel_bundle(world)
    _, nodes = staged(root, report.bundle_id)
    assert report.route == "hotl_auto" and next(iter(nodes.values())).trust_state == "HOTL"
    before = store.current().revision
    rev = auto_promote(root, report.bundle_id, clock, store=store)
    assert rev == before + 1
    note = [json.loads(x) for x in (root / "queue/notifications.jsonl").read_text().splitlines()]
    assert len(note) == 1
    assert (note[0]["kind"], note[0]["bundle_id"], note[0]["template_id"]) == (
        "hotl_promoted",
        report.bundle_id,
        DC,
    )


def test_hotl_bundle_with_an_escalation_needs_a_human(world):
    root, store, clock = world
    seed(store)
    set_hotl(store, DC, clock)
    report = make_curator(world).run(
        [
            item(CONTRA_TEXT, "doc"),  # equal authority: escalates
            item("Catalyst loading is fixed for screening.", section="Screening", chunk="c2"),
        ]
    )
    assert report.nodes and report.escalations
    with pytest.raises(NeedsHuman, match="escalation"):
        auto_promote(root, report.bundle_id, clock, store=store)


def test_hotl_bundle_touching_canon_needs_a_human(world):
    root, store, clock = world
    set_hotl(store, DC, clock)
    report = novel_bundle(world)
    path = next((root / "graph" / ".staging" / report.bundle_id / "nodes").glob("*.md"))
    path.write_text(path.read_text().replace("tier: 1", "tier: 0"))
    with pytest.raises(NeedsHuman, match="Canon"):
        auto_promote(root, report.bundle_id, clock, store=store)


def test_pending_escalation_survives_another_promote_and_blocks_hotl(world):
    root, store, clock = world
    seed(store)
    set_hotl(store, DC, clock)
    b1 = make_curator(world).run([item(CONTRA_TEXT, "doc")])  # equal authority: node-free, pending
    assert b1.nodes == [] and b1.events and b1.bundle_id
    b2 = make_curator(world).run(
        [item("Catalyst loading is fixed for screening.", section="Screening", chunk="c2")]
    )
    assert b2.route == "hotl_auto"
    with pytest.raises(NeedsHuman, match="pending escalation or demotion"):
        auto_promote(root, b2.bundle_id, clock, store=store)  # HOTL does not pass the escalation
    approve(root, b2.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    approve(root, b1.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)  # re-based
    entry = ledger_of(store)["templates"][DC]
    assert entry["state"] == "HITL" and entry["contradictions"] == 1


# -- human edit ------------------------------------------------------------------------------


def test_record_human_edit_demotes_and_records_distance(world):
    root, store, clock = world
    set_hotl(store, DC, clock)
    for actor, confirmer in (("agent:x", lambda s: True), ("human:tj", None)):
        with pytest.raises(CanonViolation):
            record_human_edit(root, DC, 0.2, actor, confirmer, clock=clock, store=store)
    assert ledger_of(store)["templates"][DC]["state"] == "HOTL"
    result = record_human_edit(root, DC, 0.25, "human:tj", lambda s: True, clock=clock, store=store)
    entry = ledger_of(store)["templates"][DC]
    assert result.demoted and result.revision == store.current().revision
    assert entry["state"] == "HITL" and entry["human_edit_distance"] == 0.25
    assert entry["human_overrides"] == 1
    with pytest.raises(TrustError):
        record_human_edit(root, "tpl:nope:v1", 0.1, "human:tj", lambda s: True, store=store)


# -- an extension retires its parent, with no validity overlap (slice 17, R43) -----------------


@pytest.fixture
def ticking(tmp_path):
    """A world whose clock steps one minute per read, so a second clock read would show."""
    clock = FixedClock(NOW, timedelta(minutes=1))
    init_instance(tmp_path, "human:test", lambda _s: True, clock)
    return tmp_path, GitMarkdownStore.init(tmp_path, clock), clock


def test_extension_retires_its_parent_with_no_overlap(ticking):
    root, store, clock = ticking
    seed(store)
    old = store.current()
    v1_file = old.path / "nodes" / "node__chem__reactor@v1.md"
    before = v1_file.read_bytes()
    report = make_curator(ticking).run([item("The reactor is monitored at 80 °C.")])
    assert report.routes[0]["outcome"] == "extend"
    data, nodes = staged(root, report.bundle_id)
    v2 = nodes["node__chem__reactor@v2.md"]
    assert v2.supersedes_version is None
    assert data["patches"] == [
        {"ref": "node:chem:reactor@v1", "valid_to": v2.valid_from.isoformat()}
    ]
    rev = approve(root, report.bundle_id, "human:tj", lambda s: True, clock=clock, store=store)
    new = store.current()
    assert new.revision == rev
    parent = load_node(new.path / "nodes" / "node__chem__reactor@v1.md")
    assert parent.valid_to == v2.valid_from
    assert v1_file.read_bytes() == before  # the old snapshot is untouched
    scopes = frozenset({"team"})
    view = store.read(scopes, v2.valid_from)
    assert [(n.id, n.version) for n in view.nodes] == [("node:chem:reactor", 2)]
    from tests.contract.store_contract import ROOT

    constitution = TemplateRegistry.load(ROOT / "src" / "hakf" / "_data" / "canon").constitution
    packet = ContextCompiler(constitution).compile(
        view, "reactor 80 °C", None, 2048, scopes, v2.valid_from
    )
    versions = {i.version for i in packet.items if i.node_id == "node:chem:reactor"}
    assert versions == {2}


def test_supersession_patch_takes_the_child_valid_from(ticking):
    root, store, _ = ticking
    seed(store)
    report = make_curator(ticking).run([item(CONTRA_TEXT, "decision_record")])
    data, nodes = staged(root, report.bundle_id)
    v2 = nodes["node__chem__reactor@v2.md"]
    assert v2.supersedes_version == 1 and v2.supersedes_dimension == "context"
    assert data["patches"] == [
        {"ref": "node:chem:reactor@v1", "valid_to": v2.valid_from.isoformat()}
    ]


def test_a_new_node_carries_no_patch(ticking):
    root, store, _ = ticking
    seed(store)
    report = make_curator(ticking).run(
        [item("Catalyst loading is fixed for screening.", section="Screening", chunk="c2")]
    )
    data, _ = staged(root, report.bundle_id)
    assert report.routes[0]["outcome"] == "new" and data["patches"] == []


def test_a_clock_regression_escalates_and_is_never_clamped(ticking):
    root, store, _ = ticking
    seed(store, valid_from=datetime(2027, 1, 1, tzinfo=timezone.utc).isoformat())
    report = make_curator(ticking).run([item("The reactor is monitored at 80 °C.")])
    assert report.nodes == [] and report.events == []
    assert [e["reason"] for e in report.escalations] == ["validity_regression"]
    assert (
        report.bundle_id is None
        or not (root / "graph" / ".staging" / report.bundle_id).exists()
        or (staged(root, report.bundle_id)[0]["patches"] == [])
    )


# -- the Kinetic Projection body on a new version (OPR.0.3.2.7, D32-0401) -----------------------

PRIOR_OWNER = "Process Chemistry Lead"
PRIOR_AUTH = "lab_lead_decides_exceptions"
STEPS = "1. Weigh the reagent carefully.\n2. Record the reagent mass."
LABELS = f"Owner: {PRIOR_OWNER}\nDecision authority: {PRIOR_AUTH}"
EXTENSION = "Pressure is logged every minute."


def kinetic_node(body, owner=PRIOR_OWNER):
    fact = "The reactor runs at 80 °C."
    return Node.model_validate(
        node_data(
            node_family="sop",
            dimensions=["context", "kinetic"],
            template_id=KS,
            valid_from=T0.isoformat(),
            context_projection={"summary": fact},
            kinetic_projection={"owner_role": owner, "decision_authority": PRIOR_AUTH},
            sections={"Context Projection": fact, "Kinetic Projection": body},
        )
    )


def next_version(
    world,
    matched,
    claim,
    label=RouteLabel.NOVEL_EXTENSION,
    labelled="",
    section="Kinetic Projection",
):
    """Synthesize ``matched`` + 1 from one claim routed at ``section``."""
    text = f"{claim}\n{labelled}"
    src = SourceEnvelope(
        source_id="src:7",
        source_type="decision_record",
        acl_scopes=["team"],
        path="a.md",
        text=text,
        sha256=sha(text),
        fetched_at=NOW,
    )
    route = Route(label, "node:chem:reactor@v1", section=section)
    made = synth(world)
    return made.synthesize(
        [(Claim(claim), route)], matched, made.registry.templates[KS], src, {"text": text}, world[2]
    )


def test_kinetic_body_keeps_its_steps_after_an_append(world):
    node = next_version(world, kinetic_node(STEPS), EXTENSION)
    assert node.sections["Kinetic Projection"] == f"{STEPS}\n\n{EXTENSION}"


def test_kinetic_superseding_claim_replaces_its_sentence_only(world):
    claim = "Record the reagent mass and the lot number."
    node = next_version(world, kinetic_node(STEPS), claim, RouteLabel.CONTRADICTION)
    assert node.sections["Kinetic Projection"] == f"1. Weigh the reagent carefully.\n2. {claim}"
    assert node.supersedes_dimension == "kinetic"


def test_kinetic_source_owner_updates_the_first_owner_line_in_place(world):
    body = f"- Owner: {PRIOR_OWNER}\n- Weigh the reagent carefully.\nOwner: A later duplicate"
    node = next_version(world, kinetic_node(body), EXTENSION, labelled="Owner: Pilot Plant Lead")
    assert node.sections["Kinetic Projection"] == (
        "- Owner: Pilot Plant Lead\n- Weigh the reagent carefully.\nOwner: A later duplicate"
        f"\n\n{EXTENSION}"
    )
    assert node.kinetic_projection.owner_role == "Pilot Plant Lead"
    assert node.kinetic_projection.decision_authority == PRIOR_AUTH


def test_kinetic_source_owner_is_appended_when_the_body_has_none(world):
    node = next_version(world, kinetic_node(STEPS), EXTENSION, labelled="Owner: Pilot Plant Lead")
    assert node.sections["Kinetic Projection"] == (
        f"{STEPS}\n\n{EXTENSION}\nOwner: Pilot Plant Lead"
    )


def test_kinetic_appended_labels_put_owner_before_authority(world):
    labelled = "Decision authority: plant_lead_decides\nOwner: Pilot Plant Lead"
    node = next_version(world, kinetic_node(STEPS), EXTENSION, labelled=labelled)
    assert node.sections["Kinetic Projection"] == (
        f"{STEPS}\n\n{EXTENSION}\nOwner: Pilot Plant Lead\nDecision authority: plant_lead_decides"
    )


def test_kinetic_source_stating_the_prior_values_leaves_the_body_alone(world):
    node = next_version(world, kinetic_node(STEPS), EXTENSION, labelled=LABELS)
    assert node.sections["Kinetic Projection"] == f"{STEPS}\n\n{EXTENSION}"


def test_kinetic_owner_line_taken_by_a_superseding_claim_is_restored(world):
    # The sentence end lets ``_replace`` take the Owner line alone (claims join a paragraph).
    owner = "Process Chemistry Lead."
    body = f"Owner: {owner}\nDecision authority: {PRIOR_AUTH}"
    claim = "The Process Chemistry Lead is not the owner."
    node = next_version(world, kinetic_node(body, owner=owner), claim, RouteLabel.CONTRADICTION)
    assert node.sections["Kinetic Projection"] == (
        f"{claim}\nDecision authority: {PRIOR_AUTH}\nOwner: {owner}"
    )


def test_kinetic_empty_label_line_never_swallows_the_next_line(world):
    body = "Owner:\n- Weigh the reagent carefully."
    node = next_version(world, kinetic_node(body), EXTENSION)
    assert node.sections["Kinetic Projection"] == f"{body}\n\n{EXTENSION}"


def test_kinetic_whitespace_only_body_gets_the_two_lines(world):
    # The claim goes to the Context Projection, so the Kinetic body is still blank in _kinetic.
    node = next_version(world, kinetic_node("   \n "), EXTENSION, section="Context Projection")
    assert node.sections["Kinetic Projection"] == LABELS


def test_kinetic_numbered_steps_of_a_new_version_stay_packet_steps(world):
    root, store, clock = world
    matched = kinetic_node(STEPS)
    publish(store, [matched])
    node = next_version(world, matched, EXTENSION)
    patch = {"ref": "node:chem:reactor@v1", "valid_to": node.valid_from.isoformat()}
    publish(store, [node], patches=[patch])
    scopes = frozenset({"team"})
    compiler = ContextCompiler(synth(world).registry.constitution)
    packet = compiler.compile(
        store.read(scopes, NOW), "reactor weigh reagent", None, 4096, scopes, NOW, None
    )
    steps = [i.text for i in packet.items if i.kind == "kinetic_step"]
    assert steps[1:] == ["Weigh the reagent carefully.", "Record the reagent mass."]
    assert steps[0].startswith(f"Owner role: {PRIOR_OWNER}. ")
