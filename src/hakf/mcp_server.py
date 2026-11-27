"""The seven tool functions behind ``hakf serve`` (D-5: plain typed Python first).

``Surface`` binds an instance root and the scopes fixed at launch. Every tool intersects the
caller's requested scopes with the bound ones, so a caller can only narrow them (US-019), and an
empty intersection returns an empty result rather than an error that would reveal what exists.
Every read tool reads the snapshot once per call (US-006). This module never imports ``mcp``.
"""

import hashlib
import os
import uuid
from collections import deque
from collections.abc import Collection, Iterable
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from hakf.core.clock import Clock, SystemClock
from hakf.core.context import ContextCompiler, _steps, load_packet_config
from hakf.core.ids import parse_version_ref
from hakf.core.models import ContextPacket, GapFlag, Node, PacketError
from hakf.core.templates import TemplateRegistry
from hakf.curate.retrieval import HybridNodeIndex
from hakf.queue.flags import RateLimited, append_flag
from hakf.queue.purge_pending import PurgeInProgress
from hakf.store.base import HypergraphStore, SnapshotView
from hakf.store.git_markdown import GitMarkdownStore

SCHEMA_VERSION = "0.1"
BROWSE_LIMIT = 20
_RELATED_SCOPES = frozenset({"inter", "intra_kinetic", "self_cross"})


class _Result(BaseModel):
    """Common envelope: every tool response names the schema and the snapshot it read."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["0.1"] = SCHEMA_VERSION
    revision: int
    etag: str


class SessionManifest(_Result):
    """The Canon summary a session starts from."""

    constitution_version: str = ""
    closed_enums: dict[str, list[str]] = Field(default_factory=dict)
    invariants: list[str] = Field(default_factory=list)


class PacketResult(_Result):
    """``assemble_context_packet``: a packet, or the reason there is none."""

    packet: ContextPacket | None = None
    error: PacketError | None = None


class BrowseItem(BaseModel):
    """One node a browse matched."""

    model_config = ConfigDict(extra="forbid")

    node_id: str
    version: int
    title: str
    template_id: str
    node_family: str
    dimensions: list[str]
    summary: str = ""
    trust_state: str


class BrowseResult(_Result):
    """``browse_semantics``."""

    items: list[BrowseItem] = Field(default_factory=list)


class NodeDetail(BrowseItem):
    """A node resolved in full."""

    canonical_terms: list[str] = Field(default_factory=list)
    owner_role: str | None = None
    decision_authority: str | None = None
    triggers: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


class ResolveResult(_Result):
    """``resolve_semantics``."""

    nodes: list[NodeDetail] = Field(default_factory=list)


class Related(BaseModel):
    """A node reached from a workflow's node along one edge."""

    model_config = ConfigDict(extra="forbid")

    node_id: str
    version: int
    relation: str
    projection_scope: str
    edge_id: str


class Workflow(BaseModel):
    """One workflow: the node, its steps, its authority, its trust and what it connects to."""

    model_config = ConfigDict(extra="forbid")

    node_id: str
    version: int
    template_id: str
    steps: list[str] = Field(default_factory=list)
    owner_role: str | None = None
    decision_authority: str | None = None
    trust_state: str
    supersedes_version: int | None = None
    related: list[Related] = Field(default_factory=list)


class WorkflowResult(_Result):
    """``resolve_workflow``."""

    workflows: list[Workflow] = Field(default_factory=list)


class FlagResult(_Result):
    """``flag_knowledge_gap`` and ``propose_patch``."""

    accepted: bool
    flag_id: str | None = None
    reason: str | None = None


def _template_state(ledger: dict[str, Any], template_id: str) -> str:
    entries = ledger.get("templates", ledger)
    entry = entries.get(template_id) if isinstance(entries, dict) else None
    state = entry.get("state") if isinstance(entry, dict) else None
    return state if isinstance(state, str) and state else "HITL"


def _latest(nodes: Iterable[Node]) -> dict[str, Node]:
    out: dict[str, Node] = {}
    for node in sorted(nodes, key=lambda n: n.version):
        out[node.id] = node
    return out


def _summary(node: Node) -> str:
    return node.context_projection.summary if node.context_projection else ""


class Surface:
    """The tool functions of one instance, bound to the scopes fixed at launch."""

    def __init__(
        self,
        root: Path | str,
        bound_scopes: Collection[str],
        clock: Clock | None = None,
        store: HypergraphStore | None = None,
    ) -> None:
        """Bind the instance root, the launch scopes and (for tests) a clock and store.

        Raises:
            ValueError: when ``bound_scopes`` is empty or not given. There is no default.
        """
        if isinstance(bound_scopes, str) or not bound_scopes:
            raise ValueError("bound_scopes is required: give at least one scope")
        self.root = Path(root)
        self.bound_scopes = frozenset(bound_scopes)
        self.clock = clock or SystemClock()
        self.store = store or GitMarkdownStore(self.root, self.clock)
        self._seq = 0

    # -- scopes and reads ------------------------------------------------------------------

    def effective_scopes(self, caller_scopes: Collection[str] | None = None) -> frozenset[str]:
        """Return ``bound ∩ caller``; with no caller scopes, the bound scopes."""
        if caller_scopes is None:
            return self.bound_scopes
        return self.bound_scopes & frozenset(caller_scopes)

    def _read(
        self, caller_scopes: Collection[str] | None, as_of: datetime | None = None
    ) -> tuple[SnapshotView, frozenset[str]]:
        """Read the snapshot once. An empty intersection reads under no scope at all."""
        effective = self.effective_scopes(caller_scopes)
        view = self.store.read(effective, as_of)
        if not effective:
            view = SnapshotView(view.revision, view.etag, effective, view.as_of)
        return view, effective

    def _registry(self) -> TemplateRegistry:
        return TemplateRegistry.load(self.root / "canon")

    # -- tools -----------------------------------------------------------------------------

    def session_manifest(self, caller_scopes: Collection[str] | None = None) -> SessionManifest:
        """Return the Canon summary (constitution version, enums, invariants) and the ETag."""
        view, effective = self._read(caller_scopes)
        if not effective:
            return SessionManifest(revision=view.revision, etag=view.etag)
        constitution = self._registry().constitution
        return SessionManifest(
            revision=view.revision,
            etag=view.etag,
            constitution_version=constitution.version,
            closed_enums=constitution.closed_enums.model_dump(),
            invariants=list(constitution.global_invariants),
        )

    def assemble_context_packet(
        self,
        intent: str,
        domain: str | None = None,
        token_budget: int = 2048,
        as_of: datetime | None = None,
        caller_scopes: Collection[str] | None = None,
    ) -> PacketResult:
        """Assemble a cited, budgeted context packet for ``intent``."""
        view, effective = self._read(caller_scopes, as_of)
        if not effective:
            return PacketResult(revision=view.revision, etag=view.etag)
        compiler = ContextCompiler(
            self._registry().constitution,
            load_packet_config(self.root / "config" / "packet.yaml"),
        )
        packet = compiler.compile(view, intent, domain, token_budget, effective, view.as_of)
        if isinstance(packet, PacketError):
            return PacketResult(revision=view.revision, etag=view.etag, error=packet)
        return PacketResult(revision=view.revision, etag=view.etag, packet=packet)

    def browse_semantics(
        self,
        query: str,
        dimension: str | None = None,
        tag: str | None = None,
        caller_scopes: Collection[str] | None = None,
    ) -> BrowseResult:
        """Rank the visible nodes against ``query``.

        ``dimension`` keeps nodes that have that dimension. ``tag`` keeps nodes whose family or
        one of whose canonical terms equals it (case-insensitive).
        """
        view, effective = self._read(caller_scopes)
        nodes = list(_latest(view.nodes).values()) if effective else []
        if dimension is not None:
            nodes = [n for n in nodes if dimension in n.dimensions]
        if tag is not None:
            wanted = tag.casefold()
            nodes = [n for n in nodes if wanted in self._tags(n)]
        items: list[BrowseItem] = []
        if nodes:
            by_ref = {f"{n.id}@v{n.version}": n for n in nodes}
            for ref, _score in HybridNodeIndex(nodes).search(query, BROWSE_LIMIT):
                items.append(self._brief(by_ref[ref], view.trust_ledger))
        return BrowseResult(revision=view.revision, etag=view.etag, items=items)

    def resolve_semantics(
        self, node_ids: Collection[str], caller_scopes: Collection[str] | None = None
    ) -> ResolveResult:
        """Return the visible nodes among ``node_ids`` in full. Hidden ones are simply absent."""
        view, effective = self._read(caller_scopes)
        latest = _latest(view.nodes) if effective else {}
        out = [self._detail(latest[i], view.trust_ledger) for i in node_ids if i in latest]
        return ResolveResult(revision=view.revision, etag=view.etag, nodes=out)

    def resolve_workflow(
        self, node_id_or_trigger: str, caller_scopes: Collection[str] | None = None
    ) -> WorkflowResult:
        """Return the workflow of a node, or of every node whose triggers contain the trigger.

        ``related`` follows ``inter``, ``intra_kinetic`` and ``self_cross`` edges transitively
        over the edges the caller can see; ``supersedes_version`` is the node's own link to the
        version it replaced.
        """
        view, effective = self._read(caller_scopes)
        latest = _latest(view.nodes) if effective else {}
        if node_id_or_trigger in latest:
            starts = [latest[node_id_or_trigger]]
        else:
            starts = [
                n
                for n in latest.values()
                if n.kinetic_projection and node_id_or_trigger in n.kinetic_projection.triggers
            ]
        flows = [self._workflow(n, latest, view) for n in sorted(starts, key=lambda n: n.id)]
        return WorkflowResult(revision=view.revision, etag=view.etag, workflows=flows)

    def flag_knowledge_gap(
        self,
        intent: str,
        node_refs: Collection[str] = (),
        detail: str = "",
        caller_scopes: Collection[str] | None = None,
    ) -> FlagResult:
        """Append a ``gap`` flag recording the effective scopes and the revision read."""
        return self._flag("gap", intent, list(node_refs), detail, caller_scopes)

    def propose_patch(
        self, node_ref: str, detail: str, caller_scopes: Collection[str] | None = None
    ) -> FlagResult:
        """Append a ``patch`` flag against ``node_ref``."""
        return self._flag("patch", f"patch {node_ref}", [node_ref], detail, caller_scopes)

    # -- helpers ---------------------------------------------------------------------------

    @staticmethod
    def _tags(node: Node) -> set[str]:
        terms = node.context_projection.canonical_terms if node.context_projection else []
        return {node.node_family.casefold(), *(t.casefold() for t in terms)}

    @staticmethod
    def _brief(node: Node, ledger: dict[str, Any]) -> BrowseItem:
        return BrowseItem(
            node_id=node.id,
            version=node.version,
            title=node.title,
            template_id=node.template_id,
            node_family=node.node_family,
            dimensions=list(node.dimensions),
            summary=_summary(node),
            trust_state=_template_state(ledger, node.template_id),
        )

    def _detail(self, node: Node, ledger: dict[str, Any]) -> NodeDetail:
        ctx, kin = node.context_projection, node.kinetic_projection
        return NodeDetail(
            **self._brief(node, ledger).model_dump(),
            canonical_terms=list(ctx.canonical_terms) if ctx else [],
            owner_role=kin.owner_role if kin else None,
            decision_authority=kin.decision_authority if kin else None,
            triggers=list(kin.triggers) if kin else [],
            sources=sorted({p.source_id for p in node.provenance}),
        )

    def _workflow(self, node: Node, latest: dict[str, Node], view: SnapshotView) -> Workflow:
        kin = node.kinetic_projection
        return Workflow(
            node_id=node.id,
            version=node.version,
            template_id=node.template_id,
            steps=_steps(node.sections.get("Kinetic Projection", "")) if kin else [],
            owner_role=kin.owner_role if kin else None,
            decision_authority=kin.decision_authority if kin else None,
            trust_state=_template_state(view.trust_ledger, node.template_id),
            supersedes_version=node.supersedes_version,
            related=self._related(node.id, latest, view),
        )

    @staticmethod
    def _related(start: str, latest: dict[str, Node], view: SnapshotView) -> list[Related]:
        def ends(edge: dict[str, Any]) -> list[tuple[str, int | None]]:
            out: list[tuple[str, int | None]] = []
            for ep in edge["endpoints"]:
                if "node_ref" in ep:
                    nid, ver = parse_version_ref(ep["node_ref"])
                    out.append((nid, ver))
                else:
                    out.append((ep["node_id"], None))
            return out

        edges = [e for e in view.edges if e.get("projection_scope") in _RELATED_SCOPES]
        seen, queue, found = {start}, deque([start]), []
        while queue:
            here = queue.popleft()
            for edge in sorted(edges, key=lambda e: e["id"]):
                members = ends(edge)
                if here not in {m[0] for m in members}:
                    continue
                for nid, _ver in members:
                    if nid in seen or nid not in latest:
                        continue
                    seen.add(nid)
                    queue.append(nid)
                    found.append(
                        Related(
                            node_id=nid,
                            version=latest[nid].version,
                            relation=edge["relation"],
                            projection_scope=edge["projection_scope"],
                            edge_id=edge["id"],
                        )
                    )
        return found

    def _flag(
        self,
        kind: Literal["gap", "patch"],
        intent: str,
        node_refs: list[str],
        detail: str,
        caller_scopes: Collection[str] | None,
    ) -> FlagResult:
        view, effective = self._read(caller_scopes)
        base = {"revision": view.revision, "etag": view.etag}
        if not effective:
            return FlagResult(accepted=False, reason="no_effective_scope", **base)
        ts = self.clock.now()
        self._seq += 1
        seed = "\x00".join(
            [ts.isoformat(), str(os.getpid()), str(self._seq), kind, intent, uuid.uuid4().hex]
        )
        flag_id = "flag:" + hashlib.sha256(seed.encode()).hexdigest()[:16]
        try:
            flag = GapFlag(
                flag_id=flag_id,
                ts=ts,
                kind=kind,
                effective_scopes=sorted(effective),
                intent=intent,
                node_refs=node_refs,
                detail=detail,
                graph_revision=str(view.revision),
            )
            append_flag(self.root, flag, clock=self.clock)
        except RateLimited:
            return FlagResult(accepted=False, reason="rate_limited", **base)
        except PurgeInProgress:  # no purge id is shown to an agent
            return FlagResult(accepted=False, reason="purge_in_progress", **base)
        except (ValidationError, ValueError):
            return FlagResult(accepted=False, reason="invalid_or_too_large", **base)
        return FlagResult(accepted=True, flag_id=flag_id, **base)


__all__ = ["SCHEMA_VERSION", "Surface"]
