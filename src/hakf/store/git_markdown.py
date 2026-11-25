"""``GitMarkdownStore``: immutable snapshots behind an atomic pointer swap (R9, mission 5.4).

Layout under ``<root>/graph``::

    .lock                       single-writer flock target
    .staging/<bundle_id>/       bundle.json, nodes/, edges/ (never read by any reader)
    .snapshots/<rev>/           nodes/, edges/, hypergraph.json, trust_ledger.json, manifest.json
    .compiled/revision.json     {revision, snapshot}: the only thing a reader trusts

The store never shells out to ``git``; committing the tree is the operator's choice.
"""

import hashlib
import json
import os
import re
import shutil
import sys
import uuid
from collections.abc import Callable, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from hakf.core.canon import canon_sha256
from hakf.core.clock import Clock, SystemClock
from hakf.core.compiler import HypergraphCompiler, dumps_compiled
from hakf.core.ids import node_file_name, parse_version_ref, slug
from hakf.core.models import BundleManifest, Hyperedge, Node
from hakf.core.nodefile import dump_node, load_node, parse_node
from hakf.core.paths import resolve_inside
from hakf.core.templates import TemplateRegistry
from hakf.queue.purge_pending import assert_no_purge_pending, pending_purges
from hakf.store.base import (
    BundleNotFound,
    FaultHook,
    HypergraphStore,
    IllegalPatch,
    InvalidStoreConfig,
    RevisionConflict,
    SnapshotRef,
    SnapshotView,
    StoreError,
    UnsupportedPlatform,
    VersionExists,
)

try:  # POSIX only; the constructor refuses to run without it.
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

DEFAULT_RETAIN = 3
MIN_RETAIN = 2
_BUNDLE_ID_RE = re.compile(r"^b-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}$")
_PATCH_KEYS = {"ref", "valid_to"}
_READ_ATTEMPTS = 3  # a read re-reads the manifest and starts over at most this often (R304)


class StoreAlreadyInitialised(StoreError):
    """Raised when ``GitMarkdownStore.init`` finds an existing revision pointer."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fsync_file(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _fsync_tree(root: Path) -> None:
    """Fsync every file under ``root`` and then every directory, deepest first."""
    dirs = [root]
    for path in sorted(root.rglob("*")):
        if path.is_dir():
            dirs.append(path)
        else:
            _fsync_file(path)
    for d in reversed(dirs):
        _fsync_dir(d)


def _write_bytes(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _etag(revision: int, canon_sha: str, purge_ids: Sequence[str] = ()) -> str:
    """Return the snapshot's ETag; ``purge_ids`` are folded in only when present (R304)."""
    seed = f"{revision}:{canon_sha}"
    if purge_ids:  # a snapshot a purge rewrote changes ETag; every other one keeps its ETag
        seed += ":purged:" + ",".join(sorted(purge_ids))
    return hashlib.sha256(seed.encode()).hexdigest()[:16]


def _visible(acl_scopes: Sequence[str], effective: frozenset[str]) -> bool:
    return "public" in acl_scopes or bool(set(acl_scopes) & effective)


def _valid_at(node: Node, as_of: datetime) -> bool:
    return node.valid_from <= as_of and (node.valid_to is None or as_of < node.valid_to)


def _patch_valid_to(text: str, valid_to: str) -> str:
    """Replace the one ``valid_to`` frontmatter line, touching nothing else."""
    head, sep, rest = text.partition("\n---\n")
    if not text.startswith("---\n") or not sep:
        raise IllegalPatch("node file has no frontmatter")
    line = yaml.safe_dump({"valid_to": valid_to}, default_flow_style=False, width=10**9).rstrip()
    new_head, n = re.subn(r"(?m)^valid_to:.*$", lambda _m: line, head, count=1)
    if n != 1:
        raise IllegalPatch("node file has no valid_to line")
    return new_head + sep + rest


class GitMarkdownStore(HypergraphStore):
    """A file-backed store whose published state is an immutable snapshot directory."""

    def __init__(
        self,
        root: Path | str,
        clock: Clock | None = None,
        suffix: Callable[[], str] | None = None,
    ) -> None:
        """Open the store of the instance at ``root``.

        Args:
            root: Instance root (holds ``graph/``, ``canon/`` and ``config/``).
            clock: Injected clock; defaults to the system clock.
            suffix: Returns 6 hex characters for bundle ids; defaults to ``uuid4``.

        Raises:
            UnsupportedPlatform: on Windows (no ``flock``, no directory fsync).
            InvalidStoreConfig: when ``retain_snapshots`` is below 2.
        """
        if fcntl is None or sys.platform == "win32":
            raise UnsupportedPlatform("GitMarkdownStore needs POSIX flock and directory fsync")
        self.root = Path(root)
        self.graph = self.root / "graph"
        self.clock = clock or SystemClock()
        self._suffix = suffix or (lambda: uuid.uuid4().hex[:6])
        self.retain = self._load_retain()

    # -- paths and config -------------------------------------------------------------------

    @property
    def _snapshots(self) -> Path:
        return self.graph / ".snapshots"

    @property
    def _staging(self) -> Path:
        return self.graph / ".staging"

    @property
    def _compiled(self) -> Path:
        return self.graph / ".compiled"

    @property
    def _pointer(self) -> Path:
        return self._compiled / "revision.json"

    def _load_retain(self) -> int:
        path = self.root / "config" / "store.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None
        value = (data or {}).get("retain_snapshots", DEFAULT_RETAIN)
        if isinstance(value, bool) or not isinstance(value, int) or value < MIN_RETAIN:
            raise InvalidStoreConfig(f"retain_snapshots must be an int >= {MIN_RETAIN}: {value!r}")
        return value

    def _registry(self) -> TemplateRegistry:
        return TemplateRegistry.load(self.root / "canon")

    # -- init -------------------------------------------------------------------------------

    @classmethod
    def init(
        cls, root: Path | str, clock: Clock | None = None, suffix: Callable[[], str] | None = None
    ) -> "GitMarkdownStore":
        """Create revision 0 (an empty snapshot) and its pointer, and return the store.

        Raises:
            StoreAlreadyInitialised: when a revision pointer already exists.
        """
        store = cls(root, clock, suffix)
        if store._pointer.exists():
            raise StoreAlreadyInitialised(f"{store._pointer} already exists")
        for d in (store._snapshots, store._staging, store._compiled):
            d.mkdir(parents=True, exist_ok=True)
        (store.graph / ".lock").touch()
        with store._locked():
            tmp = store._snapshots / ".tmp-0"
            shutil.rmtree(tmp, ignore_errors=True)
            (tmp / "nodes").mkdir(parents=True)
            (tmp / "edges").mkdir()
            graph = HypergraphCompiler(store._registry()).compile([], [])
            _write_bytes(tmp / "hypergraph.json", dumps_compiled(graph))
            _write_bytes(tmp / "trust_ledger.json", dumps_compiled({}))
            store._write_manifest(tmp, 0, None, [])
            _fsync_tree(tmp)
            tmp.rename(store._snapshots / "0")
            _fsync_dir(store._snapshots)
            store._swap_pointer(0)
        return store

    # -- reads ------------------------------------------------------------------------------

    def _resolve(self) -> tuple[int, Path]:
        """Read the pointer once; every later read in a call uses this snapshot only."""
        pointer = json.loads(self._pointer.read_text(encoding="utf-8"))
        return int(pointer["revision"]), resolve_inside(self.graph, pointer["snapshot"])

    def current(self) -> SnapshotRef:
        """Return the revision, ETag and directory the pointer names."""
        revision, path = self._resolve()
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        return SnapshotRef(
            revision,
            _etag(revision, manifest["canon_sha256"], manifest.get("purge_ids", ())),
            path,
        )

    def read(
        self, effective_scopes: frozenset[str] | set[str], as_of: datetime | None = None
    ) -> SnapshotView:
        """Return the visible, valid nodes and edges of the current snapshot.

        A node version is served iff ``valid_from <= as_of < valid_to`` and its scopes meet
        ``effective_scopes`` (or are public). An edge is served iff it is visible and every
        endpoint resolves to a served node version. Filtering happens before returning.
        """
        scopes = frozenset(effective_scopes)
        when = as_of if as_of is not None else self.clock.now()
        if when.tzinfo is None:
            raise ValueError("as_of must be tz-aware")
        for attempt in range(_READ_ATTEMPTS):
            ref = self.current()
            manifest = ref.path / "manifest.json"
            try:
                before = manifest.read_bytes()
                view = self._read_snapshot(ref, scopes, when)
                if manifest.read_bytes() == before:
                    return view
            except FileNotFoundError:  # a purge swapped this snapshot under us: start over
                if attempt == _READ_ATTEMPTS - 1:
                    raise
        raise StoreError("the snapshot kept changing while it was read (a purge is rewriting it)")

    def _read_snapshot(
        self, ref: SnapshotRef, scopes: frozenset[str], when: datetime
    ) -> SnapshotView:
        nodes = [load_node(p) for p in sorted((ref.path / "nodes").glob("*.md"))]
        served = [n for n in nodes if _visible(n.acl_scopes, scopes) and _valid_at(n, when)]
        served_refs = {f"{n.id}@v{n.version}" for n in served}
        served_ids = {n.id for n in served}
        graph = json.loads((ref.path / "hypergraph.json").read_text(encoding="utf-8"))
        edges = []
        for edge in graph["edges"]:
            if not _visible(edge["acl_scopes"], scopes):
                continue
            ok = all(
                (ep["node_ref"] in served_refs)
                if "node_ref" in ep
                else (ep["node_id"] in served_ids)
                for ep in edge["endpoints"]
            )
            if ok:
                edges.append(edge)
        ledger = json.loads((ref.path / "trust_ledger.json").read_text(encoding="utf-8"))
        return SnapshotView(
            ref.revision, ref.etag, scopes, when, tuple(served), tuple(edges), ledger
        )

    # -- staging ----------------------------------------------------------------------------

    def stage_bundle(
        self,
        manifest: BundleManifest | Mapping[str, Any],
        nodes: Sequence[Node],
        edges: Sequence[Hyperedge],
        patches: Sequence[Mapping[str, Any]],
    ) -> str:
        """Write ``graph/.staging/<bundle_id>/`` and return the id.

        ``manifest`` supplies ``base_revision``, ``actor``, ``route`` and the optional
        ``resolves_flags``/``verdicts``; ``bundle_id``, ``created_at`` and ``nodes`` are set here.
        """
        assert_no_purge_pending(self.root)
        data = (
            manifest.model_dump(mode="json")
            if isinstance(manifest, BundleManifest)
            else dict(manifest)
        )
        now = self.clock.now()
        bundle_id = f"b-{now.strftime('%Y%m%dT%H%M%SZ')}-{self._suffix()}"
        data.update(
            bundle_id=bundle_id,
            created_at=now.isoformat(),
            nodes=[f"{n.id}@v{n.version}" for n in nodes],
        )
        if data.get("base_revision") is not None:
            data["base_revision"] = str(data["base_revision"])
        checked = BundleManifest.model_validate(data)
        self._staging.mkdir(parents=True, exist_ok=True)
        final = resolve_inside(self._staging, bundle_id)
        tmp = resolve_inside(self._staging, f".tmp-{bundle_id}")
        shutil.rmtree(tmp, ignore_errors=True)
        (tmp / "nodes").mkdir(parents=True)
        (tmp / "edges").mkdir()
        for node in nodes:
            _write_bytes(tmp / "nodes" / node_file_name(node.id, node.version), dump_node(node))
        for edge in edges:
            body = yaml.safe_dump(edge.model_dump(mode="json"), sort_keys=True, width=10**9)
            _write_bytes(tmp / "edges" / f"{slug(edge.id)}.yaml", body)
        body = {**checked.model_dump(mode="json"), "patches": [dict(p) for p in patches]}
        _write_bytes(tmp / "bundle.json", dumps_compiled(body))
        _fsync_tree(tmp)
        tmp.rename(final)
        _fsync_dir(self._staging)
        return bundle_id

    def list_bundles(self) -> list[str]:
        """Return staged bundle ids, oldest first (ids sort by timestamp)."""
        if not self._staging.is_dir():
            return []
        return sorted(
            p.name
            for p in self._staging.iterdir()
            if _BUNDLE_ID_RE.fullmatch(p.name) and (p / "bundle.json").is_file()
        )

    def _load_bundle(self, bundle_id: str) -> tuple[Path, BundleManifest, list[dict[str, Any]]]:
        if not _BUNDLE_ID_RE.fullmatch(bundle_id):
            raise BundleNotFound(f"not a bundle id: {bundle_id!r}")
        path = resolve_inside(self._staging, bundle_id)
        if not (path / "bundle.json").is_file():
            raise BundleNotFound(bundle_id)
        data = json.loads((path / "bundle.json").read_text(encoding="utf-8"))
        patches = data.pop("patches", [])
        return path, BundleManifest.model_validate(data), patches

    # -- promote ----------------------------------------------------------------------------

    @contextmanager
    def _locked(self):
        """Hold the single-writer ``flock(LOCK_EX)`` on ``graph/.lock``."""
        self.graph.mkdir(parents=True, exist_ok=True)
        with open(self.graph / ".lock", "a+b") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    def _revisions(self) -> list[int]:
        return sorted(int(p.name) for p in self._snapshots.iterdir() if p.name.isdigit())

    def _cleanup_leftovers(self, current: int) -> None:
        """Drop ``.tmp-*`` dirs and unpublished snapshots above the pointer (crash debris)."""
        for p in self._snapshots.iterdir():
            if p.name.startswith(".tmp-"):
                shutil.rmtree(p, ignore_errors=True)
        for rev in self._revisions():
            if rev > current:
                shutil.rmtree(self._snapshots / str(rev), ignore_errors=True)
        for p in self._staging.glob(".tmp-*"):
            shutil.rmtree(p, ignore_errors=True)
        if not pending_purges(self.root):  # with a journal, the resume finishes (and restores) them
            for p in [
                *self._snapshots.glob(".purge-tmp-*"),
                *self._snapshots.glob(".purge-trash-*"),
            ]:
                shutil.rmtree(p, ignore_errors=True)

    def _write_manifest(
        self, snap: Path, revision: int, base: int | None, bundle_ids: list[str]
    ) -> None:
        files = {
            p.relative_to(snap).as_posix(): _sha256_bytes(p.read_bytes())
            for p in sorted(snap.rglob("*"))
            if p.is_file() and p.name != "manifest.json"
        }
        manifest = {
            "revision": revision,
            "base_revision": base,
            "canon_sha256": canon_sha256(self.root),
            "bundle_ids": bundle_ids,
            "created_at": self.clock.now().isoformat(),
            "files": files,
        }
        _write_bytes(snap / "manifest.json", dumps_compiled(manifest))

    def _swap_pointer(self, revision: int) -> None:
        self._compiled.mkdir(parents=True, exist_ok=True)
        tmp = self._compiled / "revision.json.tmp"
        body = {"revision": revision, "snapshot": f".snapshots/{revision}"}
        tmp.write_text(dumps_compiled(body), encoding="utf-8")
        _fsync_file(tmp)
        os.replace(tmp, self._pointer)
        _fsync_dir(self._compiled)

    def _overlay(self, bundle: Path, snap: Path) -> None:
        for sub in ("nodes", "edges"):
            (snap / sub).mkdir(exist_ok=True)
            for src in sorted((bundle / sub).glob("*")):
                dest = snap / sub / src.name
                if dest.exists():
                    raise VersionExists(f"{sub}/{src.name} already exists in the snapshot")
                shutil.copyfile(src, dest)

    def _apply_patches(self, snap: Path, patches: list[dict[str, Any]]) -> None:
        for patch in patches:
            if set(patch) != _PATCH_KEYS:
                raise IllegalPatch(f"a patch is exactly {sorted(_PATCH_KEYS)}, got {sorted(patch)}")
            try:
                node_id, version = parse_version_ref(patch["ref"])
            except ValueError as exc:
                raise IllegalPatch(str(exc)) from exc
            path = snap / "nodes" / node_file_name(node_id, version)
            if not path.is_file():
                raise IllegalPatch(f"patch target {patch['ref']} does not exist")
            text = path.read_text(encoding="utf-8")
            node = parse_node(text)
            if node.valid_to is not None:
                raise IllegalPatch(f"{patch['ref']} already has valid_to")
            try:
                patched = Node.model_validate({**node.model_dump(), "valid_to": patch["valid_to"]})
            except ValueError as exc:
                raise IllegalPatch(f"{patch['ref']}: {exc}") from exc
            valid_to = patched.model_dump(mode="json")["valid_to"]
            path.write_text(_patch_valid_to(text, valid_to), encoding="utf-8")

    def _compile(self, snap: Path) -> None:
        nodes = [load_node(p) for p in sorted((snap / "nodes").glob("*.md"))]
        edges = [
            Hyperedge.model_validate(yaml.safe_load(p.read_text(encoding="utf-8")))
            for p in sorted((snap / "edges").glob("*.yaml"))
        ]
        graph = HypergraphCompiler(self._registry()).compile(nodes, edges)
        _write_bytes(snap / "hypergraph.json", dumps_compiled(graph))

    def _apply_retention(self, current: int) -> None:
        revs = self._revisions()
        keep = set(revs[-self.retain :]) | {current}
        previous = [r for r in revs if r < current]
        if previous:
            keep.add(previous[-1])
        for rev in revs:
            if rev not in keep:
                shutil.rmtree(self._snapshots / str(rev), ignore_errors=True)

    def promote(
        self,
        bundle_id: str,
        *,
        ledger_update: Callable[[dict[str, Any]], dict[str, Any]] | None,
        fault: FaultHook | None = None,
    ) -> int:
        """Publish ``bundle_id`` as the next revision, under the single-writer lock.

        Who may call this is not decided here (slice 10 owns the policy).

        Args:
            bundle_id: A staged bundle.
            ledger_update: Applied to a copy of the snapshot's trust ledger, or ``None``.
            fault: Called with each named point, for crash-injection tests.

        Returns:
            The new revision number.

        Raises:
            RevisionConflict: when the bundle's base is not the current revision.
            IllegalPatch: for a patch with any key but ``ref`` and ``valid_to``.
            VersionExists: when a new version file name already exists.
            BundleNotFound: when the bundle is not staged.
            PurgeInProgress: while a purge journal exists.
        """

        def hit(point: str) -> None:
            if fault is not None:
                fault(point)

        with self._locked():
            assert_no_purge_pending(self.root)  # after our own lock, like every writer (R302)
            current, cur_path = self._resolve()
            self._cleanup_leftovers(current)
            bundle, manifest, patches = self._load_bundle(bundle_id)
            if manifest.base_revision is None or str(manifest.base_revision) != str(current):
                raise RevisionConflict(
                    f"bundle {bundle_id} has base {manifest.base_revision!r}; current is {current}"
                )
            revision = current + 1
            tmp = self._snapshots / f".tmp-{revision}"
            try:
                shutil.copytree(cur_path, tmp, copy_function=shutil.copyfile)
                self._overlay(bundle, tmp)
                self._apply_patches(tmp, patches)
                hit("after_copy")
                self._compile(tmp)
                hit("after_compile")
                ledger_path = tmp / "trust_ledger.json"
                ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
                if ledger_update is not None:
                    ledger = ledger_update(json.loads(json.dumps(ledger)))
                _write_bytes(ledger_path, dumps_compiled(ledger))
                self._write_manifest(tmp, revision, current, [bundle_id])
                _fsync_tree(tmp)
                _fsync_dir(self._snapshots)
                hit("before_rename")
                tmp.rename(self._snapshots / str(revision))
                _fsync_dir(self._snapshots)
            except BaseException:
                if tmp.exists():
                    shutil.rmtree(tmp, ignore_errors=True)
                raise
            hit("before_swap")
            self._swap_pointer(revision)
            hit("after_swap")
            self._apply_retention(revision)
            shutil.rmtree(bundle, ignore_errors=True)
            _fsync_dir(self._staging)
            return revision

    # -- purge (the Purgeable protocol; not on the HypergraphStore ABC, H6) --------------------

    def plan(self, kind: str, target: str):
        """Compute the content-free purge plan for ``kind`` (``source``/``node``) and ``target``."""
        from hakf.store.purge import compute_plan

        return compute_plan(self, kind, target)

    def apply(self, kind: str, target: str, plan_sha: str, **kwargs: Any):
        """Run or resume the purge whose plan has ``plan_sha`` (see ``hakf.store.purge``)."""
        from hakf.store.purge import apply_purge

        return apply_purge(self, kind, target, plan_sha, **kwargs)
