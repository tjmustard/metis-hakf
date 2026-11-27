"""One failing-validation test per rule in the models."""

import copy
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from hakf.core import models as m
from hakf.core.nodefile import load_node

FIX = next((Path(__file__).resolve().parents[1] / "fixtures" / "nodes").glob("*.md"))
TS = "2026-11-25T00:00:00Z"


def node_data() -> dict:
    d = load_node(FIX).model_dump(mode="json")
    return copy.deepcopy(d)


def edge_data() -> dict:
    return {
        "id": "edge:001",
        "relation": "requires_input_schema",
        "projection_scope": "inter",
        "acl_scopes": ["public"],
        "endpoints": [
            {"node_id": "node:chem:a", "dimension": "context", "role": "r1"},
            {"node_id": "node:chem:b", "dimension": "kinetic", "role": "r2"},
        ],
    }


def flag_data(detail: str = "d") -> dict:
    return {
        "flag_id": "f1",
        "ts": TS,
        "kind": "gap",
        "effective_scopes": ["public"],
        "intent": "i",
        "node_refs": [],
        "detail": detail,
        "graph_revision": "r1",
    }


def test_valid_node_and_edge_load():
    assert m.Node.model_validate(node_data()).version == 1
    assert m.Hyperedge.model_validate(edge_data()).endpoints[0].node_id == "node:chem:a"


@pytest.mark.parametrize("bad_id", ["node:x", "node:A:b", "node:a/b", "edge:a:b"])
def test_node_id_must_match_grammar(bad_id):
    d = node_data() | {"id": bad_id}
    with pytest.raises(ValidationError):
        m.Node.model_validate(d)


def test_node_version_at_least_one():
    with pytest.raises(ValidationError):
        m.Node.model_validate(node_data() | {"version": 0})


@pytest.mark.parametrize("sv", [2, 3, 0])
def test_supersedes_version_must_be_below_version(sv):
    d = node_data() | {"version": 2, "supersedes_version": sv, "supersedes_dimension": "context"}
    with pytest.raises(ValidationError):
        m.Node.model_validate(d)


def test_supersedes_ok_when_below_version():
    d = node_data() | {"version": 2, "supersedes_version": 1, "supersedes_dimension": "kinetic"}
    assert m.Node.model_validate(d).supersedes_version == 1


def test_supersedes_dimension_iff_supersedes_version():
    with pytest.raises(ValidationError):
        m.Node.model_validate(node_data() | {"version": 2, "supersedes_version": 1})
    with pytest.raises(ValidationError):
        m.Node.model_validate(node_data() | {"supersedes_dimension": "context"})
    with pytest.raises(ValidationError):
        m.Node.model_validate(
            node_data() | {"version": 2, "supersedes_version": 1, "supersedes_dimension": "other"}
        )


def test_valid_to_not_before_valid_from():
    with pytest.raises(ValidationError):
        m.Node.model_validate(node_data() | {"valid_to": "2026-11-23T00:00:00Z"})
    assert m.Node.model_validate(node_data() | {"valid_to": "2026-11-24T00:00:00Z"})


def test_node_forbids_extra_fields_and_naive_datetimes():
    with pytest.raises(ValidationError):
        m.Node.model_validate(node_data() | {"surprise": 1})
    with pytest.raises(ValidationError):
        m.Node.model_validate(node_data() | {"updated_at": "2026-11-25T00:00:00"})


def test_projections_allow_extra_fields():
    assert m.ContextProjection(summary="s", note="n").model_extra == {"note": "n"}
    kp = m.KineticProjection(owner_role="o", decision_authority="d", extra_x=1)
    assert kp.model_extra == {"extra_x": 1}
    assert kp.triggers == [] and kp.steps_ref is None


def test_provenance_and_relation_forbid_extra():
    with pytest.raises(ValidationError):
        m.SelfCrossRelation(relation="r", from_dimension="a", to_dimension="b", x=1)
    with pytest.raises(ValidationError):
        m.Provenance.model_validate(node_data()["provenance"][0] | {"x": 1})


def test_edge_needs_two_endpoints():
    d = edge_data()
    d["endpoints"] = d["endpoints"][:1]
    with pytest.raises(ValidationError):
        m.Hyperedge.model_validate(d)


def test_edge_endpoints_must_be_distinct_nodes():
    d = edge_data()
    d["endpoints"][1]["node_id"] = d["endpoints"][0]["node_id"]
    with pytest.raises(ValidationError):
        m.Hyperedge.model_validate(d)


def test_edge_and_endpoint_ids_match_grammar():
    with pytest.raises(ValidationError):
        m.Hyperedge.model_validate(edge_data() | {"id": "edge:A"})
    d = edge_data()
    d["endpoints"][0]["node_id"] = "node:x"
    with pytest.raises(ValidationError):
        m.Hyperedge.model_validate(d)


def test_flag_line_limit_is_16384_bytes():
    base = len(m.GapFlag.model_validate(flag_data("")).to_json_line().encode())
    ok = m.GapFlag.model_validate(flag_data("x" * (16384 - base)))
    assert len(ok.to_json_line().encode()) == 16384
    with pytest.raises(ValidationError) as e:
        m.GapFlag.model_validate(flag_data("x" * (16385 - base)))
    assert isinstance(e.value, ValueError)


def test_flag_limit_counts_bytes_not_characters():
    base = len(m.GapFlag.model_validate(flag_data("")).to_json_line().encode())
    with pytest.raises(ValidationError):
        m.GapFlag.model_validate(flag_data("é" * ((16384 - base) // 2 + 1)))


def test_flag_kind_enum_and_line_is_single_sorted_json():
    with pytest.raises(ValidationError):
        m.GapFlag.model_validate(flag_data() | {"kind": "other"})
    line = m.GapFlag.model_validate(flag_data("a\nb")).to_json_line()
    assert "\n" not in line and line.startswith('{"detail"')


def test_flag_resolution_enum():
    r = m.FlagResolution(flag_id="f", resolution="dismissed", actor="human", ts=TS)
    assert r.bundle_id is None
    with pytest.raises(ValidationError):
        m.FlagResolution(flag_id="f", resolution="ignored", actor="h", ts=TS)


def test_judge_verdict_enum_and_nonnegative_numbers():
    inv = {
        "canon_compliant": True,
        "provenance_grounded": True,
        "no_contradiction": True,
        "template_complete": True,
    }
    good = {
        "judge_id": "judge:a",
        "model": "x",
        "verdict": "CONFIDENT_ACCEPT",
        "invariants": inv,
        "input_tokens": 1,
        "output_tokens": 2,
        "cost_usd": 0.01,
        "latency_ms": 3,
    }
    assert m.JudgeVerdict.model_validate(good)
    for bad in [{"verdict": "MAYBE"}, {"input_tokens": -1}, {"cost_usd": -0.1}, {"latency_ms": -1}]:
        with pytest.raises(ValidationError):
            m.JudgeVerdict.model_validate(good | bad)
    with pytest.raises(ValidationError):
        m.JudgeVerdict.model_validate(
            good | {"invariants": {k: v for k, v in inv.items() if k != "no_contradiction"}}
        )


def test_judge_error_kind_enum():
    for kind in ("timeout", "parse_failure", "refusal", "other"):
        assert m.JudgeError(judge_id="j", model="m", kind=kind, detail="d")
    with pytest.raises(ValidationError):
        m.JudgeError(judge_id="j", model="m", kind="crash", detail="d")


def test_packet_item_kind_and_version():
    base = {
        "kind": "canon_rule",
        "text": "t",
        "node_id": "node:a:b",
        "version": 1,
        "source_type": "canon",
        "trust_state": "HITL",
        "hitl_warning": True,
    }
    assert m.PacketItem.model_validate(base).citations == []
    with pytest.raises(ValidationError):
        m.PacketItem.model_validate(base | {"kind": "opinion"})
    with pytest.raises(ValidationError):
        m.Citation(node_id="node:a:b", version=0, source_id="s", section_path="p")


def test_context_packet_and_error():
    p = m.ContextPacket(schema_version=1, revision="r", etag="e", effective_scopes=["public"])
    assert p.items == [] and p.truncated is False and p.omitted_count == 0
    with pytest.raises(ValidationError):
        m.ContextPacket(
            schema_version=1, revision="r", etag="e", effective_scopes=[], omitted_count=-1
        )
    assert m.PacketError(error="budget_too_small", min_budget=256).min_budget == 256
    with pytest.raises(ValidationError):
        m.PacketError(error="budget_too_small", min_budget=-1)


def test_bundle_manifest_nodes_are_version_refs():
    ok = {
        "bundle_id": "b1",
        "created_at": TS,
        "actor": "curator",
        "nodes": ["node:chem:sop@v2"],
        "route": "hitl",
    }
    b = m.BundleManifest.model_validate(ok)
    assert b.base_revision is None and b.resolves_flags == [] and b.verdicts == {}
    for bad in ["node:chem:sop", "node:chem:sop@v0", "bogus@v1"]:
        with pytest.raises(ValidationError):
            m.BundleManifest.model_validate(ok | {"nodes": [bad]})


def test_source_envelope_requires_tz_aware_fetched_at():
    d = {
        "source_id": "s",
        "source_type": "doc",
        "acl_scopes": ["instance"],
        "path": "p",
        "text": "t",
        "sha256": "0" * 64,
    }
    assert m.SourceEnvelope.model_validate(d | {"fetched_at": TS}).fetched_at == datetime(
        2026, 11, 25, tzinfo=timezone.utc
    )
    with pytest.raises(ValidationError):
        m.SourceEnvelope.model_validate(d | {"fetched_at": "2026-11-25T00:00:00"})


def test_models_do_not_hard_code_canon_enums():
    # Canon owns these; the TemplateRegistry (slice 03) checks them, so any string passes here.
    d = node_data() | {"node_family": "made-up", "decay_rate": "whenever", "trust_state": "MAYBE"}
    assert m.Node.model_validate(d).node_family == "made-up"


def test_gap_flag_accepts_secret_quarantined_kind():
    from datetime import datetime, timezone

    from hakf.core.models import GapFlag

    flag = GapFlag(
        flag_id="flag:secret-quarantined:0123456789abcdef",
        ts=datetime(2026, 1, 1, tzinfo=timezone.utc),
        kind="secret_quarantined",
        effective_scopes=["instance"],
        intent="quarantined",
        detail='{"count":1,"pattern_ids":["jwt"]}',
        graph_revision="unversioned",
    )
    assert flag.kind == "secret_quarantined"


@pytest.mark.parametrize("kind", ["source_tombstoned", "suspicious_mass_deletion"])
def test_gap_flag_accepts_the_slack_deletion_kinds(kind):
    from datetime import datetime, timezone

    from hakf.core.models import GapFlag

    flag = GapFlag(
        flag_id=f"flag:{kind}:0123456789abcdef",
        ts=datetime(2026, 1, 1, tzinfo=timezone.utc),
        kind=kind,
        effective_scopes=["team"],
        node_refs=["node:ops:supplier"],
        intent="deleted at source",
        detail='{"ts":"1.000001"}',
        graph_revision="3",
    )
    assert flag.kind == kind


def test_gap_flag_accepts_the_purge_advisory_kind():
    from datetime import datetime, timezone

    from hakf.core.models import GapFlag

    flag = GapFlag(
        flag_id="flag:purge-affected:0123456789abcdef",
        ts=datetime(2026, 1, 1, tzinfo=timezone.utc),
        kind="purge_affected_template",
        effective_scopes=["instance"],
        intent="a purge removed bundles from this template's history",
        detail='{"removed_bundles":2,"template_id":"tpl:x"}',
        graph_revision="4",
    )
    assert flag.kind == "purge_affected_template" and flag.node_refs == []


def test_gap_flag_still_refuses_an_unknown_kind():
    from datetime import datetime, timezone

    from hakf.core.models import GapFlag

    with pytest.raises(ValueError):
        GapFlag(
            flag_id="flag:x",
            ts=datetime(2026, 1, 1, tzinfo=timezone.utc),
            kind="purge_affected_templates",  # near miss: one letter too many
            effective_scopes=["team"],
            intent="i",
            detail="d",
            graph_revision="1",
        )
