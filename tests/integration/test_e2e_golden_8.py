"""The Golden 8 (mission release-0.3.1 §5.5, US-316..US-319): eight offline end-to-end scenarios.

Every test builds its own instance from a ``tmp_path`` copy of the checked-in
``examples/chem-cat-opt-v1`` (never the directory itself), publishes the gold graph where a
scenario needs a published world, and drives the existing verbs in process with the mock NLI scorer,
the mock judge panel and an injected confirmer. Nothing here touches the network or ``src/``.

A failing scenario that is not caused by this file or the conftest change is a product defect: mark
it ``xfail(strict=True)`` with the defect id, write the repro in the mission NOTES, and hand the
slice to the lead for a replan (R31-07). No test here may be skipped or xfail at PASS.
"""

import json
import shutil
import threading
import time
from pathlib import Path

import pytest

from evals.corpus import LATER_SOURCES, load_gold, publish_gold
from hakf.core.canon import CanonGuard, CanonViolation
from hakf.core.clock import FixedClock
from hakf.core.context import HeuristicCounter, usable_budget
from hakf.core.ids import version_ref
from hakf.core.templates import TemplateRegistry
from hakf.curate.approve import auto_promote, record_human_edit
from hakf.curate.bootstrap import bootstrap
from hakf.curate.claims import Claim
from hakf.curate.nli import MockNLIScorer, pair_key
from hakf.curate.quantities import numeric_divergence
from hakf.curate.retrieval import HybridNodeIndex
from hakf.curate.triage import RouteLabel, StageBTriageEngine, TriageConfig
from hakf.gates.judge import JudgeContext
from hakf.mcp_server import Surface
from hakf.queue.flags import read_flags
from hakf.queue.resolutions import read_resolved_ids, unresolved_flags
from tests.integration.conftest import (
    ACTOR,
    START,
    World,
    confirm_yes,
    make_world,
)
from tests.integration.test_golden_slice import add_generated_root, one_bundle

CHEM = Path(__file__).resolve().parents[2] / "examples" / "chem-cat-opt-v1"
RESTRICTED_SCOPE = "restricted:comp-chem-leads"
RESTRICTED_NODE = "node:chem:restricted-negative-results-ledger"
INTER_EDGE = "edge:chem:003"  # restricted ledger <-> the public campaign-review SOP
CAMPAIGN_SOP = "node:chem:campaign-review-sop"
DESCRIPTOR_SOP = "node:chem:descriptor-reliability-sop"
SIGNOFF_SOP = "node:chem:transition-state-signoff-sop"
AIMNET_NODE = "node:chem:aimnet2-nse-accuracy-evidence"
BAX_NODE = "node:chem:bax-hydrogenolysis-evidence"
SOP_TEMPLATE = "tpl:kinetic_sop:v1"
GAP_SOURCE = "sources/papers/dalmau-descriptor-limits.md"
DECISION_SOURCE = "sources/decisions/relax-descriptor-review.md"
TRANSCRIPT_SOURCE = "sources/transcripts/2026-11-20-screening-sync.vtt"
READERS = 32
EXTRA_READS = 20


def chem_world(tmp_path: Path, *, gold: bool = False) -> World:
    """A fresh instance copy with the later sources held back; ``gold`` publishes revision 1.

    With ``gold`` the seed sources are also ingested once, so later ``ingest`` calls return only
    what arrives afterwards.
    """
    world = make_world(tmp_path / "instance", example=CHEM, later_sources=LATER_SOURCES)
    if gold:
        assert publish_gold(world.root, store=world.store, clock=world.clock) == 1
        assert world.ingest(), "the seed sources are new to a fresh state store"
    return world


def latest(world: World, node_id: str):
    return max((n for n in world.nodes() if n.id == node_id), key=lambda n: n.version)


def dump(result) -> str:
    return json.dumps(result.model_dump(mode="json"))


# -- G1 ---------------------------------------------------------------------------------------


def test_e2e_01_cold_start_bootstrap_and_packet_budget(tmp_path):
    world = chem_world(tmp_path)
    assert world.store.current().revision == 0 and world.nodes() == []

    report = bootstrap(world.root, cap=8, clock=world.clock, store=world.store)
    assert report.bundle_id and not report.escalations
    assert 0 < len(report.nodes) <= 8
    assert world.store.current().revision == 0  # staging publishes nothing

    assert world.approve(report.bundle_id) == 1
    nodes = world.nodes()
    assert {version_ref(n.id, n.version) for n in nodes} == set(report.nodes)
    assert all(n.acl_scopes == ["public"] for n in nodes)  # the restricted root is never seeded
    # The compiled graph carries exactly the self_cross edges the nodes declare.
    graph = json.loads((world.store.current().path / "hypergraph.json").read_text("utf-8"))
    compiled = {e["id"] for e in graph["edges"] if e["relation"] != "supersedes"}
    declared = {
        f"compiled:self_cross:{version_ref(n.id, n.version)}:{r.relation}"
        for n in nodes
        for r in n.self_cross_relations
    }
    assert compiled == declared

    result = world.surface("public").assemble_context_packet(
        "screening descriptor reliability and level of theory", token_budget=1200
    )
    assert result.revision == 1 and result.packet is not None
    total = sum(HeuristicCounter().count(i.text) for i in result.packet.items)
    assert 0 < total <= usable_budget(1200) <= 1200


# -- G2 ---------------------------------------------------------------------------------------


def test_e2e_02_gap_flag_and_routing(tmp_path):
    world = chem_world(tmp_path, gold=True)
    sop = latest(world, DESCRIPTOR_SOP)
    assert sop.self_cross_relations  # the gold SOP declares governs_execution
    graph = json.loads((world.store.current().path / "hypergraph.json").read_text("utf-8"))
    assert f"compiled:self_cross:{DESCRIPTOR_SOP}@v1:governs_execution" in {
        e["id"] for e in graph["edges"]
    }

    etag = world.store.current().etag
    flag = world.surface("public").flag_knowledge_gap(
        "when may a cheap descriptor be trusted outside its validated chemistry",
        [DESCRIPTOR_SOP],
        "no guidance on the classes of system where cheap descriptors fail",
    )
    assert flag.accepted and flag.flag_id and flag.revision == 1
    flags = read_flags(world.root)
    assert [f["flag_id"] for f in flags] == [flag.flag_id]  # one appended line
    assert flags[0]["kind"] == "gap" and flags[0]["node_refs"] == [DESCRIPTOR_SOP]
    assert world.store.current().etag == etag and world.store.current().revision == 1

    world.add_source(GAP_SOURCE)  # the gap-closing paper arrives
    items = world.ingest()
    assert items and {i.payload["source_type"] for i in items} == {"doc"}
    report = world.curate(items, [flag.flag_id])
    assert report.bundle_id and report.nodes
    manifest = json.loads(
        (world.root / "graph" / ".staging" / report.bundle_id / "bundle.json").read_text("utf-8")
    )
    assert manifest["resolves_flags"] == [flag.flag_id]
    assert world.store.current().revision == 1  # still staged
    assert flag.flag_id not in read_resolved_ids(world.root)

    assert world.approve(report.bundle_id) == 2
    assert flag.flag_id in read_resolved_ids(world.root)
    nodes = {n.id: n for n in world.nodes()}
    assert unresolved_flags(world.root, SOP_TEMPLATE, nodes) == 0


# -- G3 ---------------------------------------------------------------------------------------


class _Forced(MockNLIScorer):
    """A MockNLIScorer table that calls every (node text, claim) pair a strong entailment."""

    def __init__(self, index: HybridNodeIndex, claim: str):
        table = {pair_key(text, claim): [8.0, 0.0, 0.0] for text in index.texts.values()}
        super().__init__(table=table)


def _route(index: HybridNodeIndex, claim: str):
    engine = StageBTriageEngine(index, _Forced(index, claim), TriageConfig())
    return engine.route(Claim(claim))


def _only(index: HybridNodeIndex, node_id: str) -> HybridNodeIndex:
    return HybridNodeIndex([n for n in index.nodes.values() if n.id == node_id])


def test_e2e_03_stage_a_dedup_and_numeric_contradiction(tmp_path):
    """Dedup, then numeric contradiction on real corpus values (a) and on synthetic strings (b).

    Part (b) uses strings that belong to no node and cite no DOI: they are in-test literals, never
    published, never attached to a paper.
    """
    world = chem_world(tmp_path, gold=True)

    # Dedup: re-ingesting the same sources, and a byte-identical re-copy of a paper, adds no work.
    assert world.ingest() == []
    world.add_source("sources/papers/kalita-aimnet2-nse.md")
    assert world.ingest() == []

    gold_nodes, _ = load_gold(world.root)
    index = HybridNodeIndex(gold_nodes)

    # (a) corpus values, restated and mutated: the real value is read from the gold node.
    aimnet = next(n for n in gold_nodes if n.id == AIMNET_NODE)
    assert aimnet.context_projection.thresholds["irc_profile_mad_kcal_mol"] == 1.17
    aimnet_ref = _only(index, AIMNET_NODE)
    claim = (
        "Across the reaction-path profiles of a radical test set the overall mean absolute "
        "deviation is 2.40 kcal/mol against single-point reference energies."
    )
    route = _route(aimnet_ref, claim)
    assert (route.label, route.reason) == (RouteLabel.CONTRADICTION, "numeric")
    assert route.matched_ref == version_ref(AIMNET_NODE, 1)
    restated = claim.replace("2.40", "1.17")  # the unmutated restatement is not a contradiction
    assert _route(aimnet_ref, restated).label is RouteLabel.SKIP

    bax = next(n for n in gold_nodes if n.id == BAX_NODE)
    assert bax.context_projection.thresholds["intervention_soluble_yield_percent"] == 20
    bax_ref = _only(index, BAX_NODE)
    claim = (
        "In the third batch one run gave a soluble yield of only 35 %, the rest gaseous, and the "
        "authors stepped in to revise the algorithm and the design space."
    )
    route = _route(bax_ref, claim)
    assert (route.label, route.reason) == (RouteLabel.CONTRADICTION, "numeric")
    assert _route(bax_ref, claim.replace("35", "20")).label is RouteLabel.SKIP

    # (b) synthetic literals in an in-memory node that is never published.
    synthetic = aimnet.model_copy(
        update={
            "id": "node:synthetic:calibration",
            "provenance": [],
            "context_projection": aimnet.context_projection.model_copy(
                update={
                    "summary": (
                        "The barrier of the step is 22.5 kcal/mol and the enantiomeric excess "
                        "is at least 90.0 % for the selected ligand."
                    )
                }
            ),
            "sections": {},
        }
    )
    synth_index = HybridNodeIndex([synthetic])
    for claim in (
        "The barrier of the step is 28.0 kcal/mol and the enantiomeric excess is at least "
        "90.0 % for the selected ligand.",
        "The barrier of the step is 22.5 kcal/mol and the enantiomeric excess is at least "
        "80.0 % for the selected ligand.",
    ):
        route = _route(synth_index, claim)
        assert (route.label, route.reason) == (RouteLabel.CONTRADICTION, "numeric"), claim
    # 22.5 kcal/mol is 94.14 kJ/mol: a unit conversion is not a divergence.
    assert not numeric_divergence(
        "The barrier of the step is 94.14 kJ/mol for the selected ligand.",
        "The barrier of the step is 22.5 kcal/mol for the selected ligand.",
    )


# -- G4 ---------------------------------------------------------------------------------------


def test_e2e_04_authority_supersession_vs_equal_authority(tmp_path):
    world = chem_world(tmp_path, gold=True)
    ratifications = (world.root / "ratifications.jsonl").read_bytes()
    checked_in = (CHEM / "ratifications.jsonl").read_bytes()
    assert ratifications == checked_in  # the instance starts from the checked-in log

    # A ratified decision record outranks the policy doc: supersede on the kinetic dimension.
    world.add_source(DECISION_SOURCE, ratify=True)
    assert (world.root / "ratifications.jsonl").read_bytes() != ratifications  # copy only
    assert (CHEM / "ratifications.jsonl").read_bytes() == checked_in  # checked-in log untouched
    items = world.ingest()
    assert {i.payload["source_type"] for i in items} == {"decision_record"}
    report = world.curate(items)
    (supersede,) = [r for r in report.routes if r["outcome"] == "supersede"]
    assert supersede["label"] == RouteLabel.CONTRADICTION.value
    assert supersede["matched_ref"] == version_ref(DESCRIPTOR_SOP, 1)
    assert (supersede["new_authority"], supersede["prior_authority"]) == (4, 2)
    assert report.nodes == [version_ref(DESCRIPTOR_SOP, 2)]
    assert world.approve(report.bundle_id) == 2
    v1 = next(n for n in world.nodes() if n.id == DESCRIPTOR_SOP and n.version == 1)
    v2 = latest(world, DESCRIPTOR_SOP)
    assert v2.version == 2 and v2.supersedes_version == 1 and v2.supersedes_dimension == "kinetic"
    assert v1.valid_to is not None and v1.valid_to == v2.valid_from
    graph = json.loads((world.store.current().path / "hypergraph.json").read_text("utf-8"))
    (edge,) = [e for e in graph["edges"] if e["relation"] == "supersedes"]
    assert edge["id"] == f"compiled:supersedes:{version_ref(DESCRIPTOR_SOP, 2)}"

    # A transcript that contradicts a policy doc at equal authority escalates; nothing is written.
    world.add_source(TRANSCRIPT_SOURCE)
    items = world.ingest()
    assert [i.payload["source_type"] for i in items] == ["transcript"]
    before = (world.store.current().revision, world.store.current().etag)
    report = world.curate(items)
    (route,) = report.routes
    assert route["label"] == RouteLabel.CONTRADICTION.value and route["outcome"] == "escalate"
    assert route["matched_ref"] == version_ref(SIGNOFF_SOP, 1)
    assert (route["new_authority"], route["prior_authority"]) == (2, 2)
    (esc,) = report.escalations
    assert esc["reason"] == "equal_authority" and esc["ref"] == version_ref(SIGNOFF_SOP, 1)
    assert report.nodes == []
    assert (world.store.current().revision, world.store.current().etag) == before
    assert latest(world, SIGNOFF_SOP).version == 1 and latest(world, SIGNOFF_SOP).valid_to is None


# -- G5 ---------------------------------------------------------------------------------------


def test_e2e_05_parent_vs_candidate_regression_veto(tmp_path):
    world = chem_world(tmp_path, gold=True)
    parent = latest(world, DESCRIPTOR_SOP)
    ctx = JudgeContext(canon=TemplateRegistry.load(world.root / "canon"))
    ensemble = world.curator().ensemble
    assert ensemble.run(parent, None, ctx).verdict == "CONFIDENT_ACCEPT"  # the gold parent is sound
    before = (world.store.current().revision, world.store.current().etag)

    dropped = parent.kinetic_projection.model_copy(update={"decision_authority": ""})
    candidate = parent.model_copy(
        update={"version": 2, "supersedes_version": 1, "kinetic_projection": dropped}
    )
    result = ensemble.run(candidate, parent, ctx)
    assert result.verdict == "REJECT" and result.pairwise_ok is False
    assert result.regressions == ["template_complete"]

    # "must" -> "may" in the quoted policy sentence: the quote is no longer in the source.
    weakened = [
        p.model_copy(update={"quote_snippet": p.quote_snippet.replace("must", "may")})
        for p in parent.provenance
    ]
    assert weakened != parent.provenance
    candidate = parent.model_copy(update={"version": 2, "provenance": weakened})
    result = ensemble.run(candidate, parent, ctx)
    assert result.verdict == "REJECT" and result.pairwise_ok is False
    assert result.regressions == ["provenance_grounded"]

    assert (world.store.current().revision, world.store.current().etag) == before


# -- G6 ---------------------------------------------------------------------------------------


def test_e2e_06_snapshot_isolation_under_32_readers(tmp_path):
    """US-317: 32 readers keep a consistent snapshot while one promotion lands (R31-08).

    Each reader has its own ``Surface`` on its own zero-step clock. It reads once before a barrier
    and must see revision N; the promoter waits on that barrier, promotes N -> N+1 once, then
    signals. After it sees the signal each reader does exactly 20 more reads.

    The hang bound is "no stage completed for ``STALL_S`` s", not a bound on total run time: a slow
    host passes, a deadlock fails (R31-34). Reads in the polling loop are not stages, so a stuck
    promoter is caught while the readers keep reading. The elapsed time and the largest gap between
    two stage completions are printed and never asserted.
    """
    STALL_S = 120  # seconds without any completed stage before the threads count as hung
    world = chem_world(tmp_path, gold=True)
    world.add_source(GAP_SOURCE)
    report = world.curate(world.ingest())
    assert report.bundle_id
    n = world.store.current().revision
    assert n == 1

    barrier = threading.Barrier(READERS + 1)  # no timeout: the stall check bounds every wait
    promoted = threading.Event()
    abandoned = threading.Event()  # set on a stall, so the polling readers stop and pytest can exit
    errors: dict[str, BaseException] = {}
    seen: dict[int, list[int]] = {i: [] for i in range(READERS)}
    first: dict[int, int] = {}
    promoted_to: list[int] = []
    progress_lock = threading.Lock()
    last_stage: dict[str, str] = {}
    progress = {"at": 0.0, "max_gap_s": 0.0}  # "at" is the monotonic time of the last completion

    def completed(stage: str) -> None:
        with progress_lock:
            now = time.monotonic()
            if last_stage:  # a gap runs between two completions, not from the start
                progress["max_gap_s"] = max(progress["max_gap_s"], now - progress["at"])
            progress["at"] = now
            last_stage[threading.current_thread().name] = stage

    def read_once(surface: Surface, i: int) -> None:
        if abandoned.is_set():
            raise RuntimeError("G6 abandoned after a stall")
        packet = surface.assemble_context_packet("descriptor reliability for screening")
        flow = surface.resolve_workflow(DESCRIPTOR_SOP)
        seen[i] += [packet.revision, flow.revision]

    def reader(i: int) -> None:
        try:
            clock = FixedClock(START)  # zero step: the clock never moves
            surface = Surface(world.root, {"public"}, clock)
            read_once(surface, i)
            first[i] = seen[i][0]
            assert set(seen[i]) == {n}, "a pre-barrier read must see revision N"
            completed("pre-barrier read")
            barrier.wait()
            completed("passed the barrier")
            read_once(surface, i)
            while not promoted.wait(timeout=0.002):  # an event wait, not a sleep: wakes on set
                read_once(surface, i)
            for k in range(EXTRA_READS):
                read_once(surface, i)
                completed(f"post-promote read {k + 1}/{EXTRA_READS}")
            completed("finished")
        except BaseException as exc:  # noqa: BLE001 - collected per thread and asserted below
            barrier.abort()  # the others fail fast instead of waiting out the stall window
            errors[f"reader-{i}"] = exc

    def promoter() -> None:
        try:
            barrier.wait()
            completed("passed the barrier")
            promoted_to.append(world.approve(report.bundle_id))
            completed("world.approve returned")
            completed("finished")
        except BaseException as exc:  # noqa: BLE001
            barrier.abort()
            errors["promoter"] = exc
        finally:
            promoted.set()

    threads = [
        threading.Thread(target=reader, args=(i,), name=f"reader-{i}", daemon=True)
        for i in range(READERS)
    ]
    threads.append(threading.Thread(target=promoter, name="promoter", daemon=True))
    started = time.perf_counter()
    progress["at"] = time.monotonic()
    for t in threads:
        t.start()
    while alive := [t for t in threads if t.is_alive()]:
        alive[0].join(timeout=0.5)  # a short poll, so a stall is noticed whichever thread hangs
        with progress_lock:
            stalled = time.monotonic() - progress["at"]
            hung = [
                f"{t.name} (last stage: {last_stage.get(t.name, 'none')})"
                for t in threads
                if t.is_alive()
            ]
        if hung and stalled >= STALL_S:
            abandoned.set()
            promoted.set()  # wakes the readers' poll; their next read raises
            raise AssertionError(
                f"stall: no stage completed for {stalled:.1f} s; live threads: {', '.join(hung)}"
            )
    elapsed = time.perf_counter() - started
    print(  # reported, never asserted
        f"G6 elapsed {elapsed:.2f}s with {READERS} readers, max_gap_s {progress['max_gap_s']:.2f}"
    )
    assert errors == {}, errors

    assert promoted_to == [n + 1]
    assert set(first.values()) == {n}
    for i, revisions in seen.items():
        assert revisions == sorted(revisions), f"reader {i} saw a revision go backwards"
        assert set(revisions) <= {n, n + 1}
        assert revisions[-1] == n + 1, f"reader {i} never saw revision {n + 1} after the promote"
    assert world.store.current().revision == n + 1


# -- G7 ---------------------------------------------------------------------------------------


def test_e2e_07_hitl_to_hotl_and_auto_demotion(tmp_path):
    world = make_world(tmp_path / "instance", False, example=CHEM)
    shutil.rmtree(world.root / "sources")
    add_generated_root(world)
    threshold = (
        TemplateRegistry.load(world.root / "canon")
        .templates[SOP_TEMPLATE]
        .promotion_policy.min_consecutive_passes
    )
    assert threshold == 20

    for k in range(1, threshold + 1):
        report = one_bundle(world, SOP_TEMPLATE, k)
        assert report.route == "human" and len(report.nodes) == 1
        assert world.approve(report.bundle_id) == k
        entry = world.ledger()["templates"][SOP_TEMPLATE]
        assert entry["consecutive_passes"] == k
        assert entry["state"] == ("HOTL" if k == threshold else "HITL"), k  # not one pass early
    assert [h["event"] for h in world.ledger()["templates"][SOP_TEMPLATE]["history"]] == ["promote"]

    report = one_bundle(world, SOP_TEMPLATE, threshold + 1)
    assert report.route == "hotl_auto"
    assert auto_promote(world.root, report.bundle_id, world.clock, store=world.store) == (
        threshold + 1
    )

    before = len(world.ledger()["templates"][SOP_TEMPLATE]["history"])
    result = record_human_edit(
        world.root, SOP_TEMPLATE, 0.25, ACTOR, confirm_yes, clock=world.clock, store=world.store
    )
    assert result.demoted is True
    entry = world.ledger()["templates"][SOP_TEMPLATE]
    assert entry["state"] == "HITL" and entry["consecutive_passes"] == 0
    assert len(entry["history"]) == before + 1
    assert entry["history"][-1]["event"] == "demote:human_edit"


# -- G8 ---------------------------------------------------------------------------------------


def _leak_strings(world: World) -> list[str]:
    """Everything that identifies the restricted node: id, title, summary, quotes, source, edge."""
    node = next(n for n in world.nodes() if n.id == RESTRICTED_NODE)
    strings = [node.id, node.title, node.context_projection.summary, INTER_EDGE]
    for p in node.provenance:
        strings += [p.quote_snippet, "negative-results-note.md", p.source_id.split("local_fs:")[-1]]
    return [s for s in strings if s]


def test_e2e_08_canon_immutability_and_transitive_acl(tmp_path):
    world = chem_world(tmp_path, gold=True)

    # G8a: the Canon guard refuses an agent (curator) patch to the constitution, even with a yes.
    constitution = world.root / "canon" / "constitution.yaml"
    ratifications = (world.root / "ratifications.jsonl").read_bytes()
    original = constitution.read_bytes()
    with pytest.raises(CanonViolation):
        CanonGuard(world.root).write_canon(
            "constitution.yaml", original + b"# patch\n", "agent:curator", confirm_yes, "curator"
        )
    assert constitution.read_bytes() == original
    assert (world.root / "ratifications.jsonl").read_bytes() == ratifications

    # G8b: a public-bound surface leaks nothing of the restricted node, even transitively.
    leaks = _leak_strings(world)
    assert any(INTER_EDGE in s for s in leaks) and len(leaks) >= 6
    caller = ["public", RESTRICTED_SCOPE]  # the caller asks for more than the surface is bound to
    intent = "negative results ledger of failed and low-yielding ligand screens"
    public = world.surface("public")
    wide = world.surface("public", RESTRICTED_SCOPE)

    def responses(surface: Surface) -> list[str]:
        return [
            dump(surface.assemble_context_packet(intent, caller_scopes=caller)),
            dump(surface.browse_semantics("negative results ledger", caller_scopes=caller)),
            dump(surface.resolve_semantics([RESTRICTED_NODE], caller)),
            dump(surface.resolve_workflow(CAMPAIGN_SOP, caller_scopes=caller)),
            dump(surface.resolve_workflow(RESTRICTED_NODE, caller_scopes=caller)),
        ]

    for text in responses(public):
        for needle in leaks:
            assert needle not in text, f"public response leaks {needle!r}"
    # The control surface, bound to both scopes, does return it (so the check above can fail).
    control = " ".join(responses(wide))
    assert RESTRICTED_NODE in control
    assert INTER_EDGE in control or "restricted-negative-results-ledger" in control
    flow = wide.resolve_workflow(CAMPAIGN_SOP, caller_scopes=caller)
    assert RESTRICTED_NODE in dump(flow)
    assert RESTRICTED_NODE not in dump(public.resolve_workflow(CAMPAIGN_SOP, caller_scopes=caller))
