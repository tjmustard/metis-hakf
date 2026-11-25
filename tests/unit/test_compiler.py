"""Compiler determinism, compiled edges, authored-edge refusal and incidence queries."""

import hashlib
import random
import subprocess
import sys
from pathlib import Path

import pytest

from hakf.core.compiler import (
    DanglingEndpoint,
    DanglingVersion,
    HypergraphCompiler,
    InvalidEdge,
    dumps_compiled,
)
from hakf.core.models import Hyperedge, Node
from hakf.core.nodefile import load_node
from hakf.core.templates import TemplateRegistry
from hakf.store.incidence import IncidenceIndex

ROOT = Path(__file__).resolve().parents[2]
FIX = next((ROOT / "tests" / "fixtures" / "nodes").glob("*.md"))
CANON = ROOT / "src" / "hakf" / "_data" / "canon"


@pytest.fixture(scope="module")
def comp():
    return HypergraphCompiler(TemplateRegistry.load(CANON))


def node(id_="node:chem:a", version=1, **over) -> Node:
    d = load_node(FIX).model_dump(mode="json")
    d.update(id=id_, version=version, self_cross_relations=[], supersedes_version=None)
    d.update(supersedes_dimension=None, acl_scopes=["public"])
    d.update(over)
    return Node.model_validate(d)


def edge(id_="edge:e1", a="node:chem:a", b="node:chem:b", scope="inter", relation="uses", acl=None):
    dims = ("context", "kinetic") if scope == "inter" else (scope[6:],) * 2
    return Hyperedge.model_validate(
        {
            "id": id_,
            "relation": relation,
            "projection_scope": scope,
            "acl_scopes": acl or ["public"],
            "endpoints": [
                {"node_id": a, "dimension": dims[0], "role": "r1"},
                {"node_id": b, "dimension": dims[1], "role": "r2"},
            ],
        }
    )


def sha(obj) -> str:
    return hashlib.sha256(dumps_compiled(obj).encode()).hexdigest()


def test_byte_identical_over_repeats_and_shuffles(comp):
    nodes = [
        node("node:chem:a"),
        node("node:chem:b", acl_scopes=["team"]),
        node("node:chem:b", 2, supersedes_version=1, supersedes_dimension="kinetic"),
    ]
    edges = [edge("edge:e1"), edge("edge:e2", relation="other"), edge("edge:e3", relation="x")]
    first = sha(comp.compile(nodes, edges))
    assert sha(comp.compile(nodes, edges)) == first
    rng = random.Random(7)
    for _ in range(5):
        n2, e2 = nodes[:], edges[:]
        rng.shuffle(n2)
        rng.shuffle(e2)
        assert sha(comp.compile(n2, e2)) == first
    assert dumps_compiled({"b": 1, "a": "é"}) == '{"a":"é","b":1}\n'


def test_one_self_cross_edge_per_relation(comp):
    rel = {"relation": "governs_execution", "from_dimension": "context", "to_dimension": "kinetic"}
    out = comp.compile([node(self_cross_relations=[rel])], [])
    assert out["schema"] == "hakf.hypergraph/v1"
    (e,) = out["edges"]
    assert e["id"] == "compiled:self_cross:node:chem:a@v1:governs_execution"
    assert e["projection_scope"] == "self_cross" and e["acl_scopes"] == ["public"]
    assert [x["role"] for x in e["endpoints"]] == ["from", "to"]
    assert out["incidence"] == {"node:chem:a": [e["id"]]}
    assert out["nodes"]["node:chem:a@v1"]["template_id"] == node().template_id


def test_supersedes_edge(comp):
    v2 = node(version=2, supersedes_version=1, supersedes_dimension="kinetic", acl_scopes=["team"])
    out = comp.compile([node(), v2], [])
    (e,) = out["edges"]
    assert e["id"] == "compiled:supersedes:node:chem:a@v2"
    assert e["projection_scope"] == "intra_kinetic" and e["relation"] == "supersedes"
    assert e["acl_scopes"] == ["team"]
    assert [(x["node_ref"], x["role"]) for x in e["endpoints"]] == [
        ("node:chem:a@v1", "superseded"),
        ("node:chem:a@v2", "superseding"),
    ]


def test_authored_self_cross_or_supersedes_refused(comp):
    nodes = [node("node:chem:a"), node("node:chem:b")]
    with pytest.raises(InvalidEdge):
        comp.compile(nodes, [edge(scope="intra_context", relation="supersedes")])
    bad = edge().model_copy(update={"projection_scope": "self_cross"})
    with pytest.raises(InvalidEdge):
        comp.compile(nodes, [bad])


def test_dangling_endpoint_and_version_raise(comp):
    with pytest.raises(DanglingEndpoint):
        comp.compile([node("node:chem:a")], [edge()])
    with pytest.raises(DanglingVersion):
        comp.compile([node(version=3, supersedes_version=2, supersedes_dimension="context")], [])


def test_incidence_queries(comp):
    nodes = [node("node:chem:a"), node("node:chem:b"), node("node:chem:c")]
    edges = [
        edge("edge:e1", "node:chem:a", "node:chem:b"),
        edge("edge:e2", "node:chem:a", "node:chem:c", relation="other", acl=["team"]),
    ]
    idx = IncidenceIndex.from_compiled(comp.compile(nodes, edges))
    assert idx.edges_of("node:chem:a") == ["edge:e1", "edge:e2"]
    assert idx.edges_of("node:chem:a", scopes=["other"]) == ["edge:e1"]  # e1 is public
    assert idx.edges_of("node:chem:a", scopes=["team"]) == ["edge:e1", "edge:e2"]
    assert idx.edges_of("node:chem:zzz") == []
    assert idx.nodes_of("edge:e2") == ["node:chem:a", "node:chem:c"]
    assert idx.neighbors("node:chem:a") == ["node:chem:b", "node:chem:c"]
    assert idx.neighbors("node:chem:a", scopes=["x"]) == ["node:chem:b"]
    assert idx.neighbors("node:chem:a", relations=["other"]) == ["node:chem:c"]
    assert idx.neighbors("node:chem:a", scopes_filter=["intra_context"]) == []
    assert idx.neighbors("node:chem:a", scopes_filter=["inter"]) == ["node:chem:b", "node:chem:c"]


def test_core_import_leaves_graph_libs_unloaded():
    code = (
        "import sys, hakf.core.compiler, hakf.store.incidence;"
        "sys.exit(any(m in sys.modules for m in ('hypernetx','igraph')))"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
