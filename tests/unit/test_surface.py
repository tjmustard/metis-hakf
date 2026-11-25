"""The seven tool functions: scope binding, schema version, snapshot reads and workflows."""

import json
from datetime import datetime, timezone

import pytest

from hakf.core.clock import FixedClock
from hakf.mcp_server import SCHEMA_VERSION, Surface
from hakf.queue.flags import read_flags, reset_rate_limiter
from tests.contract.store_contract import make_edge, make_node, publish, stage
from tests.unit.test_git_store import open_store

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
RESTRICTED = "restricted:leadership"
SECRET_TITLE = "Confidential leadership succession plan"
INTENT = "reaction screening scaffold review"


@pytest.fixture(autouse=True)
def _fresh_limiter():
    reset_rate_limiter()


@pytest.fixture
def store(tmp_path):
    return open_store(tmp_path)


def surface(store, bound=("public",), **kw):
    return Surface(store.root, set(bound), FixedClock(NOW), store=store, **kw)


def seeded(store):
    public = make_node("node:chem:open", title="Open screening protocol")
    secret = make_node("node:chem:secret", title=SECRET_TITLE, acl=(RESTRICTED,))
    publish(store, [public, secret])
    return public, secret


def read_results(s, caller):
    """Every read tool's result for the same ask, as JSON text."""
    return {
        "manifest": s.session_manifest(caller),
        "packet": s.assemble_context_packet(INTENT, caller_scopes=caller),
        "browse": s.browse_semantics("screening", caller_scopes=caller),
        "resolve": s.resolve_semantics(["node:chem:open", "node:chem:secret"], caller),
        "workflow": s.resolve_workflow("node:chem:secret", caller),
        "trigger": s.resolve_workflow("new_target_scaffold_registered", caller),
    }


def dump(result) -> str:
    return json.dumps(result.model_dump(mode="json"))


def test_bound_public_caller_widening_does_not_reveal_the_restricted_node(store):
    seeded(store)
    results = read_results(surface(store), ["public", RESTRICTED])
    for name in ("packet", "browse", "resolve", "workflow", "trigger"):
        text = dump(results[name])
        assert "node:chem:secret" not in text, name
        assert SECRET_TITLE not in text, name
    assert [n.node_id for n in results["resolve"].nodes] == ["node:chem:open"]
    assert results["workflow"].workflows == []


def test_control_the_restricted_node_is_visible_when_the_launch_scopes_allow_it(store):
    seeded(store)
    results = read_results(surface(store, ("public", RESTRICTED)), ["public", RESTRICTED])
    assert "node:chem:secret" in dump(results["resolve"])
    assert "node:chem:secret" in dump(results["browse"])
    assert "node:chem:secret" in dump(results["packet"])
    assert [w.node_id for w in results["workflow"].workflows] == ["node:chem:secret"]


def test_a_caller_can_narrow_the_bound_scopes(store):
    seeded(store)
    s = surface(store, ("public", RESTRICTED))
    assert "node:chem:secret" not in dump(s.resolve_semantics(["node:chem:secret"], ["public"]))
    assert s.effective_scopes(["public"]) == frozenset({"public"})
    assert s.effective_scopes(None) == frozenset({"public", RESTRICTED})


def test_an_empty_intersection_returns_empty_results_not_errors(store):
    seeded(store)
    s = surface(store, (RESTRICTED,))
    results = read_results(s, ["public"])
    assert results["resolve"].nodes == []
    assert results["browse"].items == []
    assert results["workflow"].workflows == [] and results["trigger"].workflows == []
    assert results["packet"].packet is None and results["packet"].error is None
    assert results["manifest"].invariants == [] and results["manifest"].closed_enums == {}
    flag = s.flag_knowledge_gap("anything", caller_scopes=["public"])
    assert flag.accepted is False and flag.reason == "no_effective_scope"
    assert read_flags(store.root) == []


def test_a_caller_cannot_widen_beyond_the_bound_scopes(store):
    seeded(store)
    s = surface(store, ("public",))
    assert s.effective_scopes([RESTRICTED]) == frozenset()
    assert s.resolve_semantics(["node:chem:secret"], [RESTRICTED]).nodes == []


def test_bound_scopes_are_required(store):
    with pytest.raises(ValueError):
        Surface(store.root, set(), store=store)
    with pytest.raises(TypeError):
        Surface(store.root)  # type: ignore[call-arg]


def test_every_tool_response_carries_the_schema_version(store):
    seeded(store)
    s = surface(store)
    results = [
        *read_results(s, None).values(),
        s.flag_knowledge_gap("a gap"),
        s.propose_patch("node:chem:open@v1", "fix the title"),
    ]
    assert len(results) == 8
    for result in results:
        assert result.schema_version == SCHEMA_VERSION == "0.1"
        assert json.loads(result.model_dump_json())["schema_version"] == "0.1"
        assert isinstance(result.revision, int) and result.etag


def test_reads_see_revision_n_while_staging_and_n_plus_one_after_one_etag_change(store):
    s = surface(store)
    before = s.session_manifest()
    bundle = stage(store, [make_node("node:chem:open", title="Open screening protocol")])
    during = s.session_manifest()
    assert (during.revision, during.etag) == (before.revision, before.etag)
    assert s.browse_semantics("screening").items == []
    store.promote(bundle, ledger_update=None)
    after = s.session_manifest()
    assert after.revision == before.revision + 1
    assert after.etag != before.etag
    assert [i.node_id for i in s.browse_semantics("screening").items] == ["node:chem:open"]
    assert s.session_manifest().etag == after.etag  # changed once, then stable


def test_every_read_tool_reports_the_revision_it_read(store):
    seeded(store)
    s = surface(store)
    revisions = {r.revision for r in read_results(s, None).values()}
    assert revisions == {store.current().revision}


def test_session_manifest_summarises_the_canon(store):
    manifest = surface(store).session_manifest()
    assert manifest.constitution_version == "1.0.0"
    assert "context" in manifest.closed_enums["dimensions"]
    assert len(manifest.invariants) >= 1


def test_assemble_packet_wraps_the_compiler_and_its_budget_error(store):
    seeded(store)
    s = surface(store)
    ok = s.assemble_context_packet(INTENT, token_budget=2048)
    assert ok.packet is not None and ok.packet.items
    assert {i.node_id for i in ok.packet.items if i.kind != "canon_rule"} == {"node:chem:open"}
    small = s.assemble_context_packet(INTENT, token_budget=10)
    assert small.packet is None and small.error.error == "budget_too_small"


def test_browse_filters_by_dimension_and_tag(store):
    seeded(store)
    s = surface(store)
    assert [i.node_id for i in s.browse_semantics("screening", dimension="kinetic").items]
    assert s.browse_semantics("screening", dimension="nonesuch").items == []
    assert s.browse_semantics("screening", tag="SOP").items
    assert s.browse_semantics("screening", tag="ReactionGraph").items
    assert s.browse_semantics("screening", tag="unrelated").items == []


def test_resolve_semantics_returns_the_node_in_full(store):
    seeded(store)
    node = surface(store).resolve_semantics(["node:chem:open", "node:chem:missing"]).nodes[0]
    assert node.node_id == "node:chem:open"
    assert node.owner_role == "Computational Chemistry Lead"
    assert node.triggers == ["new_target_scaffold_registered"]
    assert node.trust_state == "HITL"
    assert node.sources == ["src:transcript:2026-11-10-example-sync"]


def test_resolve_workflow_by_trigger_returns_template_steps_authority_and_trust(store):
    seeded(store)
    result = surface(store).resolve_workflow("new_target_scaffold_registered")
    assert [w.node_id for w in result.workflows] == ["node:chem:open"]
    flow = result.workflows[0]
    assert flow.template_id == "tpl:kinetic_sop:v1"
    assert flow.steps == [
        "Register the scaffold.",
        "A human reviews any novel scaffold before the high-fidelity tier.",
    ]
    assert flow.decision_authority == "human_required_for_novel_scaffolds"
    assert flow.trust_state == "HITL"


def test_resolve_workflow_by_node_id_and_unknown_input(store):
    seeded(store)
    s = surface(store)
    assert [w.node_id for w in s.resolve_workflow("node:chem:open").workflows] == ["node:chem:open"]
    assert s.resolve_workflow("node:chem:nonesuch").workflows == []
    assert s.resolve_workflow("no_such_trigger").workflows == []


def test_resolve_workflow_follows_inter_edges_and_reports_supersedes(store):
    a = make_node("node:chem:a", title="Alpha")
    b = make_node("node:chem:b", title="Beta")
    c = make_node("node:chem:c", title="Gamma", acl=(RESTRICTED,))
    publish(store, [a, b, c], [make_edge("edge:e1", "node:chem:a", "node:chem:b")])
    publish(
        store,
        [
            make_node(
                "node:chem:a",
                version=2,
                title="Alpha two",
                supersedes_version=1,
                supersedes_dimension="kinetic",
            )
        ],
    )
    flow = surface(store).resolve_workflow("node:chem:a").workflows[0]
    assert flow.version == 2 and flow.supersedes_version == 1
    assert [(r.node_id, r.relation, r.projection_scope) for r in flow.related] == [
        ("node:chem:b", "uses", "inter")
    ]


def test_flag_tools_append_a_flag_with_scopes_and_revision(store):
    publish(store, [make_node("node:chem:open")])
    s = surface(store, ("public", RESTRICTED))
    gap = s.flag_knowledge_gap("no step for X", ["node:chem:open@v1"], "detail", ["public"])
    patch = s.propose_patch("node:chem:open@v1", "step 2 is out of date")
    assert gap.accepted and patch.accepted and gap.flag_id != patch.flag_id
    lines = read_flags(store.root)
    assert [line["kind"] for line in lines] == ["gap", "patch"]
    assert lines[0]["effective_scopes"] == ["public"]
    assert lines[1]["effective_scopes"] == sorted({"public", RESTRICTED})
    assert lines[0]["graph_revision"] == str(store.current().revision) == "1"
    assert lines[1]["node_refs"] == ["node:chem:open@v1"]


def test_rate_limited_flag_is_reported_not_raised(store):
    (store.root / "config" / "flags.yaml").write_text("rate_per_minute: 2\n")
    s = surface(store)
    results = [s.flag_knowledge_gap(f"gap {i}") for i in range(3)]
    assert [r.accepted for r in results] == [True, True, False]
    assert results[2].reason == "rate_limited"
    assert len(read_flags(store.root)) == 2


def test_an_oversized_flag_is_refused_with_a_reason(store):
    result = surface(store).flag_knowledge_gap("big", detail="x" * 20000)
    assert result.accepted is False and result.reason == "invalid_or_too_large"
    assert read_flags(store.root) == []


def test_the_core_modules_do_not_import_mcp():
    import subprocess
    import sys

    code = (
        "import sys, hakf.mcp_server, hakf.mcp_stdio, hakf.cli, hakf.bench\n"
        "assert 'mcp' not in sys.modules, 'mcp was imported'\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
