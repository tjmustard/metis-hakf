"""Promotion policy (R3, R12): human approve, curator auto_promote and record_human_edit.

``HypergraphStore.promote`` publishes whatever it is given; who may call it is decided here.
Every ledger change rides in the ``ledger_update`` of that one promote, so the trust ledger and
the published revision change together. Flag resolutions are appended only after the promote
succeeds: a crash in between leaves flags open (fail safe), never resolved without a revision.
"""

import fcntl
import hashlib
import json
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hakf.core.canon import Confirmer, require_human, verify_drift
from hakf.core.clock import Clock, SystemClock
from hakf.core.ids import node_file_name, parse_version_ref
from hakf.core.models import FlagResolution, Node
from hakf.core.nodefile import load_node
from hakf.core.paths import resolve_inside
from hakf.core.templates import TemplateRegistry
from hakf.curate.diff_builder import build_manifest
from hakf.curate.discard import curate_lock, is_discarded
from hakf.errors import HakfError
from hakf.gates import trust
from hakf.queue.flags import flags_path
from hakf.queue.resolutions import append_resolution, blocks, read_resolved_ids
from hakf.queue.resolutions import unresolved_flags as count_unresolved
from hakf.store.base import BundleNotFound, HypergraphStore, RevisionConflict
from hakf.store.git_markdown import GitMarkdownStore

CURATOR = "curator"
SEED_ACTOR = "bootstrap"  # the actor ``bootstrap`` stages the Day-0 seed bundle under
NOTIFICATIONS_RELPATH = Path("queue") / "notifications.jsonl"


class NeedsHuman(HakfError):
    """Raised by ``auto_promote`` when a bundle may only be promoted by a human."""


class ApprovalRefused(HakfError):
    """Raised by ``approve`` for a bundle with an escalated or rejected node."""


class EmptySeed(ApprovalRefused):
    """Raised by ``approve`` for a Day-0 seed bundle that stages no nodes (US-215)."""


@dataclass(frozen=True)
class _Stored:
    """The two ``EnsembleResult`` fields ``record_bundle`` reads, restored from ``bundle.json``."""

    verdict: str
    unanimous: bool


@dataclass(frozen=True)
class HumanEditResult:
    """The outcome of ``record_human_edit``."""

    revision: int
    demoted: bool


@dataclass(frozen=True)
class _Bundle:
    manifest: dict[str, Any]
    nodes: dict[str, Node]  # version ref -> the staged node, read from its file

    @property
    def verdicts(self) -> Mapping[str, Mapping[str, Any]]:
        return self.manifest.get("verdicts", {}).get("nodes", {})

    @property
    def escalations(self) -> list[dict[str, Any]]:
        return list(self.manifest.get("verdicts", {}).get("escalations", []))

    @property
    def events(self) -> list[dict[str, Any]]:
        return list(self.manifest.get("verdicts", {}).get("events", []))


def _open_store(
    root: Path | str, clock: Clock | None, store: HypergraphStore | None
) -> HypergraphStore:
    return store or GitMarkdownStore(root, clock)


def _load(root: Path | str, store: HypergraphStore, bundle_id: str) -> _Bundle:
    if bundle_id not in store.list_bundles():
        raise BundleNotFound(bundle_id)
    base = resolve_inside(Path(root) / "graph" / ".staging", bundle_id)
    manifest = json.loads((base / "bundle.json").read_text(encoding="utf-8"))
    nodes: dict[str, Node] = {}
    for ref in manifest.get("nodes", []):
        node_id, version = parse_version_ref(ref)
        nodes[ref] = load_node(base / "nodes" / node_file_name(node_id, version))
    return _Bundle(manifest, nodes)


_REBASE_ATTEMPTS = 3


def _rebase(root: Path | str, bundle_id: str, revision: int) -> None:
    """Point a staged bundle's ``base_revision`` at ``revision`` (atomic replace)."""
    path = resolve_inside(Path(root) / "graph" / ".staging", bundle_id) / "bundle.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if str(data.get("base_revision")) == str(revision):
        return
    data["base_revision"] = str(revision)
    tmp = path.with_name("bundle.json.tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


_CARRIED = "carried_to"


def _carried_to(root: Path | str, bundle_id: str) -> str | None:
    marker = resolve_inside(Path(root) / "graph" / ".staging", bundle_id) / _CARRIED
    return marker.read_text(encoding="utf-8").strip() if marker.is_file() else None


def _carry_key(bundle: _Bundle) -> str:
    """Hash the events and escalations a carried bundle holds, so identical ones are reused."""

    def canonical(item: Mapping[str, Any]) -> str:
        return json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    items = sorted(bundle.events + bundle.escalations, key=canonical)
    blob = json.dumps(items, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _reusable_carried(root: Path | str, store: HypergraphStore, key: str) -> str | None:
    """Return a staged, not-discarded carried-forward bundle with this ``carry_key``."""
    for other_id in store.list_bundles():
        manifest = _load(root, store, other_id).manifest
        if (
            manifest.get("route") == "carried_forward"
            and manifest.get("verdicts", {}).get("carry_key") == key
            and not is_discarded(root, other_id)
        ):
            return other_id
    return None


def _carry_forward(
    root: Path | str, store: HypergraphStore, bundle_id: str, bundle: _Bundle, actor: str
) -> str | None:
    """Move a stale node-bearing bundle's escalations and R4 demotions to a node-free bundle.

    The stale nodes stay refused (US-013); the events do not depend on the snapshot, so they are
    re-staged on the current base and the stale bundle is marked so it stops blocking HOTL.
    Idempotent: a second call reuses the bundle it carried to, and returns None once that one has
    been promoted (the demotions are already counted). A second stale bundle holding the same
    events and escalations reuses the carried bundle too (F2). The caller holds ``curate_lock``.
    """
    if not (bundle.events or bundle.escalations):
        return None
    prior = _carried_to(root, bundle_id)
    if prior is not None:
        return prior if prior in store.list_bundles() and not is_discarded(root, prior) else None
    key = _carry_key(bundle)
    carried = _reusable_carried(root, store, key)
    if carried is None:
        manifest = build_manifest(
            base_revision=store.current().revision,
            actor=actor,
            resolves_flags=[],
            verdicts={
                "nodes": {},
                "escalations": bundle.escalations,
                "events": bundle.events,
                "carry_key": key,  # BundleManifest forbids extra fields, so it rides in verdicts
            },
            route="carried_forward",
        )
        carried = store.stage_bundle(manifest, [], [], [])
    base = resolve_inside(Path(root) / "graph" / ".staging", bundle_id)
    tmp = base / (_CARRIED + ".tmp")
    tmp.write_text(carried, encoding="utf-8")
    os.replace(tmp, base / _CARRIED)
    return carried


def _pending_for(
    store: HypergraphStore, root: Path | str, bundle_id: str, templates: set[str]
) -> str | None:
    """Name a staged bundle, other than ``bundle_id``, with an escalation or demotion for them."""
    for other_id in store.list_bundles():
        if other_id == bundle_id or is_discarded(root, other_id):
            continue
        other = _load(root, store, other_id)
        if _carried_to(root, other_id):  # its events live on in a carried-forward bundle
            continue
        pending = {e.get("template_id") for e in other.escalations + other.events}
        if pending & templates:
            return other_id
    return None


def _is_seed(bundle: _Bundle) -> bool:
    """A Day-0 seed is what ``bootstrap`` stages: actor ``bootstrap``, route ``human``, base 0."""
    m = bundle.manifest
    return (
        m.get("actor") == SEED_ACTOR
        and m.get("route") == "human"
        and str(m.get("base_revision")) == "0"
    )


def _check_accepted(bundle: _Bundle) -> None:
    """Refuse a node with no recorded CONFIDENT_ACCEPT (R3: nothing escalated or rejected)."""
    for ref in bundle.nodes:
        verdict = (bundle.verdicts.get(ref) or {}).get("verdict")
        if verdict != "CONFIDENT_ACCEPT":
            raise ApprovalRefused(f"{ref} has verdict {verdict!r}; only CONFIDENT_ACCEPT promotes")


def _attributed_resolving(
    root: Path | str, tid: str, owners: Mapping[str, str], resolving: set[str]
) -> int:
    """Count open flags this bundle resolves that are attributed to template ``tid``."""
    path = flags_path(root)
    if not path.exists() or not resolving:
        return 0
    done = read_resolved_ids(root)
    n = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line) if line.strip() else {}
        if rec.get("flag_id") in resolving and blocks(rec, done):
            if any(owners.get(r) == tid for r in rec["node_refs"]):
                n += 1
    return n


def _ledger_update(
    root: Path | str,
    bundle_id: str,
    bundle: _Bundle,
    registry: TemplateRegistry,
    clock: Clock,
    owners: Mapping[str, str],
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    resolving = set(bundle.manifest.get("resolves_flags", []))

    def update(data: dict[str, Any]) -> dict[str, Any]:
        ledger = trust.ledger_from_dict(data)
        by_template: dict[str, list[str]] = {}
        for ref, node in bundle.nodes.items():
            by_template.setdefault(node.template_id, []).append(ref)
        results = {
            ref: _Stored(v.get("verdict", ""), bool(v.get("unanimous")))
            for ref, v in bundle.verdicts.items()
        }
        open_flags = {
            tid: count_unresolved(root, tid, owners)
            - _attributed_resolving(root, tid, owners, resolving)
            for tid in by_template
        }
        trust.record_bundle(
            ledger,
            by_template,
            results,
            True,
            bundle_id,
            clock,
            templates=registry.templates,
            unresolved=open_flags,
        )
        for ref, info in bundle.verdicts.items():
            trust.record_cost(ledger, bundle.nodes[ref].template_id, float(info.get("cost_usd", 0)))
        for event in bundle.events:  # R4 demotions for contradiction/escalate/reject routes
            trust.demote(
                ledger,
                event["template_id"],
                event["trigger"],
                templates=registry.templates,
                clock=clock,
                reason=event.get("reason", ""),
                bundle_id=bundle_id,
            )
        return trust.ledger_to_dict(ledger)

    return update


def _promote(
    root: Path | str,
    store: HypergraphStore,
    bundle_id: str,
    bundle: _Bundle,
    actor: str,
    clock: Clock,
) -> int:
    registry = TemplateRegistry.load(Path(root) / "canon")
    owners = {
        n.id: n.template_id
        for n in (load_node(p) for p in sorted((store.current().path / "nodes").glob("*.md")))
    }
    owners.update({n.id: n.template_id for n in bundle.nodes.values()})
    update = _ledger_update(root, bundle_id, bundle, registry, clock, owners)
    revision = store.promote(bundle_id, ledger_update=update)
    done = read_resolved_ids(root)
    for flag_id in bundle.manifest.get("resolves_flags", []):
        if flag_id not in done:
            append_resolution(
                root,
                FlagResolution(
                    flag_id=flag_id,
                    resolution="resolved",
                    bundle_id=bundle_id,
                    actor=actor,
                    ts=clock.now(),
                ),
            )
    return revision


def approve(
    root: Path | str,
    bundle_id: str,
    actor: str,
    confirmer: Confirmer | None,
    *,
    clock: Clock | None = None,
    store: HypergraphStore | None = None,
) -> int:
    """Promote a staged bundle on a human's say-so and return the new revision (R3, R12).

    Raises:
        CanonViolation: for an ``agent:*`` or non-human actor, a missing or declining confirmer.
        CanonDrift: when the Canon differs from its last ratification.
        BundleNotFound: when the bundle is not staged, or has been discarded.
        ApprovalRefused: when any node is not a recorded CONFIDENT_ACCEPT.
        EmptySeed: for a Day-0 seed bundle that stages no nodes (discard it, bootstrap again).
        RevisionConflict: for a node-bearing bundle on a stale base; its events are carried on.
    """
    clock = clock or SystemClock()
    store = _open_store(root, clock, store)
    try:
        bundle: _Bundle | None = _load(root, store, bundle_id)
    except BundleNotFound:
        bundle = None
    if bundle is not None and is_discarded(root, bundle_id):
        bundle = None  # a discarded bundle is, to every reader, not staged
    shown = sorted(bundle.nodes) if bundle else "not staged"
    require_human(actor, confirmer, f"{actor} approves bundle {bundle_id}: {shown}")
    if bundle is None:
        raise BundleNotFound(bundle_id)
    verify_drift(root)
    _check_accepted(bundle)
    with curate_lock(root):  # held through the promote: a discard cannot land in between
        if is_discarded(root, bundle_id):
            raise BundleNotFound(bundle_id)
        return _approve_locked(root, store, bundle_id, bundle, actor, clock)


def _approve_locked(
    root: Path | str,
    store: HypergraphStore,
    bundle_id: str,
    bundle: _Bundle,
    actor: str,
    clock: Clock,
) -> int:
    if bundle.nodes:
        try:
            return _promote(root, store, bundle_id, bundle, actor, clock)
        except RevisionConflict as exc:
            carried = _carry_forward(root, store, bundle_id, bundle, actor)
            if carried is None:
                raise
            raise RevisionConflict(
                f"{exc}; the stale nodes are refused, their escalations and demotions were "
                f"carried to bundle {carried}: approve that bundle"
            ) from exc
    if _is_seed(bundle):
        raise EmptySeed(
            f"bundle {bundle_id} is a Day-0 seed that stages no nodes; approving it would leave "
            f"the graph seeded and empty. Run `hakf discard {bundle_id} --reason ...`, then "
            f"`hakf bootstrap` again"
        )
    # A node-free bundle carries only pending escalations and R4 demotions, which do not depend on
    # the snapshot it was staged against: re-base it, so another promote cannot make them vanish.
    for attempt in range(_REBASE_ATTEMPTS):
        _rebase(root, bundle_id, store.current().revision)
        try:
            return _promote(root, store, bundle_id, bundle, actor, clock)
        except RevisionConflict:
            if attempt == _REBASE_ATTEMPTS - 1:
                raise
    raise AssertionError("unreachable")  # pragma: no cover


def auto_promote(
    root: Path | str,
    bundle_id: str,
    clock: Clock | None = None,
    *,
    store: HypergraphStore | None = None,
) -> int:
    """Promote a bundle as the curator when it is HOTL-eligible, else raise ``NeedsHuman`` (R3).

    Eligible means: at least one node; every node's template is HOTL in the current ledger; every
    node a unanimous CONFIDENT_ACCEPT; no tier-0 (Canon) node; no escalation; and no demotion
    event (a contradiction route against any node needs a human). Appends one
    ``hotl_promoted`` line to ``queue/notifications.jsonl``.

    Raises:
        NeedsHuman: when any condition fails.
        BundleNotFound: when the bundle is not staged, or has been discarded.
        CanonDrift: when the Canon differs from its last ratification.
    """
    clock = clock or SystemClock()
    store = _open_store(root, clock, store)
    bundle = _load(root, store, bundle_id)
    if is_discarded(root, bundle_id):
        raise BundleNotFound(bundle_id)
    verify_drift(root)
    with curate_lock(root):
        if is_discarded(root, bundle_id):
            raise BundleNotFound(bundle_id)
        return _auto_promote_locked(root, store, bundle_id, bundle, clock)


def _auto_promote_locked(
    root: Path | str, store: HypergraphStore, bundle_id: str, bundle: _Bundle, clock: Clock
) -> int:
    if not bundle.nodes:
        raise NeedsHuman("the bundle stages no nodes")
    if bundle.escalations:
        raise NeedsHuman(f"the bundle has {len(bundle.escalations)} pending escalation(s)")
    if bundle.events:
        raise NeedsHuman("the bundle carries a trust-demotion event; a human decides")
    blocker = _pending_for(store, root, bundle_id, {n.template_id for n in bundle.nodes.values()})
    if blocker:
        raise NeedsHuman(f"staged bundle {blocker} has a pending escalation or demotion")
    ledger = trust.ledger_from_dict(
        json.loads((store.current().path / "trust_ledger.json").read_text(encoding="utf-8"))
    )
    for ref, node in bundle.nodes.items():
        info = bundle.verdicts.get(ref) or {}
        entry = ledger.templates.get(node.template_id)
        if entry is None or entry.state != "HOTL":
            raise NeedsHuman(f"{ref}: template {node.template_id} is not HOTL")
        if info.get("verdict") != "CONFIDENT_ACCEPT" or not info.get("unanimous"):
            raise NeedsHuman(f"{ref}: not a unanimous CONFIDENT_ACCEPT")
        if node.tier == 0:
            raise NeedsHuman(f"{ref}: touches the Canon (tier 0)")
    revision = _promote(root, store, bundle_id, bundle, CURATOR, clock)
    _notify(
        root,
        {
            "ts": clock.now().isoformat(),
            "kind": "hotl_promoted",
            "bundle_id": bundle_id,
            "template_id": sorted({n.template_id for n in bundle.nodes.values()})[0],
            "template_ids": sorted({n.template_id for n in bundle.nodes.values()}),
        },
    )
    return revision


def _notify(root: Path | str, record: Mapping[str, Any]) -> None:
    path = Path(root) / NOTIFICATIONS_RELPATH
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, (line + "\n").encode("utf-8"))  # one write per line
        os.fsync(fd)
    finally:
        os.close(fd)


def record_human_edit(
    root: Path | str,
    template_id: str,
    distance: float,
    actor: str,
    confirmer: Confirmer | None,
    *,
    clock: Clock | None = None,
    store: HypergraphStore | None = None,
) -> HumanEditResult:
    """Demote ``template_id`` for a human edit (R4) and fold in its edit distance.

    The ledger lives in the published snapshot, so the change rides a node-free bundle promoted
    through the store. The distance is recorded even when the template's policy does not demote.

    Raises:
        CanonViolation: for an ``agent:*`` or non-human actor, a missing or declining confirmer.
        TrustError: for an unknown template.
    """
    clock = clock or SystemClock()
    store = _open_store(root, clock, store)
    require_human(
        actor, confirmer, f"{actor} records a human edit of {template_id} (distance {distance:.3f})"
    )
    registry = TemplateRegistry.load(Path(root) / "canon")
    if template_id not in registry.templates:
        raise trust.TrustError(f"unknown template {template_id!r}")
    outcome: dict[str, bool] = {}

    def update(data: dict[str, Any]) -> dict[str, Any]:
        ledger = trust.ledger_from_dict(data)
        outcome["demoted"] = trust.demote(
            ledger,
            template_id,
            "human_edit",
            templates=registry.templates,
            clock=clock,
            reason=f"human edit by {actor}",
        )
        trust.record_human_edit(ledger, template_id, distance)
        return trust.ledger_to_dict(ledger)

    manifest = build_manifest(
        base_revision=store.current().revision,
        actor=actor,
        resolves_flags=[],
        verdicts={"nodes": {}, "escalations": [], "events": []},
        route="human_edit",
    )
    bundle_id = store.stage_bundle(manifest, [], [], [])
    revision = store.promote(bundle_id, ledger_update=update)
    return HumanEditResult(revision, outcome["demoted"])
