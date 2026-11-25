"""HAKF's own dict-based incidence index over a compiled hypergraph (D-8)."""

from collections.abc import Iterable
from typing import Any

from hakf.core.ids import parse_version_ref

PUBLIC = "public"


def _logical(endpoint: dict[str, Any]) -> str:
    if "node_id" in endpoint:
        return endpoint["node_id"]
    return parse_version_ref(endpoint["node_ref"])[0]


class IncidenceIndex:
    """Answers edge and neighbour queries; ACL filtering is on edges, not endpoints."""

    def __init__(self, edges: dict[str, dict[str, Any]], incidence: dict[str, list[str]]) -> None:
        """Use ``from_compiled`` rather than calling this directly."""
        self._edges = edges
        self._incidence = incidence

    @classmethod
    def from_compiled(cls, obj: dict[str, Any]) -> "IncidenceIndex":
        """Build the index from a ``HypergraphCompiler.compile`` result."""
        edges = {e["id"]: e for e in obj["edges"]}
        incidence: dict[str, list[str]] = {}
        for eid, edge in edges.items():
            for ep in edge["endpoints"]:
                ids = incidence.setdefault(_logical(ep), [])
                if eid not in ids:
                    ids.append(eid)
        return cls(edges, {k: sorted(v) for k, v in incidence.items()})

    def _visible(self, edge: dict[str, Any], scopes: Iterable[str] | None) -> bool:
        if scopes is None:
            return True
        acl = set(edge["acl_scopes"])
        return PUBLIC in acl or bool(acl & set(scopes))

    def edges_of(self, logical_id: str, scopes: Iterable[str] | None = None) -> list[str]:
        """Return the sorted ids of edges touching ``logical_id`` that ``scopes`` may see."""
        scopes = None if scopes is None else list(scopes)
        return [
            eid
            for eid in self._incidence.get(logical_id, [])
            if self._visible(self._edges[eid], scopes)
        ]

    def nodes_of(self, edge_id: str) -> list[str]:
        """Return the sorted distinct logical ids at the ends of ``edge_id``."""
        return sorted({_logical(ep) for ep in self._edges[edge_id]["endpoints"]})

    def neighbors(
        self,
        logical_id: str,
        scopes: Iterable[str] | None = None,
        relations: Iterable[str] | None = None,
        scopes_filter: Iterable[str] | None = None,
    ) -> list[str]:
        """Return sorted logical ids sharing a visible edge with ``logical_id``.

        Args:
            logical_id: The node to start from.
            scopes: The caller's ACL scopes; None applies no ACL filter.
            relations: Keep only edges with one of these relations.
            scopes_filter: Keep only edges with one of these ``projection_scope`` values.
        """
        rels = None if relations is None else set(relations)
        proj = None if scopes_filter is None else set(scopes_filter)
        found: set[str] = set()
        for eid in self.edges_of(logical_id, scopes):
            edge = self._edges[eid]
            if rels is not None and edge["relation"] not in rels:
                continue
            if proj is not None and edge["projection_scope"] not in proj:
                continue
            found.update(self.nodes_of(eid))
        found.discard(logical_id)
        return sorted(found)
