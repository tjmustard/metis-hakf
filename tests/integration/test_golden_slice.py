"""Golden vertical slice C (mission §5.9, US-018): the reaction-screening fidelity escalation.

Steps 1-10 are ordered tests sharing one module-scoped instance copied from the checked-in
example (``tests/integration/conftest.py``); steps 11-12 run per template on a fresh instance.
Everything is in process and offline: mock scorer, mock judges, an injected confirmer.
"""

import json
import shutil

import pytest

from hakf.core.canon import authority
from hakf.core.ids import node_file_name, version_ref
from hakf.core.nodefile import load_node
from hakf.core.templates import TemplateRegistry
from hakf.curate.approve import auto_promote, record_human_edit
from hakf.curate.bootstrap import bootstrap
from hakf.curate.triage import RouteLabel
from hakf.gates.judge import JudgeContext
from hakf.queue.flags import read_flags
from hakf.queue.resolutions import read_resolved_ids, unresolved_flags
from tests.integration.conftest import (
    ACTOR,
    CONCEPT_TEMPLATE,
    DECISION_TEMPLATE,
    RESTRICTED,
    SOP_ID,
    SOP_TEMPLATE,
    World,
    confirm_yes,
    make_world,
)

INTENT = "launch Tier-2 DFT on a novel scaffold"
NOVEL = "Novel scaffolds require human review before Tier-2 DFT."
STATE: dict = {}  # values handed from one ordered step to the next


def latest(world: World, node_id: str):
    return max((n for n in world.nodes() if n.id == node_id), key=lambda n: n.version)


def packet_text(result) -> str:
    return json.dumps(result.model_dump(mode="json"))


def unresolved(world: World, template_id: str) -> int:
    nodes = {n.id: n for n in world.nodes()}
    return unresolved_flags(world.root, template_id, nodes)


# -- step 1 -----------------------------------------------------------------------------------


def test_step_01_the_example_instance_opens_at_revision_zero(golden: World):
    ref = golden.store.current()
    assert ref.revision == 0
    assert golden.nodes() == []
    assert (golden.root / "sources" / "docs" / "screening-protocol.md").is_file()


# -- step 2 -----------------------------------------------------------------------------------


def test_step_02_bootstrap_seed_is_approved_as_revision_one(golden: World):
    for rel in ("sources/decisions/adopt-two-tier.md",):
        golden.ratify(golden.root / rel)
    report = bootstrap(golden.root, clock=golden.clock, store=golden.store)
    assert report.bundle_id and not report.escalations and not report.skipped
    assert golden.approve(report.bundle_id) == 1
    nodes = golden.nodes()
    by_template = {}
    for n in nodes:
        by_template.setdefault(n.template_id, []).append(n)
    public = {t: [n for n in ns if n.acl_scopes == ["public"]] for t, ns in by_template.items()}
    assert [len(public[t]) for t in (SOP_TEMPLATE, CONCEPT_TEMPLATE, DECISION_TEMPLATE)] == [
        1,
        1,
        1,
    ]
    sop = public[SOP_TEMPLATE][0]
    assert sop.id == SOP_ID and sop.version == 1
    assert sop.context_projection and sop.context_projection.summary
    assert sop.kinetic_projection
    assert sop.kinetic_projection.owner_role and sop.kinetic_projection.decision_authority
    assert [r.relation for r in sop.self_cross_relations] == ["governs_execution"]
    graph = json.loads((golden.store.current().path / "hypergraph.json").read_text())
    edge_ids = {e["id"] for e in graph["edges"]}
    assert f"compiled:self_cross:{SOP_ID}@v1:governs_execution" in edge_ids
    STATE["etag1"] = golden.store.current().etag


# -- steps 3 and 4 ----------------------------------------------------------------------------


def test_step_03_the_packet_has_no_rule_for_novel_scaffolds(golden: World):
    result = golden.surface("public").assemble_context_packet(INTENT)
    assert result.revision == 1 and result.packet is not None
    text = packet_text(result).lower()
    assert "tier-2" in text  # the SOP is retrieved
    assert "review" not in text  # but nothing covers novel scaffolds


def test_step_04_the_gap_flag_is_attributed_to_the_sop(golden: World):
    result = golden.surface("public").flag_knowledge_gap(
        INTENT, [SOP_ID], "no rule for novel scaffolds"
    )
    assert result.accepted and result.flag_id
    STATE["flag_id"] = result.flag_id
    flags = read_flags(golden.root)
    assert [f["flag_id"] for f in flags] == [result.flag_id]
    assert flags[0]["node_refs"] == [SOP_ID] and flags[0]["kind"] == "gap"
    assert unresolved(golden, SOP_TEMPLATE) == 1


# -- steps 5 and 6 ----------------------------------------------------------------------------


def test_step_05_the_transcript_extends_the_sop_and_resolves_the_flag(golden: World):
    golden.add_source("sources/transcripts/2026-11-10-rd-sync.vtt")
    items = golden.ingest()
    assert [i.payload["source_type"] for i in items] == ["transcript"]
    assert items[0].payload["text"].rstrip(".").endswith("Tier-2 DFT")
    assert authority("transcript", golden.root) == 2
    STATE["etag_before_stage"] = golden.store.current().etag
    report = golden.curate(items, [STATE["flag_id"]])
    (route,) = report.routes
    assert route["label"] == RouteLabel.NOVEL_EXTENSION.value
    assert route["matched_ref"] == version_ref(SOP_ID, 1)
    assert route["outcome"] == "extend"
    assert report.nodes == [version_ref(SOP_ID, 2)]
    manifest = json.loads(
        (golden.root / "graph" / ".staging" / report.bundle_id / "bundle.json").read_text()
    )
    assert manifest["resolves_flags"] == [STATE["flag_id"]]
    assert golden.store.current().etag == STATE["etag_before_stage"]  # staging publishes nothing
    STATE["bundle2"] = report.bundle_id


def test_step_06_approval_publishes_revision_two_and_resolves_the_flag(golden: World):
    assert STATE["flag_id"] not in read_resolved_ids(golden.root)
    assert golden.approve(STATE["bundle2"]) == 2
    assert STATE["flag_id"] in read_resolved_ids(golden.root)
    assert unresolved(golden, SOP_TEMPLATE) == 0
    etag2 = golden.store.current().etag
    assert etag2 not in (STATE["etag1"],)
    assert STATE["etag_before_stage"] == STATE["etag1"]  # unchanged until this approve: one change
    sop = latest(golden, SOP_ID)
    assert sop.version == 2 and NOVEL.rstrip(".") in sop.sections["Context Projection"]
    # R43: an extension retires its parent with no validity overlap.
    v1 = latest_version(golden, 1)
    assert v1.valid_to is not None and v1.valid_to == sop.valid_from
    STATE["etag2"] = etag2


# -- steps 7 and 8 ----------------------------------------------------------------------------


def snapshot_node_file(world: World, revision: int, version: int):
    return (
        world.root
        / "graph"
        / ".snapshots"
        / str(revision)
        / "nodes"
        / node_file_name(SOP_ID, version)
    )


def test_step_07_the_ratified_decision_supersedes_with_a_numeric_contradiction(golden: World):
    golden.add_source("sources/decisions/tighten-window.md", ratify=True)
    items = golden.ingest()
    assert [i.payload["source_type"] for i in items] == ["decision_record"]
    assert authority("decision_record", golden.root) == 4 > authority("transcript", golden.root)
    report = golden.curate(items)
    (route,) = report.routes
    assert route["label"] == RouteLabel.CONTRADICTION.value and route["outcome"] == "supersede"
    assert (route["new_authority"], route["prior_authority"]) == (4, 2)
    assert route["matched_ref"] == version_ref(SOP_ID, 2)
    assert report.nodes == [version_ref(SOP_ID, 3)]
    staged = _staged_node(golden, report.bundle_id)
    assert staged.version == 3 and staged.supersedes_version == 2
    assert "3 kcal/mol" in staged.sections["Context Projection"]
    assert "5 kcal/mol" not in staged.sections["Context Projection"]
    STATE["bundle3"], STATE["report3"] = report.bundle_id, report


def test_step_08_judges_and_parent_check_pass_and_revision_three_is_published(golden: World):
    report, bundle = STATE["report3"], STATE["bundle3"]
    ref = version_ref(SOP_ID, 3)
    assert (
        report.verdicts[ref]["verdict"] == "CONFIDENT_ACCEPT" and report.verdicts[ref]["unanimous"]
    )
    ctx = JudgeContext(canon=TemplateRegistry.load(golden.root / "canon"))
    pair = golden.curator().ensemble.run(
        _staged_node(golden, bundle), latest_version(golden, 2), ctx
    )
    assert pair.verdict == "CONFIDENT_ACCEPT" and pair.pairwise_ok is True and not pair.regressions

    assert golden.approve(bundle) == 3
    assert golden.store.current().etag != STATE["etag2"]
    sop = latest(golden, SOP_ID)
    assert sop.version == 3 and sop.supersedes_version == 2

    # Non-destructive: the prior version is byte-identical in the old snapshot, and in the new one
    # differs only by the added valid_to line.
    old_bytes = snapshot_node_file(golden, 2, 2).read_text(encoding="utf-8")
    new_bytes = snapshot_node_file(golden, 3, 2).read_text(encoding="utf-8")
    assert "valid_to: null" in old_bytes
    old_lines, new_lines = old_bytes.splitlines(), new_bytes.splitlines()
    assert len(old_lines) == len(new_lines)
    changed = [(a, b) for a, b in zip(old_lines, new_lines, strict=True) if a != b]
    assert [a for a, _ in changed] == ["valid_to: null"] and changed[0][1].startswith("valid_to: ")
    # R43: the prior version is retired exactly when the new one begins.
    assert latest_version(golden, 2).valid_to == sop.valid_from
    assert latest_version(golden, 1).valid_to == latest_version(golden, 2).valid_from

    graph = json.loads((golden.store.current().path / "hypergraph.json").read_text())
    (edge,) = [e for e in graph["edges"] if e["relation"] == "supersedes"]
    assert edge["id"] == f"compiled:supersedes:{version_ref(SOP_ID, 3)}"
    # R8: the contradicted step sentence sits in the Context Projection, so the scope is
    # intra_context (the kinetic projection holds only owner_role/decision_authority).
    assert edge["projection_scope"] == "intra_context"
    STATE["supersedes_edge"] = edge


def latest_version(world: World, version: int):
    return next(n for n in world.nodes() if n.id == SOP_ID and n.version == version)


def _staged_node(world: World, bundle_id: str):
    base = world.root / "graph" / ".staging" / bundle_id / "nodes"
    return load_node(next(base.glob("*.md")))


# -- steps 9 and 10 ---------------------------------------------------------------------------

BUDGET_NODE = "node:general:leadership-budget"
BUDGET_INTENT = "leadership budget for the annual planning retreat and Tier-2 DFT screening"


def test_step_09_the_restricted_node_never_reaches_a_public_bound_surface(golden: World):
    restricted = next(n for n in golden.nodes() if n.id == BUDGET_NODE)
    assert restricted.acl_scopes == [RESTRICTED]
    caller = ["public", RESTRICTED]  # the caller asks for more than the surface is bound to
    public = golden.surface("public")
    for result in (
        public.assemble_context_packet(BUDGET_INTENT, caller_scopes=caller),
        public.browse_semantics("leadership budget", caller_scopes=caller),
        public.resolve_semantics([BUDGET_NODE], caller),
    ):
        text = packet_text(result)
        assert BUDGET_NODE not in text and "Leadership Budget" not in text
        assert "planning retreat" not in text
    wide = golden.surface(RESTRICTED, "public")  # control: bound to the restricted scope too
    packet = wide.assemble_context_packet(BUDGET_INTENT, caller_scopes=caller)
    assert BUDGET_NODE in {i.node_id for i in packet.packet.items}


def test_step_10_the_repeat_packet_is_revision_three_and_fully_cited(golden: World):
    result = golden.surface("public").assemble_context_packet(INTENT)
    assert result.revision == 3 and result.packet is not None
    text = packet_text(result)
    assert "3 kcal/mol" in text and "review" in text.lower()
    items = result.packet.items
    assert items and all(i.citations for i in items)
    current = [i for i in items if i.node_id == SOP_ID and i.version == 3]
    assert any("3 kcal/mol" in i.text for i in current)
    assert any("human review" in i.text for i in current)
    # R43, whole packet: nothing anywhere serves the superseded "5 kcal/mol" as current.
    assert not any("5 kcal/mol" in i.text for i in items)
    assert {i.version for i in items if i.node_id == SOP_ID} == {3}
    versions: dict[str, set[int]] = {}
    for i in items:
        versions.setdefault(i.node_id, set()).add(i.version)
    assert all(len(v) == 1 for v in versions.values())


# -- steps 11 and 12 --------------------------------------------------------------------------

TEMPLATES = (CONCEPT_TEMPLATE, SOP_TEMPLATE, DECISION_TEMPLATE)
KINETIC = {SOP_TEMPLATE, DECISION_TEMPLATE}
_CODE = "abcdefghijklmnopqrstuvwxyz"


def _word(tag: int, k: int) -> str:
    """A pronounceless unique token: no two sources share one (so token Jaccard stays near 0)."""
    return "zq" + "".join(_CODE[(tag * 7 + k * 3 + j * 5) % 26] for j in range(4)) + f"{tag}x{k}"


def write_generated_source(world: World, template_id: str, n: int) -> None:
    """Write one synthetic source whose single claim shares no sentence with any other node.

    R41: a generated claim must not reach token Jaccard 0.3 with an existing node sentence, or it
    would extend that node instead of creating a new one of the template under test.
    """
    tag = TEMPLATES.index(template_id) * 100 + n
    claim = " ".join(_word(tag, k) for k in range(4)) + " archived."
    lines = [f"# Synthetic {template_id.split(':')[1]} record {n:02d}", "", claim]
    if template_id in KINETIC:
        lines += ["Owner: Chemistry Lead", "Decision authority: Chemistry Lead"]
    out = world.root / "sources" / "generated"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{template_id.split(':')[1]}-{n:02d}.md").write_text("\n".join(lines) + "\n", "utf-8")


def add_generated_root(world: World) -> None:
    cfg = world.root / "config" / "connectors.yaml"
    cfg.write_text(
        "roots:\n- path: sources/generated\n  source_type: doc\n  acl_scopes:\n  - public\n",
        encoding="utf-8",
    )


def one_bundle(world: World, template_id: str, n: int):
    write_generated_source(world, template_id, n)
    items = world.ingest()
    assert len(items) == 1
    return world.curate(items, default_template=template_id)


@pytest.mark.parametrize("template_id", TEMPLATES)
def test_step_11_12_promotion_at_the_templates_own_threshold_then_demotion(
    template_id: str, tmp_path
):
    world = make_world(tmp_path / "instance", hold_back=False)
    shutil.rmtree(world.root / "sources")
    add_generated_root(world)
    registry = TemplateRegistry.load(world.root / "canon")
    threshold = registry.templates[template_id].promotion_policy.min_consecutive_passes

    for n in range(1, threshold + 1):
        report = one_bundle(world, template_id, n)
        assert report.route == "human" and len(report.nodes) == 1
        assert world.approve(report.bundle_id) == n
        entry = world.ledger()["templates"][template_id]
        assert entry["consecutive_passes"] == n
        # not one pass early: HITL until the pass that equals the threshold
        assert entry["state"] == ("HOTL" if n == threshold else "HITL"), n
    entry = world.ledger()["templates"][template_id]
    assert [h["event"] for h in entry["history"]] == ["promote"]
    assert all(e["total_runs"] <= threshold for e in world.ledger()["templates"].values())

    # one more all-HOTL bundle is promoted by the curator, without ``approve``, and notifies
    report = one_bundle(world, template_id, threshold + 1)
    assert report.route == "hotl_auto"
    assert auto_promote(world.root, report.bundle_id, world.clock, store=world.store) == (
        threshold + 1
    )
    lines = (world.root / "queue" / "notifications.jsonl").read_text("utf-8").splitlines()
    assert len(lines) == 1
    note = json.loads(lines[0])
    assert note["kind"] == "hotl_promoted" and note["template_id"] == template_id

    # step 12: a human edit demotes the template back to HITL, with history appended
    before = len(world.ledger()["templates"][template_id]["history"])
    result = record_human_edit(
        world.root, template_id, 0.25, ACTOR, confirm_yes, clock=world.clock, store=world.store
    )
    assert result.demoted is True
    entry = world.ledger()["templates"][template_id]
    assert entry["state"] == "HITL" and entry["consecutive_passes"] == 0
    assert len(entry["history"]) == before + 1
    assert entry["history"][-1]["event"] == "demote:human_edit"
    assert entry["human_overrides"] == 1
