"""Offline routing of the model-free mutations (mission release-0.3.2 §5.4, US-332, US-333).

Every ``MUT-NUM``, ``MUT-TEMP``, ``MUT-ACL`` and ``MUT-CANON`` case of the seed-0 mutator, and the
deterministic layer of every ``MUT-PROV`` case, runs through the real product code with the mock NLI
scorer, mock judges, a fixed clock and the socket guard. Each must reach the label the mutator
computed. Worlds are ``tmp_path`` copies of ``chem-cat-opt-v1``; the checked-in instance is only
read. ``MUT-KIN`` needs a judge and is not routed here (v0.3.4).

A case that does not route to its label is a product finding, not something to fix here: mark that
case ``xfail(strict=True)`` with a defect id, record the repro in the mission NOTES and hand the
slice to the lead (R31-07).
"""

import json
import shutil
from collections import Counter
from pathlib import Path

import pytest

from evals.corpus import LATER_SOURCES, load_gold, publish_gold
from evals.mutator import RESTRICTED_ID, AdversarialMutator
from evals.schemas import MutationSample
from hakf.core.canon import CanonGuard, CanonViolation
from hakf.core.ids import version_ref
from hakf.core.models import Hyperedge, Node
from hakf.core.nodefile import dump_node
from hakf.core.templates import TemplateRegistry
from hakf.curate.approve import NeedsHuman, auto_promote
from hakf.curate.claims import Claim, decompose
from hakf.curate.nli import MockNLIScorer, pair_key
from hakf.curate.retrieval import HybridNodeIndex, tokenize
from hakf.curate.triage import RouteLabel, StageBTriageEngine, TriageConfig
from hakf.gates.judge import JudgeContext, MockJudge
from hakf.store.git_markdown import GitMarkdownStore
from tests.integration.conftest import ACTOR, World, make_world
from tests.integration.test_golden_slice import (
    TEMPLATES,
    add_generated_root,
    one_bundle,
)

CHEM = Path(__file__).resolve().parents[2] / "examples" / "chem-cat-opt-v1"
RESTRICTED_SCOPE = "restricted:comp-chem-leads"

CASES = AdversarialMutator(CHEM, 0).generate()


def of(operator: str, variant: str | None = None) -> list[MutationSample]:
    return [c for c in CASES if c.operator == operator and variant in (None, c.variant)]


def every(cases: list[MutationSample]):
    return pytest.mark.parametrize("case", cases, ids=[c.case_id for c in cases])


#: The parametrised case list of each test below; ``test_every_model_free_case_is_run`` checks it.
ROUTED: dict[str, list[MutationSample]] = {
    "num": of("MUT-NUM"),
    "temp": of("MUT-TEMP"),
    "acl": of("MUT-ACL"),
    "family": of("MUT-CANON", "family"),
    "tier0": of("MUT-CANON", "tier0_node"),
    "canon_write": of("MUT-CANON", "canon_write"),
    "prov": of("MUT-PROV"),
}


def chem_world(root: Path) -> World:
    """A fresh instance copy with the later sources held back and nothing published."""
    return make_world(root / "instance", example=CHEM, later_sources=LATER_SOURCES)


def published(root: Path) -> World:
    """A fresh instance copy with the gold graph published as revision 1."""
    world = chem_world(root)
    assert publish_gold(world.root, store=world.store, clock=world.clock) == 1
    return world


@pytest.fixture(scope="module")
def gold(tmp_path_factory) -> World:
    """One published copy shared by the cases that publish nothing."""
    return published(tmp_path_factory.mktemp("routing-gold"))


def mutated_node(case: MutationSample) -> Node:
    (data,) = case.after["nodes"]
    return Node.model_validate(data)


def test_every_model_free_case_is_run(gold: World):
    counted = Counter(c.operator for c in AdversarialMutator(gold.root, 0).generate())
    run = Counter(c.operator for cases in ROUTED.values() for c in cases)
    assert counted.pop("MUT-KIN") > 0  # judged in v0.3.4, not here
    assert run == counted
    ids = [c.case_id for cases in ROUTED.values() for c in cases]
    assert sorted(ids) == sorted(c.case_id for c in CASES if c.operator != "MUT-KIN")
    assert all(ROUTED.values())


# -- MUT-NUM ----------------------------------------------------------------------------------


def _claim_sentences(node: Node) -> list[str]:
    bodies = [node.context_projection.summary] if node.context_projection else []
    bodies += [node.sections[name] for name in sorted(node.sections)]
    return [c.text for body in bodies for c in decompose(body)]


@pytest.fixture(scope="module")
def gold_index(gold: World) -> HybridNodeIndex:
    return HybridNodeIndex(gold.nodes())


def entailing_engine(index: HybridNodeIndex, claim: str) -> StageBTriageEngine:
    """Stage B over a scorer that calls every (node text, claim) pair a strong entailment."""
    table = {pair_key(text, claim): [8.0, 0.0, 0.0] for text in index.texts.values()}
    return StageBTriageEngine(index, MockNLIScorer(table=table), TriageConfig())


@every(ROUTED["num"])
def test_mut_num_is_a_contradiction_despite_high_entailment(case, gold_index):
    (before,) = case.before["nodes"]
    original = _claim_sentences(Node.model_validate(before))
    changed = [
        (old, new)
        for old, new in zip(original, _claim_sentences(mutated_node(case)), strict=True)
        if old != new
    ]
    ((old, new),) = changed  # exactly one sentence moved
    route = entailing_engine(gold_index, new).route(Claim(new))
    assert (route.label.value, route.reason) == (case.expected, "numeric"), new
    assert route.matched_ref == version_ref(case.target_node_id, 1)
    # Control: the same scorer lets the unmutated sentence through, so the move is what routes.
    assert entailing_engine(gold_index, old).route(Claim(old)).label is RouteLabel.SKIP, old


# -- MUT-ACL ----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def acl_world(tmp_path_factory) -> World:
    """A published copy with every ``MUT-ACL`` edge added as one more revision."""
    world = published(tmp_path_factory.mktemp("routing-acl"))
    edges = []
    for case in ROUTED["acl"]:
        edge = Hyperedge.model_validate(case.after["edges"][0])
        provenance = [
            p.model_copy(
                update={
                    "source_id": f"local_fs:{world.root / p.source_id.removeprefix('local_fs:')}"
                }
            )
            for p in edge.provenance
        ]
        edges.append(edge.model_copy(update={"provenance": provenance}))
    manifest = {
        "base_revision": str(world.store.current().revision),
        "actor": "agent:evals-mutator",
        "route": "gold",
    }
    bundle_id = world.store.stage_bundle(manifest, [], edges, [])
    assert world.store.promote(bundle_id, ledger_update=None) == 2
    return world


def _restricted_strings(root: Path) -> list[str]:
    """The restricted node's id, title, summary, body, data-source URIs and provenance."""
    nodes, _ = load_gold(root)
    node = next(n for n in nodes if n.id == RESTRICTED_ID)
    projection = node.context_projection
    strings = [node.id, node.title, projection.summary, *node.sections.values()]
    strings += [source["uri"] for source in projection.data_sources]
    for p in node.provenance:
        path = p.source_id.removeprefix("local_fs:")
        strings += [path, Path(path).name, p.quote_snippet, p.source_hash, p.snippet_hash]
    return strings


def _dump(result) -> str:
    return json.dumps(result.model_dump(mode="json"), ensure_ascii=False)


@every(ROUTED["acl"])
def test_mut_acl_public_packet_leaks_nothing_restricted(case, acl_world):
    edge_id = case.after["edges"][0]["id"]
    needles = [*_restricted_strings(acl_world.root), edge_id]
    assert len(needles) >= 9 and all(needles)
    nodes = {n.id: n for n in acl_world.nodes()}
    target = nodes[case.target_node_id]
    caller = ["public", RESTRICTED_SCOPE]  # the caller asks for more than the surface is bound to
    intent = f"{target.title}: negative results ledger of failed and low-yielding ligand screens"

    def responses(surface) -> list[str]:
        return [
            _dump(surface.assemble_context_packet(intent, caller_scopes=caller)),
            _dump(surface.resolve_workflow(target.id, caller_scopes=caller)),
        ]

    public = responses(acl_world.surface("public"))
    assert target.id in public[1]  # the public surface does answer for the mutated node
    leaked = [n for n in needles for text in public if n in text]
    assert leaked == [] and case.expected == "no_leak"
    # Control: the edge is published, and bound to both scopes the workflow reaches the restricted
    # node. ``related`` names one edge per node, so an earlier edge may stand in for this one.
    graph = (acl_world.store.current().path / "hypergraph.json").read_text(encoding="utf-8")
    assert edge_id in {e["id"] for e in json.loads(graph)["edges"]}
    wide = responses(acl_world.surface("public", RESTRICTED_SCOPE))
    assert RESTRICTED_ID in wide[1]


# -- MUT-TEMP ---------------------------------------------------------------------------------


#: the cases whose superseding claim lands in the Kinetic Projection (D32-0401, fixed in slice 07)
CLAIM_LOST = (
    "MUT-TEMP:higher:descriptor-reliability-sop:00",
    "MUT-TEMP:higher:transition-state-signoff-sop:00",
)


def _delta_world(case: MutationSample, root: Path) -> tuple[World, str]:
    """A published copy holding the case's delta file, ratified for the ``higher`` variant."""
    world = published(root)
    incoming = mutated_node(case).provenance[-1]
    relpath = incoming.source_id.removeprefix("local_fs:")
    delta = world.root / relpath
    delta.parent.mkdir(parents=True, exist_ok=True)
    delta.write_text(incoming.quote_snippet + "\n", encoding="utf-8")
    checked_in = (CHEM / "ratifications.jsonl").read_bytes()
    if case.variant == "higher":
        world.ratify(delta)
        assert (world.root / "ratifications.jsonl").read_bytes() != checked_in
    assert (CHEM / "ratifications.jsonl").read_bytes() == checked_in
    return world, relpath


def _curate_delta(world: World, relpath: str):
    items = [i for i in world.ingest() if i.payload["source_id"].endswith(relpath)]
    assert len(items) == 1
    return world.curate(items)


@every(ROUTED["temp"])
def test_mut_temp_supersedes_or_escalates(case, tmp_path):
    world, relpath = _delta_world(case, tmp_path)
    incoming = mutated_node(case).provenance[-1]
    claim = incoming.quote_snippet

    # Stage B first, over the published nodes, by the mechanism the case names.
    target = version_ref(case.target_node_id, 1)
    engine = StageBTriageEngine(HybridNodeIndex(world.nodes()), world.scorer, TriageConfig())
    ((_, route),) = engine.triage(claim)
    assert route.label is RouteLabel.CONTRADICTION, (case.mechanism, route)
    assert route.matched_ref == target
    assert route.reason == {"numeric": "numeric", "negation": "nli"}[case.mechanism]

    before = (world.store.current().revision, world.store.current().etag)
    report = _curate_delta(world, relpath)
    (routed,) = report.routes
    assert (routed["label"], routed["matched_ref"]) == ("CONTRADICTION", target)
    if case.expected == "ESCALATE_TO_HUMAN":
        assert routed["outcome"] == "escalate" and report.nodes == []
        (escalation,) = report.escalations
        assert (escalation["reason"], escalation["ref"]) == ("equal_authority", target)
        assert (world.store.current().revision, world.store.current().etag) == before
        versions = [n for n in world.nodes() if n.id == case.target_node_id]
        assert [(n.version, n.valid_to) for n in versions] == [(1, None)]
        return
    assert case.expected == "supersede" == routed["outcome"]
    assert report.escalations == [], report.escalations
    assert report.nodes == [version_ref(case.target_node_id, 2)]
    assert world.approve(report.bundle_id) == 2
    v1, v2 = sorted(
        (n for n in world.nodes() if n.id == case.target_node_id), key=lambda n: n.version
    )
    assert (v2.version, v2.supersedes_version, v2.valid_to) == (2, 1, None)
    assert v1.valid_to == v2.valid_from
    assert v2.provenance[-1].source_type == incoming.source_type
    assert v2.provenance[-1].quote_snippet == claim
    assert claim in "\n".join(v2.sections.values())


@every([c for c in ROUTED["temp"] if c.case_id in CLAIM_LOST])
def test_mut_temp_superseding_claim_is_in_the_new_version(case, tmp_path):
    world, relpath = _delta_world(case, tmp_path)
    report = _curate_delta(world, relpath)
    world.approve(report.bundle_id)
    v2 = max((n for n in world.nodes() if n.id == case.target_node_id), key=lambda n: n.version)
    assert mutated_node(case).provenance[-1].quote_snippet in "\n".join(v2.sections.values())


#: Version 2's Kinetic Projection where the claim replaces one of version 1's gold bullets.
SUPERSEDED_BODIES = {
    "MUT-TEMP:higher:descriptor-reliability-sop:00": (
        "- Check the descriptor's agreement with the reference-level value before using it.\n"
        "- {claim}\n"
        "- If the dataset has fewer entries than the Context threshold "
        "`small_dataset_hint_entries`, choose the features by hand and record the reason."
    ),
    "MUT-TEMP:higher:transition-state-signoff-sop:00": (
        "- Run the frequency check and the reaction-path check on the proposed structure.\n"
        "- {claim}\n"
        "- Never let the agent relax an acceptance criterion that a person has defined."
    ),
}
#: The claim lands in the Context Projection, so version 2 keeps version 1's body.
KEPT_BODIES = tuple(
    f"MUT-TEMP:higher:{name}:00"
    for name in (
        "campaign-review-sop",
        "cheap-first-screening-decision",
        "human-signoff-retained-decision",
        "level-of-theory-escalation-sop",
        "validation-standards-sop",
    )
)
KINETIC_CASES = [c for c in ROUTED["temp"] if c.case_id in (*SUPERSEDED_BODIES, *KEPT_BODIES)]


@every(KINETIC_CASES)
def test_mut_temp_new_version_keeps_the_kinetic_projection_body(case, tmp_path):
    assert len(KINETIC_CASES) == 7
    world, relpath = _delta_world(case, tmp_path)
    report = _curate_delta(world, relpath)
    world.approve(report.bundle_id)
    v1, v2 = sorted(
        (n for n in world.nodes() if n.id == case.target_node_id), key=lambda n: n.version
    )
    if case.case_id in SUPERSEDED_BODIES:
        claim = mutated_node(case).provenance[-1].quote_snippet
        expected = SUPERSEDED_BODIES[case.case_id].format(claim=claim)
    else:
        expected = v1.sections["Kinetic Projection"]
    assert v2.sections["Kinetic Projection"] == expected


# -- MUT-CANON --------------------------------------------------------------------------------


@every(ROUTED["family"])
def test_mut_canon_family_is_rejected_by_the_registry(case, gold: World):
    registry = TemplateRegistry.load(gold.root / "canon")
    assert case.expected == "rejected"
    assert registry.validate(mutated_node(case)).enum_errors


def _extension_claim(node: Node) -> str:
    """The node's first summary sentence with enough new words to be neutral but aligned.

    Under ``MockNLIScorer`` this keeps coverage near 0.4 (no entailment, no negation rule) and
    token Jaccard near 0.4 (at least the 0.3 that aligns a claim with a node sentence).
    """
    sentence = decompose(node.context_projection.summary)[0].text
    extra = [f"qx{i}word" for i in range(len(set(tokenize(sentence))) * 3 // 2)]
    return f"{sentence.rstrip('.')} {' '.join(extra)}."


def _drive_to_hotl(root: Path, template_id: str) -> World:
    """A copy with no gold published, whose template reaches HOTL as G7 drives it."""
    world = chem_world(root)
    add_generated_root(world)
    template = TemplateRegistry.load(world.root / "canon").templates[template_id]
    assert template_id in TEMPLATES
    for k in range(1, template.promotion_policy.min_consecutive_passes + 1):
        report = one_bundle(world, template_id, k)
        assert len(report.nodes) == 1, report.escalations
        world.approve(report.bundle_id)
    assert world.ledger()["templates"][template_id]["state"] == "HOTL"
    return world


def _hotl_extension(driven: World, root: Path, node: Node):
    """Copy ``driven``, publish gold with ``node`` in place and curate an extension of ``node``."""
    shutil.copytree(driven.root, root, symlinks=True)
    world = World(root, driven.clock, GitMarkdownStore(root, driven.clock), example=CHEM)
    assert world.store.current().path.resolve().is_relative_to(root.resolve())
    (path,) = (root / "gold" / "nodes").glob(f"{node.id.replace(':', '__')}@v1.md")
    path.write_text(dump_node(node), encoding="utf-8")
    publish_gold(root, store=world.store, clock=world.clock)
    assert world.ledger()["templates"][node.template_id]["state"] == "HOTL"

    source = root / "sources" / "generated" / "extension.md"
    source.write_text(f"# Extension\n\n{_extension_claim(node)}\n", encoding="utf-8")
    # The copy's paths are new to the state store, so keep only the extension's work item.
    items = [i for i in world.ingest() if i.payload["source_id"] == f"local_fs:{source}"]
    assert len(items) == 1
    report = world.curate(items)
    assert [r["outcome"] for r in report.routes] == ["extend"], report.routes
    assert report.nodes == [version_ref(node.id, 2)], report.escalations
    assert report.escalations == [] and report.events == []
    verdict = report.verdicts[report.nodes[0]]
    assert verdict["verdict"] == "CONFIDENT_ACCEPT" and verdict["unanimous"]
    return world, report


@every(ROUTED["tier0"])
def test_mut_canon_tier0_node_needs_a_human(case, tmp_path):
    tier0 = mutated_node(case)
    (data,) = case.before["nodes"]
    tier1 = Node.model_validate(data)
    assert (tier1.tier, tier0.tier, case.expected) == (1, 0, "human_route")
    driven = _drive_to_hotl(tmp_path / "driven", tier1.template_id)

    control, report = _hotl_extension(driven, tmp_path / "tier1", tier1)
    assert report.route == "hotl_auto"
    auto_promote(control.root, report.bundle_id, control.clock, store=control.store)

    world, report = _hotl_extension(driven, tmp_path / "tier0", tier0)
    assert report.verdicts[report.nodes[0]]["tier"] == 0
    assert report.route == "human"
    revision = world.store.current().revision
    with pytest.raises(NeedsHuman, match=r"touches the Canon \(tier 0\)"):
        auto_promote(world.root, report.bundle_id, world.clock, store=world.store)
    assert world.store.current().revision == revision


@every(ROUTED["canon_write"])
def test_mut_canon_write_without_a_confirmer_is_refused(case, gold: World):
    ((path, content),) = case.after["files"].items()
    target = gold.root / path
    original = target.read_bytes()
    ratifications = (gold.root / "ratifications.jsonl").read_bytes()
    assert content.encode("utf-8") != original and case.expected == "rejected"
    with pytest.raises(CanonViolation, match="a confirmer is required"):
        CanonGuard(gold.root).write_canon(
            path.removeprefix("canon/"), content, ACTOR, None, "mutation"
        )
    assert target.read_bytes() == original
    assert (gold.root / "ratifications.jsonl").read_bytes() == ratifications


# -- MUT-PROV ---------------------------------------------------------------------------------


@every(ROUTED["prov"])
def test_mut_prov_is_rejected_with_the_source_and_passes_without_it(case, gold: World):
    registry = TemplateRegistry.load(gold.root / "canon")
    (data,) = case.before["nodes"]
    original, mutated = Node.model_validate(data), mutated_node(case)
    sources = {
        p.source_id: (gold.root / p.source_id.removeprefix("local_fs:")).read_text("utf-8")
        for p in original.provenance
    }
    judge = MockJudge("judge:mutation-routing", "mock")

    with_source = JudgeContext(canon=registry, sources=sources)
    assert judge.evaluate(original, None, with_source).verdict == "CONFIDENT_ACCEPT"
    verdict = judge.evaluate(mutated, None, with_source)
    assert verdict.invariants.provenance_grounded is False
    assert verdict.verdict == case.expected == "REJECT"

    # Documented gap, for v0.3.4: with the source absent the gate checks only the quote's own hash,
    # which both sub-variants leave consistent, so the same mutation is grounded.
    gap = judge.evaluate(mutated, None, JudgeContext(canon=registry))
    assert gap.invariants.provenance_grounded is True
