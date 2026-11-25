"""The curator: triage → synthesize → judge → stage one bundle (R2, R3, R5(d), R13, R14, D-4).

Authority routing lives in ``route_contradiction``. A higher-authority contradiction supersedes,
an equal one escalates (D-4, nothing written) and a lower one is rejected with a flag. The
curator never promotes: approval is ``hakf.curate.approve``.
"""

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from hakf.connectors.base import purged_chunk_filter
from hakf.core.canon import CanonGuard, UnknownSourceType
from hakf.core.clock import Clock, SystemClock
from hakf.core.ids import version_ref
from hakf.core.models import GapFlag, Node, Provenance, SourceEnvelope
from hakf.core.nodefile import load_node
from hakf.core.templates import TemplateRegistry
from hakf.curate.claims import Claim
from hakf.curate.diff_builder import DiffEntry, build_manifest, render_diff, write_diff
from hakf.curate.discard import curate_lock
from hakf.curate.nli import NLIScorer
from hakf.curate.retrieval import HybridNodeIndex, tokenize
from hakf.curate.synth import (
    ClaimRoute,
    NodeSynthesizer,
    ScopeConflict,
    SynthesisIncomplete,
    TemplateFillSynthesizer,
    derive_scopes,
    narrow_scopes,
)
from hakf.curate.triage import Route, RouteLabel, StageBTriageEngine, TriageConfig
from hakf.errors import HakfError
from hakf.gates.judge import EnsembleResult, JudgeContext, JudgeEnsemble
from hakf.gates.trust import TrustLedger, ledger_from_dict
from hakf.queue.flags import append_flag, flags_path, read_flag_ids
from hakf.queue.purge_pending import assert_no_purge_pending
from hakf.store.base import HypergraphStore, SnapshotRef

__all__ = [
    "BundleReport",
    "ContradictionDecision",
    "Curator",
    "PurgedContent",
    "UnknownFlag",
    "derive_scopes",
    "narrow_scopes",
    "route_contradiction",
]

DEFAULT_TEMPLATE = "tpl:domain_concept:v1"
CURATOR_ACTOR = "curator"
NEW = "<new>"
Action = Literal["supersede", "escalate", "skip"]


class PurgedContent(HakfError):
    """Raised when a work item's chunk was purged after Stage A enqueued it (R316)."""


class UnknownFlag(HakfError):
    """Raised when ``resolves_flags`` names a flag that is not in the flag log."""


@dataclass(frozen=True)
class ContradictionDecision:
    """The R14 / D-4 outcome of one contradiction."""

    action: Action
    new_authority: int
    prior_authority: int
    grounding: Provenance | None = None


def route_contradiction(
    matched: Node,
    claim: Claim | str,
    source_type: str,
    authority: Callable[[str], int],
) -> ContradictionDecision:
    """Compare the incoming source's authority with the provenance grounding the claim (R14).

    The prior authority is that of the provenance entry of ``matched`` whose ``quote_snippet``
    shares the most tokens with ``claim``; ties go to the first. A node with no provenance has
    authority 0.

    Args:
        matched: The node version the claim contradicts.
        claim: The incoming claim (or its text).
        source_type: The incoming source's type (from connector config, never file content).
        authority: ``source_type -> int`` (``CanonGuard.authority``).

    Returns:
        ``supersede`` when new > prior, ``escalate`` when equal (D-4), else ``skip``.
    """
    text = claim.text if isinstance(claim, Claim) else claim
    words = set(tokenize(text))
    grounding: Provenance | None = None
    best = -1
    for prov in matched.provenance:
        score = len(words & set(tokenize(prov.quote_snippet)))
        if score > best:  # strict: ties keep the first
            grounding, best = prov, score
    new = authority(source_type)
    prior = authority(grounding.source_type) if grounding is not None else 0
    action: Action = "supersede" if new > prior else "escalate" if new == prior else "skip"
    return ContradictionDecision(action, new, prior, grounding)


@dataclass
class BundleReport:
    """What one ``Curator.run`` did."""

    bundle_id: str | None = None
    base_revision: int | None = None
    route: str = "human"
    nodes: list[str] = field(default_factory=list)
    routes: list[dict[str, Any]] = field(default_factory=list)
    verdicts: dict[str, dict[str, Any]] = field(default_factory=dict)
    escalations: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    flags_written: list[str] = field(default_factory=list)


def _sha(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode("utf-8")).hexdigest()[:16]


class Curator:
    """Wires Stage B triage, synthesis, the judge ensemble, trust and the store into one loop."""

    def __init__(
        self,
        root: Path | str,
        store: HypergraphStore,
        scorer: NLIScorer,
        ensemble: JudgeEnsemble,
        *,
        synthesizer: NodeSynthesizer | None = None,
        triage_config: TriageConfig | None = None,
        clock: Clock | None = None,
        default_template: str = DEFAULT_TEMPLATE,
        actor: str = CURATOR_ACTOR,
    ) -> None:
        """Bind the instance, the store and the injected scorer, judges and synthesizer."""
        self.root = Path(root)
        self.store, self.scorer, self.ensemble = store, scorer, ensemble
        self.clock = clock or SystemClock()
        self.registry = TemplateRegistry.load(self.root / "canon")
        self.synthesizer = synthesizer or TemplateFillSynthesizer(self.registry)
        self.cfg = triage_config or TriageConfig()
        self.default_template = default_template
        self.actor = actor
        self.guard = CanonGuard(self.root)

    # -- inputs ---------------------------------------------------------------------------

    @staticmethod
    def _snapshot_nodes(ref: SnapshotRef) -> list[Node]:
        return [load_node(p) for p in sorted((ref.path / "nodes").glob("*.md"))]

    def _flag_scopes(self, flag_ids: Iterable[str]) -> list[list[str]]:
        wanted = set(flag_ids)
        if not wanted:
            return []
        path = flags_path(self.root)
        found: dict[str, list[str]] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    if rec["flag_id"] in wanted:
                        found[rec["flag_id"]] = list(rec.get("effective_scopes") or [])
        unknown = sorted(wanted - set(found))
        if unknown:
            raise UnknownFlag(f"resolves_flags names unknown flags: {unknown}")
        return [found[f] for f in sorted(found)]

    def _envelope(self, payload: Mapping[str, Any]) -> SourceEnvelope:
        return SourceEnvelope(
            source_id=payload["source_id"],
            source_type=payload["source_type"],
            acl_scopes=list(payload.get("acl_scopes") or ["instance"]),
            path=str(payload.get("path", payload["source_id"])),
            text=payload["text"],
            sha256=payload.get("source_sha256") or payload["chunk_hash"],
            fetched_at=self.clock.now(),
        )

    # -- the loop -------------------------------------------------------------------------

    def run(self, work_items: Sequence[Any], resolves_flags: Sequence[str] = ()) -> BundleReport:
        """Triage, synthesize and judge every work item, then stage one bundle.

        Args:
            work_items: Stage A work items (anything with a ``payload`` mapping) or the payloads.
            resolves_flags: Flag ids the bundle resolves on approval (R1).

        Returns:
            The report. ``bundle_id`` is ``None`` when there was nothing to stage.

        Raises:
            UnknownFlag: for a flag id that is not in the flag log.
            PurgeInProgress: while a purge journal exists (checked under the curate lock).
            PurgedContent: when a work item's chunk is in the purge denylist.
        """
        ref = self.store.current()
        snapshot = self._snapshot_nodes(ref)
        existing_ids = {n.id for n in snapshot}
        latest: dict[str, Node] = {}
        for n in sorted(snapshot, key=lambda n: n.version):
            latest[n.id] = n
        current = [n for n in latest.values() if n.valid_to is None]
        ledger = ledger_from_dict(
            json.loads((ref.path / "trust_ledger.json").read_text(encoding="utf-8"))
        )
        limits = self._flag_scopes(resolves_flags)
        engine = StageBTriageEngine(HybridNodeIndex(current), self.scorer, self.cfg)
        report = BundleReport(base_revision=ref.revision)
        entries: list[DiffEntry] = []
        patches: list[dict[str, str]] = []
        staged_nodes: list[Node] = []
        results: dict[str, EnsembleResult] = {}
        staged_refs: set[str] = set()
        ctx = _RunState(report, ref, ledger, limits, existing_ids)

        for item in work_items:
            payload = item.payload if hasattr(item, "payload") else dict(item)
            if payload.get("chunk_hash"):
                ctx.chunk_hashes.append(str(payload["chunk_hash"]))
            source = self._envelope(payload)
            groups: dict[str, list[ClaimRoute]] = {}
            for claim, route in engine.triage(payload["text"]):
                self._classify(ctx, engine, claim, route, source, payload, groups)
            for key in sorted(groups, key=lambda k: (k == NEW, k)):
                matched = engine.index.nodes.get(key) if key != NEW else None
                self._build(
                    ctx,
                    groups[key],
                    matched,
                    source,
                    payload,
                    staged_refs,
                    (entries, patches, staged_nodes, results),
                )

        self._stage(ctx, entries, patches, staged_nodes, results, resolves_flags)
        return report

    # -- routing --------------------------------------------------------------------------

    def _classify(
        self,
        ctx: "_RunState",
        engine: StageBTriageEngine,
        claim: Claim,
        route: Route,
        source: SourceEnvelope,
        payload: Mapping[str, Any],
        groups: dict[str, list[ClaimRoute]],
    ) -> None:
        rec = {"claim": claim.text, "label": route.label.value, "matched_ref": route.matched_ref}
        report = ctx.report
        if route.label == RouteLabel.SKIP:
            report.routes.append({**rec, "outcome": "skip"})
            return
        if route.label == RouteLabel.NOVEL_EXTENSION:
            key = route.matched_ref if route.matched_ref in engine.index.nodes else NEW
            groups.setdefault(key, []).append((claim, route))
            report.routes.append({**rec, "outcome": "extend" if key != NEW else "new"})
            return
        matched = engine.index.nodes[route.matched_ref]  # type: ignore[index]
        try:
            decision = route_contradiction(matched, claim, source.source_type, self.guard.authority)
        except UnknownSourceType as exc:
            ctx.escalate(matched.template_id, route.matched_ref, "unknown_source_type", str(exc))
            report.routes.append({**rec, "outcome": "escalate"})
            return
        if decision.action != "skip":  # a lower-authority contradiction writes nothing (R14)
            ctx.event("contradiction", matched.template_id, route.matched_ref, decision.action)
        report.routes.append(
            {
                **rec,
                "outcome": decision.action,
                "new_authority": decision.new_authority,
                "prior_authority": decision.prior_authority,
            }
        )
        if decision.action == "supersede":
            groups.setdefault(route.matched_ref, []).append((claim, route))  # type: ignore[arg-type]
        elif decision.action == "escalate":
            ctx.escalate(
                matched.template_id,
                route.matched_ref,
                "equal_authority",
                f"authority {decision.new_authority} == {decision.prior_authority}",
                event=False,
            )
        else:
            self._reject_flag(ctx, matched, claim, source, payload)

    def _reject_flag(
        self,
        ctx: "_RunState",
        matched: Node,
        claim: Claim,
        source: SourceEnvelope,
        payload: Mapping[str, Any],
    ) -> None:
        flag_id = "flag:contradiction-rejected:" + _sha(
            str(payload.get("chunk_hash", source.source_id)), matched.id, claim.text
        )
        if flag_id in read_flag_ids(self.root):
            return
        append_flag(
            self.root,
            GapFlag(
                flag_id=flag_id,
                ts=self.clock.now(),
                kind="contradiction_rejected",
                effective_scopes=list(source.acl_scopes),
                intent="review a lower-authority claim that contradicts a node",
                node_refs=[matched.id],
                detail=f"{source.source_type} source {source.source_id} contradicts "
                f"{version_ref(matched.id, matched.version)}: {claim.text}",
                graph_revision=str(ctx.ref.revision),
            ),
        )
        ctx.report.flags_written.append(flag_id)

    # -- synthesis and judging ------------------------------------------------------------

    def _build(
        self,
        ctx: "_RunState",
        pairs: list[ClaimRoute],
        matched: Node | None,
        source: SourceEnvelope,
        payload: Mapping[str, Any],
        staged_refs: set[str],
        sinks: tuple[list[DiffEntry], list[dict[str, str]], list[Node], dict[str, EnsembleResult]],
    ) -> None:
        entries, patches, staged_nodes, results = sinks
        target = version_ref(matched.id, matched.version) if matched else NEW
        tid = matched.template_id if matched else self.default_template
        template = self.registry.templates.get(tid)
        if template is None:
            ctx.escalate(tid, target, "template_unknown", f"{tid!r} is not registered")
            return
        try:
            node = self.synthesizer.synthesize(
                pairs, matched, template, source, payload, self.clock
            )
            for limit in ctx.limits:  # R5(d): never wider than a resolved flag's scopes
                scopes = narrow_scopes(node.acl_scopes, limit)
                if scopes is None:
                    raise ScopeConflict(f"scopes {node.acl_scopes} do not meet flag scopes {limit}")
                node = node.model_copy(update={"acl_scopes": scopes})
        except ScopeConflict as exc:
            ctx.escalate(tid, target, "scope_conflict", str(exc), trigger="escalate")
            return
        except SynthesisIncomplete as exc:
            ctx.escalate(tid, target, "synthesis_incomplete", str(exc), trigger="escalate")
            return
        ref = version_ref(node.id, node.version)
        if ref in staged_refs or (matched is None and node.id in ctx.existing_ids):
            ctx.escalate(tid, ref, "duplicate_target", f"{ref} is already staged or exists")
            return
        if matched is not None and node.valid_from < matched.valid_from:
            # R43: a clock that moved backwards is a fault: never clamped, not a demotion trigger.
            ctx.escalate(
                tid,
                ref,
                "validity_regression",
                f"valid_from {node.valid_from.isoformat()} precedes parent "
                f"{matched.valid_from.isoformat()}",
                event=False,
            )
            return
        state = ctx.ledger.templates.get(tid)  # R13: the template state at staging time
        node = node.model_copy(update={"trust_state": state.state if state else "HITL"})
        judge_ctx = JudgeContext(
            canon=self.registry,
            triage_routes=[r for _, r in pairs],
            sources={source.source_id: source},
        )
        result = self.ensemble.run(node, matched, judge_ctx)
        info = {
            "template_id": tid,
            "verdict": result.verdict,
            "unanimous": result.unanimous,
            "tier": node.tier,
            "cost_usd": result.cost_usd,
        }
        ctx.report.verdicts[ref] = info
        if result.verdict != "CONFIDENT_ACCEPT":
            trigger = "reject" if result.verdict == "REJECT" else "escalate"
            reason = "judge_reject" if result.verdict == "REJECT" else "judge_escalate"
            ctx.escalate(tid, ref, reason, f"ensemble verdict {result.verdict}", trigger=trigger)
            return
        staged_refs.add(ref)
        staged_nodes.append(node)
        results[ref] = result
        entries.append(DiffEntry(node, matched, result.verdict))
        if matched is not None:  # R43: every new version retires its parent, with no overlap
            patches.append({"ref": target, "valid_to": node.valid_from.isoformat()})

    def _stage(
        self,
        ctx: "_RunState",
        entries: list[DiffEntry],
        patches: list[dict[str, str]],
        nodes: list[Node],
        results: dict[str, EnsembleResult],
        resolves_flags: Sequence[str],
    ) -> None:
        report = ctx.report
        report.nodes = [version_ref(n.id, n.version) for n in nodes]
        if not nodes and not report.events and not report.escalations:
            return
        eligible = bool(nodes) and not report.escalations and not report.events
        eligible = eligible and all(
            (ctx.ledger.templates.get(v["template_id"]) or _HITL).state == "HOTL"
            and v["unanimous"]
            and v["tier"] != 0
            for k, v in report.verdicts.items()
            if k in report.nodes
        )
        report.route = "hotl_auto" if eligible else "human"
        manifest = build_manifest(
            base_revision=ctx.ref.revision,
            actor=self.actor,
            resolves_flags=resolves_flags,
            verdicts={
                "nodes": {k: v for k, v in report.verdicts.items() if k in report.nodes},
                "escalations": report.escalations,
                "events": report.events,
            },
            route=report.route,
        )
        with curate_lock(self.root):  # the journal and the denylist are checked under it (R302)
            assert_no_purge_pending(self.root)
            is_purged = purged_chunk_filter(self.root)
            if any(is_purged(h) for h in ctx.chunk_hashes):
                raise PurgedContent("a chunk of this run was purged after it was enqueued")
            report.bundle_id = self.store.stage_bundle(manifest, nodes, [], patches)
            write_diff(
                self.root,
                report.bundle_id,
                render_diff(report.bundle_id, entries, report.escalations),
            )


class _Hitl:
    state = "HITL"


_HITL = _Hitl()


class _RunState:
    """Mutable state shared by one ``Curator.run``."""

    def __init__(
        self,
        report: BundleReport,
        ref: SnapshotRef,
        ledger: TrustLedger,
        limits: list[list[str]],
        existing_ids: set[str],
    ) -> None:
        self.report, self.ref, self.ledger = report, ref, ledger
        self.limits, self.existing_ids = limits, existing_ids
        self.chunk_hashes: list[str] = []

    def event(self, trigger: str, template_id: str, ref: str | None, reason: str) -> None:
        """Record an R4 demotion trigger for approval to apply."""
        self.report.events.append(
            {"trigger": trigger, "template_id": template_id, "ref": ref, "reason": reason}
        )

    def escalate(
        self,
        template_id: str,
        ref: str | None,
        reason: str,
        detail: str,
        *,
        trigger: str = "escalate",
        event: bool = True,
    ) -> None:
        """Record a pending escalation, and (by default) its R4 demotion trigger."""
        self.report.escalations.append(
            {"template_id": template_id, "ref": ref, "reason": reason, "detail": detail}
        )
        if event:
            self.event(trigger, template_id, ref, reason)
