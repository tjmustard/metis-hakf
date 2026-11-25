"""TemplateRegistry, CanonGuard and init_instance."""

import hashlib
import shutil
from pathlib import Path

import pytest

from hakf.core import canon as cg
from hakf.core.models import Hyperedge
from hakf.core.paths import PathEscape
from hakf.core.templates import CanonLoadError, TemplateRegistry
from hakf.instance import AlreadyInitialised, init_instance

PACKAGED = Path(cg.PACKAGED_CANON)
HUMAN = "human:tj"
YES = lambda summary: True  # noqa: E731
NO = lambda summary: False  # noqa: E731
TS = "2026-11-25T00:00:00+00:00"

PROV = {
    "source_id": "src:1",
    "source_type": "doc",
    "source_hash": "h",
    "section_path": "a",
    "quote_snippet": "q",
    "snippet_hash": "s",
}


def _node(template_id: str) -> dict:
    n = {
        "id": "node:chem:thing",
        "title": "T",
        "tier": 1,
        "node_family": "sop",
        "dimensions": ["context", "kinetic"],
        "template_id": template_id,
        "acl_scopes": ["team"],
        "decay_rate": "low",
        "trust_state": "HITL",
        "valid_from": TS,
        "context_projection": {"summary": "s"},
        "kinetic_projection": {"owner_role": "chemist", "decision_authority": "lead"},
        "self_cross_relations": [
            {
                "relation": "governs_execution",
                "from_dimension": "context",
                "to_dimension": "kinetic",
            }
        ],
        "provenance": [PROV],
        "sections": {"Context Projection": "c", "Kinetic Projection": "k"},
    }
    if template_id == "tpl:domain_concept:v1":
        n.update(
            dimensions=["context"],
            node_family="term",
            kinetic_projection=None,
            self_cross_relations=[],
            sections={"Context Projection": "c"},
        )
    return n


@pytest.fixture(scope="module")
def reg():
    return TemplateRegistry.load(PACKAGED)


@pytest.fixture
def inst(tmp_path):
    root = tmp_path / "inst"
    init_instance(root, HUMAN, YES)
    return root


ALL = ["tpl:domain_concept:v1", "tpl:decision_record:v1", "tpl:kinetic_sop:v1"]


@pytest.mark.parametrize("tid", ALL)
def test_complete_node_passes(reg, tid):
    res = reg.validate(_node(tid))
    assert res.ok, res


@pytest.mark.parametrize("tid", ALL)
def test_each_missing_required_field_is_named(reg, tid):
    for fld in reg.templates[tid].required_frontmatter_fields:
        n = _node(tid)
        head, _, tail = fld.partition(".")
        if tail:
            n[head] = {k: v for k, v in (n[head] or {}).items() if k != tail} or None
        else:
            del n[head]
        res = reg.validate(n)
        assert not res.ok and fld in res.missing_fields, fld


@pytest.mark.parametrize("empty", [None, "", []])
def test_empty_values_count_as_missing(reg, empty):
    n = _node("tpl:kinetic_sop:v1")
    n["title"] = empty
    assert "title" in reg.validate(n).missing_fields


def test_closed_enums(reg):
    for key, bad in [
        ("node_family", "widget"),
        ("decay_rate", "x"),
        ("trust_state", "X"),
        ("dimensions", ["context", "kinetic", "x"]),
    ]:
        n = _node("tpl:kinetic_sop:v1")
        n[key] = bad
        assert reg.validate(n).enum_errors, key
    n = _node("tpl:kinetic_sop:v1")
    n["provenance"] = [{**PROV, "source_type": "rumour"}]
    assert reg.validate(n).enum_errors
    n = _node("tpl:kinetic_sop:v1")
    n["self_cross_relations"][0]["to_dimension"] = "spatial"
    assert reg.validate(n).enum_errors
    n = _node("tpl:kinetic_sop:v1")
    n["template_id"] = "tpl:nope:v1"
    assert reg.validate(n).enum_errors


def test_kinetic_sop_needs_both_projections(reg):
    n = _node("tpl:kinetic_sop:v1")
    n["context_projection"] = None
    res = reg.validate(n)
    assert not res.ok and "context_projection.summary" in res.missing_fields
    assert any("context_projection" in e for e in res.dimension_errors)
    n = _node("tpl:kinetic_sop:v1")
    n["sections"]["Kinetic Projection"] = "  "
    res = reg.validate(n)
    assert not res.ok and "Kinetic Projection" in res.missing_sections
    assert any("Kinetic Projection" in e for e in res.dimension_errors)
    n = _node("tpl:kinetic_sop:v1")
    n["dimensions"] = ["kinetic"]
    assert any("'context'" in e for e in reg.validate(n).dimension_errors)


def _edge(scope="inter", relation="governs", dims=("context", "kinetic")):
    return Hyperedge(
        id="edge:a",
        relation=relation,
        projection_scope=scope,
        acl_scopes=["team"],
        endpoints=[
            {"node_id": f"node:x:n{i}", "dimension": d, "role": "r"} for i, d in enumerate(dims)
        ],
    )


def test_edges(reg):
    assert reg.validate_edge(_edge()).ok
    assert reg.validate_edge(_edge("intra_context", dims=("context", "context"))).ok
    assert not reg.validate_edge(_edge("intra_context")).ok
    assert not reg.validate_edge(_edge("intra_kinetic", dims=("kinetic", "context"))).ok
    assert not reg.validate_edge(_edge("inter", dims=("context", "context"))).ok
    assert not reg.validate_edge(_edge("bogus")).ok
    assert not reg.validate_edge(_edge("self_cross")).ok
    assert reg.validate_edge(_edge("self_cross"), authored=False).ok
    assert not reg.validate_edge(_edge(relation="supersedes")).ok
    assert reg.validate_edge(_edge(relation="supersedes"), authored=False).ok


def test_guard_refuses_agents_nonhumans_and_missing_or_declining_confirmer(inst):
    before = cg.canon_sha256(inst)
    for actor, conf in [("agent:x", YES), ("curator", YES), (HUMAN, None), (HUMAN, NO)]:
        with pytest.raises(cg.CanonViolation):
            cg.write_canon(inst, "templates/new.yaml", "a: 1\n", actor, conf, "why")
    assert cg.canon_sha256(inst) == before
    assert not (inst / "canon/templates/new.yaml").exists()
    assert len(cg.load_ratifications(inst)) == 1


def test_human_write_succeeds_and_is_recorded(inst):
    seen = []
    rec = cg.write_canon(
        inst, "templates/new.yaml", "a: 1\n", HUMAN, lambda s: seen.append(s) or True, "add"
    )
    assert (inst / "canon/templates/new.yaml").read_text() == "a: 1\n"
    recs = cg.load_ratifications(inst)
    assert [r["kind"] for r in recs] == ["init", "canon"]
    assert recs[-1] == rec and rec["canon_sha256"] == cg.canon_sha256(inst)
    assert rec["sha256"] == hashlib.sha256(b"a: 1\n").hexdigest() and rec["actor"] == HUMAN
    assert seen and "templates/new.yaml" in seen[0]
    cg.verify_drift(inst)


def test_write_canon_cannot_escape(inst):
    with pytest.raises(PathEscape):
        cg.write_canon(inst, "../outside.txt", "x", HUMAN, YES, "no")


def test_direct_edit_is_drift(inst):
    cg.verify_drift(inst)
    p = inst / "canon/templates/kinetic_sop.yaml"
    p.write_text(p.read_text() + "# edit\n")
    with pytest.raises(cg.CanonDrift):
        cg.verify_drift(inst)
    src = inst / "doc.md"
    src.write_text("x")
    with pytest.raises(cg.CanonDrift):  # a record must not bless a drifted Canon
        cg.ratify_source(inst, src, HUMAN, YES, "r")


def test_ratify_source(inst):
    src = inst / "doc.md"
    src.write_text("hello")
    with pytest.raises(cg.CanonViolation):
        cg.ratify_source(inst, src, "agent:x", YES, "r")
    rec = cg.ratify_source(inst, src, HUMAN, YES, "r")
    assert rec["kind"] == "source" and rec["sha256"] == hashlib.sha256(b"hello").hexdigest()


def test_authority(inst):
    assert cg.authority("canon") == 5 and cg.authority("slack", inst) == 1
    with pytest.raises(cg.UnknownSourceType):
        cg.authority("rumour")


def test_canon_sha256_is_defined_as_specified(inst):
    lines = sorted(
        f"canon/{p.relative_to(inst / 'canon').as_posix()}\t"
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}\n"
        for p in [inst / "canon/constitution.yaml", *(inst / "canon/templates").glob("*.yaml")]
    )
    assert cg.canon_sha256(inst) == hashlib.sha256("".join(lines).encode()).hexdigest()


def test_init_instance(inst):
    reg = TemplateRegistry.load(inst / "canon")
    assert set(reg.templates) == set(ALL)
    assert not (inst / "canon/RATIFICATION.json").exists()
    for d in ("graph", "queue/flags", "queue/state", "config"):
        assert (inst / d).is_dir()
    for f in ("judges", "connectors", "store", "packet", "flags", "bootstrap"):
        assert (inst / f"config/{f}.yaml").is_file()
    recs = cg.load_ratifications(inst)
    assert len(recs) == 1 and recs[0]["kind"] == "init"
    rat_sha = hashlib.sha256((PACKAGED / "RATIFICATION.json").read_bytes()).hexdigest()
    assert rat_sha in recs[0]["reason"]
    cg.verify_drift(inst)
    with pytest.raises(AlreadyInitialised):
        init_instance(inst, HUMAN, YES)


def test_init_requires_a_human_confirmer(tmp_path):
    for actor, conf in [("agent:x", YES), (HUMAN, None), (HUMAN, NO)]:
        with pytest.raises(cg.CanonViolation):
            init_instance(tmp_path / "i", actor, conf)
    assert not (tmp_path / "i" / "canon").exists()


@pytest.mark.parametrize("bad", ["0", "-1", '"1"', "1.5", "true"])
def test_min_provenance_refs_must_be_an_int_of_at_least_one(tmp_path, bad):
    canon = tmp_path / "canon"
    shutil.copytree(PACKAGED, canon)
    path = canon / "templates" / "domain_concept.yaml"
    text = path.read_text()
    assert "min_provenance_refs: 1" in text
    path.write_text(text.replace("min_provenance_refs: 1", f"min_provenance_refs: {bad}"))
    with pytest.raises(CanonLoadError, match="domain_concept.yaml"):
        TemplateRegistry.load(canon)


def test_starter_templates_all_require_one_provenance_ref(reg):
    assert {t.min_provenance_refs for t in reg.templates.values()} == {1}
