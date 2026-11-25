"""HypergraphCompiler: node versions and authored edges into one byte-identical hypergraph (R27)."""

import json
from typing import Any

from hakf.core.ids import parse_version_ref, version_ref
from hakf.core.models import Hyperedge, Node
from hakf.core.templates import TemplateRegistry
from hakf.errors import HakfError

SCHEMA = "hakf.hypergraph/v1"


class CompileError(HakfError):
    """Base class for compile failures."""


class InvalidEdge(CompileError):
    """An authored edge failed the registry's edge validation."""


class DanglingEndpoint(CompileError):
    """An authored edge endpoint names a logical id that no version provides."""


class DanglingVersion(CompileError):
    """A node's ``supersedes_version`` names a version that is not among the inputs."""


class DuplicateVersion(CompileError):
    """Two inputs share the same ``<id>@v<n>``, or two edges share an id."""


def dumps_compiled(obj: Any) -> str:
    """Serialise ``obj`` canonically: sorted keys, no spaces, UTF-8 text, trailing newline."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


def _node_entry(node: Node) -> dict[str, Any]:
    data = node.model_dump(mode="json")
    return {
        "id": data["id"],
        "version": data["version"],
        "template_id": data["template_id"],
        "dimensions": data["dimensions"],
        "acl_scopes": data["acl_scopes"],
        "valid_from": data["valid_from"],
        "valid_to": data["valid_to"],
    }


class HypergraphCompiler:
    """Compile versions and authored edges; the output is the source of truth."""

    def __init__(self, registry: TemplateRegistry) -> None:
        """Hold the registry that validates authored edges."""
        self.registry = registry

    def compile(self, versions: list[Node], edges: list[Hyperedge]) -> dict[str, Any]:
        """Return the hypergraph dict.

        Raises:
            DuplicateVersion: on a repeated version ref or edge id.
            InvalidEdge: when an authored edge fails ``validate_edge(authored=True)``.
            DanglingEndpoint: when an authored endpoint has no version.
            DanglingVersion: when ``supersedes_version`` has no matching version.
        """
        nodes: dict[str, Node] = {}
        for node in versions:
            ref = version_ref(node.id, node.version)
            if ref in nodes:
                raise DuplicateVersion(f"duplicate node version {ref}")
            nodes[ref] = node
        logical = {n.id for n in versions}

        out_edges: dict[str, dict[str, Any]] = {}

        def add(edge: dict[str, Any]) -> None:
            if edge["id"] in out_edges:
                raise DuplicateVersion(f"duplicate edge id {edge['id']}")
            out_edges[edge["id"]] = edge

        for edge in edges:
            result = self.registry.validate_edge(edge, authored=True)
            if not result.ok:
                raise InvalidEdge(
                    f"authored edge {edge.id}: {result.enum_errors + result.dimension_errors}"
                )
            for ep in edge.endpoints:
                if ep.node_id not in logical:
                    raise DanglingEndpoint(f"edge {edge.id}: no node {ep.node_id}")
            add(edge.model_dump(mode="json"))

        for ref, node in nodes.items():
            for rel in node.self_cross_relations:
                add(
                    {
                        "id": f"compiled:self_cross:{ref}:{rel.relation}",
                        "relation": rel.relation,
                        "projection_scope": "self_cross",
                        "acl_scopes": list(node.acl_scopes),
                        "endpoints": [
                            {"node_ref": ref, "dimension": rel.from_dimension, "role": "from"},
                            {"node_ref": ref, "dimension": rel.to_dimension, "role": "to"},
                        ],
                    }
                )
            if node.supersedes_version is not None:
                old = version_ref(node.id, node.supersedes_version)
                if old not in nodes:
                    raise DanglingVersion(f"{ref} supersedes {old}, which is not present")
                dim = node.supersedes_dimension
                add(
                    {
                        "id": f"compiled:supersedes:{ref}",
                        "relation": "supersedes",
                        "projection_scope": f"intra_{dim}",
                        "acl_scopes": list(node.acl_scopes),
                        "endpoints": [
                            {"node_ref": old, "dimension": dim, "role": "superseded"},
                            {"node_ref": ref, "dimension": dim, "role": "superseding"},
                        ],
                    }
                )

        incidence: dict[str, set[str]] = {}
        for eid, edge in out_edges.items():
            for ep in edge["endpoints"]:
                lid = ep["node_id"] if "node_id" in ep else parse_version_ref(ep["node_ref"])[0]
                incidence.setdefault(lid, set()).add(eid)

        return {
            "schema": SCHEMA,
            "nodes": {ref: _node_entry(n) for ref, n in sorted(nodes.items())},
            "edges": [out_edges[k] for k in sorted(out_edges)],
            "incidence": {k: sorted(v) for k, v in sorted(incidence.items())},
        }
